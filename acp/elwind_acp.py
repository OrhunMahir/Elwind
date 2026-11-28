#!/usr/bin/env python3
"""Elwind as an ACP agent (Agent Client Protocol, JSON-RPC 2.0 over stdio) for JetBrains Air.

The user chats in Air as usual. For every prompt Elwind
  1. sanitizes the workspace into a shadow copy and masks the prompt itself (same placeholders),
  2. hands the masked prompt to the agent behind it, which only ever works on the shadow copy:
       VG_DOWNSTREAM="aider --yes --message"     any CLI agent; the masked prompt is appended as the last argument
       (unset)                        built-in: OpenAI-compatible chat at LLM_URL/LLM_KEY/LLM_MODEL
                                      (falls back to Mellum2 with MELLUM_KEY)
  3. restores the files the agent changed back into the real workspace and the answer back into the chat.

~/.jetbrains/acp.json:
  {"Elwind": {"command": "python3", "args": ["/path/to/Elwind/acp/elwind_acp.py"],
                "env": {"MELLUM_KEY": "...", "VG_DOWNSTREAM": "aider --yes --message"}}}

Standard library only. Logs go to stderr (Air shows them in the agent log), never stdout.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GW = ROOT / "gateway" / "gateway.py"
PH = re.compile(r"<SECRET_\d+>")
OUT_LOCK = threading.Lock()


def log(*a):
    print("[elwind-acp]", *a, file=sys.stderr, flush=True)


def send(msg: dict):
    with OUT_LOCK:
        sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def notify(session_id: str, update: dict):
    send({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": session_id, "update": update}})


def say(session_id: str, text: str):
    notify(session_id, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}})


def tool(session_id: str, tid: str, title: str, status: str, kind="other", text: str | None = None, new=False):
    u = {"sessionUpdate": "tool_call" if new else "tool_call_update", "toolCallId": tid, "status": status}
    if new:
        u.update(title=title, kind=kind)
    if text:
        u["content"] = [{"type": "content", "content": {"type": "text", "text": text}}]
    notify(session_id, u)


def snapshot(d: Path) -> dict:
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob("*") if p.is_file()}


PROMPT_FILE = ".elwind-prompt.md"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".idea", "build", "dist", ".gradle", "target"}


def copy_workspace(src: Path, dst: Path):
    def ignore(d, names):
        return [n for n in names if n in SKIP_DIRS]
    shutil.copytree(src, dst, ignore=ignore, symlinks=False, ignore_dangling_symlinks=True)


class Session:
    def __init__(self, cwd: str):
        self.id = "vg-" + uuid.uuid4().hex[:12]
        self.cwd = Path(cwd).resolve()
        self.work = Path(tempfile.mkdtemp(prefix="elwind-acp-"))
        self.history: list[dict] = []  # restored (real) text, masked again on every turn
        self.cancelled = False

    def sanitize(self, prompt: str = ""):
        """Workspace AND the user's message go through the same detector, so they share placeholders."""
        raw, shadow, mp = self.work / "raw", self.work / "shadow", self.work / "mapping.json"
        for d in (raw, shadow):
            shutil.rmtree(d, ignore_errors=True)
        copy_workspace(self.cwd, raw)
        (raw / PROMPT_FILE).write_text(prompt)
        args = ["--mellum"] if os.environ.get("MELLUM_KEY") and os.environ.get("VG_OFFLINE") != "1" else ["--route"]
        subprocess.run([sys.executable, str(GW), *args, "sanitize", "--in", str(raw), "--out", str(shadow),
                        "--map", str(mp)], check=True, stdout=subprocess.DEVNULL)
        self.mapping = json.loads(mp.read_text())
        self.by_value = sorted(((v, k) for k, v in self.mapping.items()), key=lambda x: -len(x[0]))
        masked_prompt = (shadow / PROMPT_FILE).read_text()
        (shadow / PROMPT_FILE).unlink()
        return shadow, mp, self.mask(masked_prompt)

    def mask(self, text: str) -> str:
        for v, ph in self.by_value:
            if len(v) >= 4:
                text = text.replace(v, ph)
        return text

    def unmask(self, text: str) -> str:
        return PH.sub(lambda m: self.mapping.get(m.group(0), m.group(0)), text)


def prompt_text(blocks: list) -> str:
    parts = []
    for b in blocks or []:
        t = b.get("type")
        if t == "text":
            parts.append(b.get("text", ""))
        elif t == "resource":
            r = b.get("resource", {})
            if "text" in r:
                parts.append(f"\n--- {r.get('uri', '')}\n{r['text']}\n")
        elif t == "resource_link":
            parts.append(f"[file: {b.get('uri') or b.get('name')}]")
    return "\n".join(parts)


def chat(messages: list) -> str:
    url = os.environ.get("LLM_URL") or os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg")
    key = os.environ.get("LLM_KEY") or os.environ.get("MELLUM_KEY", "")
    model = os.environ.get("LLM_MODEL") or "JetBrains/Mellum2.1-12B-A2.5B-Thinking"
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 6000}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    data = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return data["choices"][0]["message"].get("content") or ""


SYSTEM = ("You are a coding assistant working on a project. Values written as <SECRET_n> are hidden from you by a "
          "privacy gateway; keep every placeholder exactly as written. To change a file, answer with a block\n"
          "FILE: relative/path\n```\n<complete new content>\n```")


def run_turn(s: Session, blocks: list) -> str:
    tid = "sanitize-" + uuid.uuid4().hex[:6]
    tool(s.id, tid, "Elwind: sanitizing workspace", "in_progress", kind="read", new=True)
    user_real = prompt_text(blocks)
    shadow, mp, user_masked = s.sanitize(user_real)
    n_prompt = len(PH.findall(user_masked))
    tool(s.id, tid, "", "completed", text=f"{len(s.mapping)} sensitive values in the workspace replaced by "
                                           f"placeholders ({n_prompt} in your message). Real values never leave "
                                           f"this machine.")
    before = snapshot(shadow)
    down = os.environ.get("VG_DOWNSTREAM")
    tid2 = "agent-" + uuid.uuid4().hex[:6]
    tool(s.id, tid2, f"Downstream agent: {down or 'chat LLM'} (sees only the sanitized copy)", "in_progress",
         kind="execute", new=True)
    if down:
        hist = "".join(f"\n[{m['role']}]: {s.mask(m['content'])}" for m in s.history[-6:])
        task = (f"Earlier conversation:{hist}\n\n" if hist else "") + user_masked
        r = subprocess.run(shlex.split(down) + [task], cwd=shadow, capture_output=True, text=True, timeout=1800)
        answer = r.stdout if r.returncode == 0 else (r.stdout + "\n" + r.stderr[-2000:])
    else:
        files = [p for p in sorted(shadow.rglob("*")) if p.is_file() and p.stat().st_size < 15000][:10]
        ctx = "\n\n".join(f"FILE: {p.relative_to(shadow)}\n```\n{p.read_text(errors='replace')}\n```" for p in files)
        msgs = [{"role": "system", "content": SYSTEM + "\n\nProject files:\n" + ctx}]
        msgs += [{"role": m["role"], "content": s.mask(m["content"])} for m in s.history[-6:]]
        msgs.append({"role": "user", "content": user_masked})
        answer = chat(msgs)
        for m in re.finditer(r"FILE:\s*(\S+)\s*\n```[\w+-]*\n(.*?)```", answer, re.S):
            target = (shadow / m.group(1)).resolve()
            if str(target).startswith(str(shadow.resolve())):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(m.group(2))
    tool(s.id, tid2, "", "completed")
    # restore changed files into the real workspace
    after = snapshot(shadow)
    changed = [f for f, h in after.items() if before.get(f) != h]
    if changed:
        tid3 = "restore-" + uuid.uuid4().hex[:6]
        tool(s.id, tid3, f"Elwind: restoring {len(changed)} changed file(s)", "in_progress", kind="edit", new=True)
        rest = s.work / "restored"
        shutil.rmtree(rest, ignore_errors=True)
        subprocess.run([sys.executable, str(GW), "restore", "--in", str(shadow), "--out", str(rest), "--map", str(mp)],
                       check=True, stdout=subprocess.DEVNULL)
        for f in changed:
            dst = s.cwd / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(rest / f, dst)
        tool(s.id, tid3, "", "completed", text="\n".join(changed))
    real_answer = s.unmask(answer)
    s.history += [{"role": "user", "content": user_real}, {"role": "assistant", "content": real_answer}]
    return real_answer


SESSIONS: dict[str, Session] = {}
FILE_BLOCK = re.compile(r"FILE:\s*(\S+)\s*\n```[\w+-]*\n.*?```", re.S)


def for_chat(answer: str) -> str:
    """the chat shows which files changed, not their full content again (the edits are already in the editor)"""
    return FILE_BLOCK.sub(lambda m: f"*(changed `{m.group(1)}`)*", answer)



def handle(msg: dict):
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    try:
        if method == "initialize":
            res = {"protocolVersion": 1,
                   "agentCapabilities": {"loadSession": False,
                                         "promptCapabilities": {"image": False, "audio": False,
                                                                "embeddedContext": True}},
                   "authMethods": [],
                   "agentInfo": {"name": "elwind", "title": "Elwind", "version": "0.1.0"}}
        elif method == "authenticate":
            res = {}
        elif method == "session/new":
            s = Session(params.get("cwd") or os.getcwd())
            SESSIONS[s.id] = s
            log("new session", s.id, s.cwd)
            res = {"sessionId": s.id}
        elif method == "session/prompt":
            s = SESSIONS[params["sessionId"]]
            s.cancelled = False
            answer = run_turn(s, params.get("prompt", []))
            if s.cancelled:
                res = {"stopReason": "cancelled"}
            else:
                say(s.id, for_chat(answer))
                res = {"stopReason": "end_turn"}
        elif method == "session/cancel":
            s = SESSIONS.get(params.get("sessionId"))
            if s:
                s.cancelled = True
            return
        elif mid is None:
            return  # unknown notification
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}})
            return
    except Exception as e:  # noqa: BLE001
        log(traceback.format_exc())
        if mid is not None:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)[:300]}})
        return
    if mid is not None:
        send({"jsonrpc": "2.0", "id": mid, "result": res})


def main():
    log("started")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if "method" not in msg:
            continue  # responses to our requests (none issued)
        if msg["method"] == "session/prompt":
            threading.Thread(target=handle, args=(msg,), daemon=True).start()
        else:
            handle(msg)


if __name__ == "__main__":
    main()
