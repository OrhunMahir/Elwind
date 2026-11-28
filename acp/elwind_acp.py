#!/usr/bin/env python3
"""Elwind as an ACP agent (Agent Client Protocol, JSON-RPC 2.0 over stdio) for JetBrains Air.

The user chats in Air as usual. For every prompt Elwind
  1. sanitizes the workspace into a shadow copy and masks the prompt itself (same placeholders),
  2. hands the masked prompt to the agent behind it, which only ever works on the shadow copy:
       VG_DOWNSTREAM="aider --yes --message"     any CLI agent; the masked prompt is appended as the last argument
       (unset)                        built-in: Mellum2 chat with MELLUM_KEY (no other model)
  3. restores the files the agent changed back into the real workspace and the answer back into the chat.

Set up in Air as in acp/README.md: the launcher acp/elwind-acp in ~/.jetbrains/acp.json (agent_servers), the key in
~/.elwind/acp.env, never in acp.json. A CLI agent behind it: args ["--downstream", "aider", "--yes", "--message"].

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
import atexit
import signal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import elwind_policy as policy  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GW = ROOT / "gateway" / "gateway.py"
PH = re.compile(r"<[A-Z][A-Z_]*_\d+>")      # typed placeholders: <DB_PASSWORD_1>, <API_KEY_2>, ...
GW_PH = re.compile(rb"<SECRET_\d+>")        # what the gateway writes


def kind(value: str, line: str) -> str:
    """a meaningful placeholder name, so the LLM keeps the context ("privacy without making the AI dumber")"""
    v, before = value, line.split(value)[0][-40:] if value in line else ""
    if re.search(r"://[^\s:/@]*:" + re.escape(v) + "@", line) or re.search(r"(?i)pass|pwd", before):
        return "DB_PASSWORD" if re.search(r"(?i)db|database|postgres|mysql|mongo|redis", line) else "PASSWORD"
    if re.search(r"(?i)^(sk|rk)_(live|test)_", v):
        return "STRIPE_KEY"
    if re.match(r"AKIA|ASIA", v):
        return "AWS_KEY"
    if re.match(r"gh[pousr]_|github_pat_", v):
        return "GITHUB_TOKEN"
    if v.startswith("-----BEGIN"):
        return "PRIVATE_KEY"
    if re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", v):
        return "INTERNAL_IP"
    if re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.-]+", v):
        return "EMAIL"
    if re.fullmatch(r"\+?[\d ()/-]{8,}", v):
        return "PHONE"
    if re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+)+", v):
        return "PERSON_NAME"
    if re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d+)?", v, re.I):
        return "INTERNAL_HOST"
    if re.search(r"(?i)token|bearer|jwt", before):
        return "TOKEN"
    if re.search(r"(?i)key|secret|auth", before):
        return "API_KEY"
    return "SECRET"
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


DIFF_MAX = int(os.environ.get("VG_DIFF_MAX", 200_000))  # chars per file shown as a diff in the IDE


def tool(session_id: str, tid: str, title: str, status: str, kind="other", text: str | None = None, new=False,
         diffs=()):
    u = {"sessionUpdate": "tool_call" if new else "tool_call_update", "toolCallId": tid, "status": status}
    if new:
        u.update(title=title, kind=kind)
    content = [{"type": "content", "content": {"type": "text", "text": text}}] if text else []
    # ACP diff content: the IDE (local, stdio) shows what was written to the real file, real values included
    content += [{"type": "diff", "path": path, "oldText": old, "newText": new_text}
                for path, old, new_text in diffs]
    if content:
        u["content"] = content
    notify(session_id, u)


SPREAD_MAX = int(os.environ.get("VG_SPREAD_MAX", 3))  # a value seen more often than this is a common word


def token_rx(v: bytes):
    return re.compile(rb"(?<![\w])" + re.escape(v) + rb"(?![\w])")


def token_rx_str(v: str):
    return re.compile(r"(?<![\w])" + re.escape(v) + r"(?![\w])")


def snapshot(d: Path) -> dict:
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob("*") if p.is_file()}


PROMPT_FILE = ".elwind-prompt.md"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".idea", "build", "dist", ".gradle", "target"}


def binary_like(path: str) -> bool:
    """NUL bytes near the start: binary, or UTF-16/32 text. The detector reads UTF-8 only, so a key in a UTF-16
    PowerShell script would pass unmasked: such files are held back, never sent"""
    try:
        with open(path, "rb") as f:
            return b"\0" in f.read(8192)
    except OSError:
        return True


def copy_workspace(src: Path, dst: Path, never=(), skip=SKIP_DIRS) -> int:
    """copy minus build dirs and the policy's never-send files; returns how many files were held back"""
    held = [0]

    def ignore(d, names):
        out = []
        base = Path(d).relative_to(src).as_posix()
        for n in names:
            rel = n if base == "." else f"{base}/{n}"
            full = os.path.join(d, n)
            if os.path.islink(full) or not (os.path.isfile(full) or os.path.isdir(full)):
                out.append(n)  # symlinks (could point at a key or outside the project), sockets, FIFOs: never copied
            elif n in skip:
                out.append(n)
            elif policy.never_sent(rel, list(never)) or (os.path.isfile(full) and binary_like(full)):
                out.append(n)
                held[0] += 1
        return out
    shutil.copytree(src, dst, ignore=ignore, symlinks=False, ignore_dangling_symlinks=True)
    return held[0]


class Session:
    def __init__(self, cwd: str, skip_dirs=None):
        self.id = "vg-" + uuid.uuid4().hex[:12]
        self.cwd = Path(cwd).resolve()
        self.skip_dirs = SKIP_DIRS if skip_dirs is None else set(skip_dirs)
        self.base: dict = {}  # file -> hash of the real file when this turn started (conflict check on restore)
        self.work = Path(tempfile.mkdtemp(prefix="elwind-acp-"))
        self.history: list[dict] = []  # restored (real) text, masked again on every turn
        self.cancelled = False
        self.lock = threading.Lock()  # one turn at a time: the shadow copy is shared
        self.proc = None  # the downstream agent of the running turn (killed on cancel)
        self.policy = policy.load(self.cwd, log)
        self.held = 0
        self.spread: set = set()
        self.shadow_root = None  # the agent's folder lives in its own temp dir: nothing real next to it
        self.known: dict = {}  # session vault: typed placeholder -> real value, grows over the turns, memory only
        log("policy:", self.policy["source"], "guard", self.policy["guard"], "audit", self.policy["audit"])

    def wipe(self):
        """temp copies and the mapping file go after every turn; the vault stays in memory only"""
        for n in ("raw", "shadow", "restored", "mapping.json"):
            q = self.work / n
            shutil.rmtree(q, ignore_errors=True) if q.is_dir() else q.unlink(missing_ok=True)
        if self.shadow_root:
            shutil.rmtree(self.shadow_root, ignore_errors=True)
            self.shadow_root = None

    def sanitize(self, prompt: str = ""):
        """Workspace AND the user's message go through the same detector, so they share placeholders."""
        self.wipe()
        self.shadow_root = Path(tempfile.mkdtemp(prefix="elwind-shadow-"))
        raw, shadow, mp = self.work / "raw", self.shadow_root / (self.cwd.name or "ws"), self.work / "mapping.json"
        self.held = copy_workspace(self.cwd, raw, self.policy["never"], self.skip_dirs)
        self.base = snapshot(raw)
        (raw / PROMPT_FILE).write_text(prompt)
        args = ["--mellum"] if os.environ.get("MELLUM_KEY") and os.environ.get("VG_OFFLINE") != "1" else ["--route"]
        subprocess.run([sys.executable, str(GW), *args, "sanitize", "--in", str(raw), "--out", str(shadow),
                        "--map", str(mp)], check=True, stdout=subprocess.DEVNULL)
        self.mapping = self.typed(raw, shadow, json.loads(mp.read_text()))
        # the real copy and the mapping go before any agent runs: the vault lives in memory only (B1: an agent
        # with a shell could read ../raw or ../mapping.json while it worked)
        shutil.rmtree(raw, ignore_errors=True)
        mp.unlink(missing_ok=True)
        self.by_value = sorted(((v, k) for k, v in self.mapping.items()), key=lambda x: -len(x[0]))
        masked_prompt = (shadow / PROMPT_FILE).read_text()
        (shadow / PROMPT_FILE).unlink()
        return shadow, mp, self.mask(masked_prompt)

    def typed(self, raw: Path, shadow: Path, gw_map: dict) -> dict:
        """<SECRET_n> -> <KIND_k> in the shadow copy, and every value seen earlier in this session masked too,
        even where this turn's detector did not flag it (the session vault only grows)."""
        files = [p for p in shadow.rglob("*") if p.is_file()]
        ctx: dict = {}
        for p in files:
            for line in p.read_bytes().decode("utf-8", "surrogateescape").splitlines():
                for m in GW_PH.finditer(line.encode("utf-8", "surrogateescape")):
                    ctx.setdefault(m.group(0).decode(), line)
        by_val = {v: ph for ph, v in self.known.items()}  # stable names across turns
        # placeholder-shaped text already in the project (docs, templates) must never become a vault name,
        # or restore would turn it into a real value
        taken = {m.group(0) for p in raw.rglob("*") if p.is_file()
                 for m in PH.finditer(p.read_bytes().decode("utf-8", "surrogateescape"))} - set(self.known)
        count: dict = {}
        for ph in self.known:
            k = ph[1:-1].rsplit("_", 1)
            count[k[0]] = max(count.get(k[0], 0), int(k[1]))
        rename, new_map = {}, {}
        for gph, v in sorted(gw_map.items(), key=lambda kv: int(re.sub(r"\D", "", kv[0]) or 0)):
            if v in by_val:
                t = by_val[v]
            else:
                k = kind(v, ctx.get(gph, "").replace(gph, v))
                count[k] = count.get(k, 0) + 1
                t = f"<{k}_{count[k]}>"
                while t in taken:
                    count[k] += 1
                    t = f"<{k}_{count[k]}>"
                by_val[v] = t
            rename[gph.encode()] = t.encode()
            new_map[t] = v
        # every known value, at every occurrence: the gateway spreads a value to its other occurrences only from
        # 20 characters on, so a short one (a name in a README) stayed readable next to its masked twin; and a
        # value from an earlier turn that this turn's detector did not flag still never leaves
        # Whole tokens only (a password "postgres" must not turn postgres:// or connect_postgres() into
        # placeholders), and only a value that occurs a few times more: one that is everywhere is a common word,
        # replacing it breaks the code and gives the value away from the context.
        blobs = {p: GW_PH.sub(lambda m: rename.get(m.group(0), m.group(0)), p.read_bytes()) for p in files}
        self.spread = set()
        for v, t in sorted(((v, t) for v, t in by_val.items() if len(v) >= 4), key=lambda x: -len(x[0])):
            rx = token_rx(v.encode("utf-8", "surrogateescape"))
            hits = sum(len(rx.findall(b)) for b in blobs.values())
            if not hits or hits > SPREAD_MAX:
                continue
            self.spread.add(v)
            for q, b in blobs.items():
                nb = rx.sub(lambda _m: t.encode(), b)
                if nb != b:
                    blobs[q] = nb
                    new_map[t] = v
        for q, b in blobs.items():
            q.write_bytes(b)
        self.known.update(new_map)
        return new_map

    def restore_files(self, shadow: Path, changed: list, keep: set = frozenset()) -> list:
        """placeholders back to real values, bytes in and out (same as the gateway's restore, typed names).
        keep: (file, line number) where the restore guard leaves the placeholders in place.
        Returns the files NOT written because the user changed (or created) them while the agent worked."""
        conflicts = []
        self.diffs = []
        for f in changed:
            if not self.restorable(f):
                log(f"restore: {f} is outside what Elwind may write (held back, build dir or outside), skipped")
                continue
            real_now = self.cwd / f
            now = hashlib.sha256(real_now.read_bytes()).hexdigest() if real_now.is_file() else None
            if now != self.base.get(f):  # edited, created or deleted by the user meanwhile: never overwrite it
                conflicts.append(f)
                continue
            src = (shadow / f).read_bytes().decode("utf-8", "surrogateescape")
            lines = src.splitlines(keepends=True)
            real = self.cwd / f
            # a line the real file already holds verbatim, placeholder text included, is literal text: keep it
            literal = set(real.read_bytes().decode("utf-8", "surrogateescape").splitlines(keepends=True)) \
                if real.is_file() else set()
            out = "".join(ln if (f, i) in keep or (ln in literal and PH.search(ln)) else
                          PH.sub(lambda m: self.known.get(m.group(0), m.group(0)), ln)
                          for i, ln in enumerate(lines, 1))
            dst = self.cwd / f
            old = dst.read_bytes().decode("utf-8", "surrogateescape") if dst.is_file() else None
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(out.encode("utf-8", "surrogateescape"))
            if len(out) <= DIFF_MAX and (old is None or len(old) <= DIFF_MAX):
                shown = lambda x: x.encode("utf-8", "surrogateescape").decode("utf-8", "replace")  # noqa: E731
                self.diffs.append((str(dst), None if old is None else shown(old), shown(out)))
        return conflicts

    def restorable(self, f: str) -> bool:
        """the agent may only write back where it could read: not into .git, .env and other held-back files,
        build dirs, or through a symlink to somewhere outside the project"""
        rel = Path(f)
        if rel.is_absolute() or ".." in rel.parts or set(rel.parts) & SKIP_DIRS:
            return False
        if policy.never_sent(rel.as_posix(), list(self.policy["never"])):
            return False
        cur = self.cwd
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                return False
        return (self.cwd / rel).resolve().is_relative_to(self.cwd)

    def mask(self, text: str, only=None) -> str:
        """known values -> placeholders, whole tokens only. only: restrict to these values (project files: the
        values typed() spread; a chat message always gets every known value masked)"""
        for v, ph in sorted(((v, k) for k, v in self.known.items()), key=lambda x: -len(x[0])):
            if len(v) >= 4 and (only is None or v in only):
                text = token_rx_str(v).sub(lambda _m: ph, text)
        return text

    def unmask(self, text: str) -> str:
        return PH.sub(lambda m: self.known.get(m.group(0), m.group(0)), text)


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
    # Mellum2 only (challenge rule): no switch to another model or endpoint, MELLUM_URL is the proxy/test hook
    url = os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg")
    key = os.environ.get("MELLUM_KEY", "")
    model = "JetBrains/Mellum2.1-12B-A2.5B-Thinking"
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 6000}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    data = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return data["choices"][0]["message"].get("content") or ""


PENDING: dict[int, list] = {}
REQ_LOCK = threading.Lock()
REQ_ID = [10_000]


def request(method: str, params: dict, timeout: float = 900):
    """agent -> client request; the main loop hands the response back. None on timeout."""
    with REQ_LOCK:
        REQ_ID[0] += 1
        rid = REQ_ID[0]
        PENDING[rid] = [threading.Event(), None]
    send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
    PENDING[rid][0].wait(timeout)
    return PENDING.pop(rid)[1]


def confirm_send(sid: str, n: int) -> bool:
    """prompt guard 'confirm': Air shows two buttons. Anything but an explicit 'send' keeps the message here."""
    tid = "guard-" + uuid.uuid4().hex[:6]
    title = f"Your message contains {n} sensitive value(s). They are masked. Send the masked message?"
    tool(sid, tid, title, "pending", new=True)
    r = request("session/request_permission", {
        "sessionId": sid,
        "toolCall": {"toolCallId": tid, "title": title, "kind": "other", "status": "pending"},
        "options": [{"optionId": "send", "name": "Send masked", "kind": "allow_once"},
                    {"optionId": "cancel", "name": "Don't send", "kind": "reject_once"}]})
    out = ((r or {}).get("result") or {}).get("outcome") or {}
    ok = out.get("outcome") == "selected" and out.get("optionId") == "send"
    tool(sid, tid, "", "completed" if ok else "failed", text="Sent masked." if ok else "Not sent. Nothing left this machine.")
    return ok


RISKY_CALL = re.compile(r"\b(print|println|printf|console\.\w+|System\.(out|err)\.\w+|fmt\.\w*Print\w*|"
                        r"(logger|logging|log|LOG|_log)\.\w+|alert|var_dump|print_r|dump|"
                        r"sys\.(stdout|stderr)\.write|click\.(echo|secho)|warnings\.warn|"
                        r"e?print(ln)?!|panic!|(log::|tracing::)?(info|warn|error|debug|trace)!)\s*\(|"
                        r"\b(raise|throw)\s+(new\s+)?[\w.]+\s*\(|\bpanic\s*\(|\b(echo|puts)\s")
RISKY_COMMENT = re.compile(r"^\s*(#|//|/\*|\*|--|;|<!--)")
RISKY_FILE = re.compile(r"\.(md|rst|txt|log|html?|csv)$|(^|/)(README|CHANGELOG|NOTES)[^/]*$", re.I)


def risky_uses(s: "Session", before: dict, shadow: Path, changed: list) -> list:
    """[(file, line, placeholder, why)] where the AI's edit puts a hidden value somewhere new that would expose it:
    a print or log call, a comment, a docs or log file. The same line as before the edit is never risky."""
    out = []
    for f in changed:
        old = set(before.get(f, "").splitlines())
        rp = s.cwd / f
        real = set(rp.read_bytes().decode("utf-8", "surrogateescape").splitlines()) if rp.is_file() else set()
        for i, ln in enumerate((shadow / f).read_bytes().decode("utf-8", "surrogateescape").splitlines(), 1):
            phs = [m.group(0) for m in PH.finditer(ln) if m.group(0) in s.known]
            # old = unchanged by the edit AND the real file has this line with the values in (a placeholder the
            # guard kept earlier is literal text in the real file: restoring it now would expose it after all)
            if not phs or (ln in old and s.unmask(ln) in real):
                continue
            why = ("a print/log call" if RISKY_CALL.search(ln) else "a comment" if RISKY_COMMENT.match(ln)
                   else "a docs/log file" if RISKY_FILE.search(f) else None)
            if why:
                out += [(f, i, ph, why) for ph in dict.fromkeys(phs)]
    return out


def confirm_restore(sid: str, risky: list) -> bool:
    """restore guard 'confirm': anything but an explicit 'restore' keeps the placeholders (fail closed)"""
    tid = "restore-guard-" + uuid.uuid4().hex[:6]
    where = ", ".join(f"{f}:{i} ({ph}, {why})" for f, i, ph, why in risky[:4]) + (" ..." if len(risky) > 4 else "")
    title = (f"The AI's edit would write {len(risky)} hidden value(s) where they get exposed: {where}. "
             "Restore the real values there?")
    tool(sid, tid, title, "pending", new=True)
    r = request("session/request_permission", {
        "sessionId": sid,
        "toolCall": {"toolCallId": tid, "title": title, "kind": "edit", "status": "pending"},
        "options": [{"optionId": "keep", "name": "Keep placeholders there", "kind": "reject_once"},
                    {"optionId": "restore", "name": "Restore real values", "kind": "allow_once"}]})
    out = ((r or {}).get("result") or {}).get("outcome") or {}
    ok = out.get("outcome") == "selected" and out.get("optionId") == "restore"
    tool(sid, tid, "", "completed", text="Real values restored there." if ok else
         "Kept the placeholders on those lines. Everything else was restored.")
    return ok


def real_values_in(s: "Session", text: str) -> int:
    """egress check: how many vault values appear in what is about to leave (should always be 0)"""
    return sum(1 for v in s.known.values() if len(v) >= 4 and v in text)


SYSTEM = ("You are a coding assistant working on a project. Values written as typed placeholders like <DB_PASSWORD_1> or <API_KEY_2> are hidden from you by a "
          "privacy gateway; keep every placeholder exactly as written. To change a file, answer with a block\n"
          "FILE: relative/path\n```\n<complete new content>\n```")


VAULT_HELP = ("Elwind Vault, handled on this machine, never sent to any LLM:\n"
              "  /vault        what Elwind hides in this project (first characters only)\n"
              "  /copy <PH>    Touch ID, then the real value goes to the clipboard (concealed, cleared after 30 s);\n"
              "                it is never written into this chat")


def vault_command(s: Session, text: str) -> str | None:
    """/vault and /copy: answered locally, before anything is sanitized or sent. None = not a vault command."""
    parts = text.split()
    if not parts or parts[0] not in ("/vault", "/copy"):
        return None
    import elwind_vault as vault
    if not s.known:  # first turn: fill the session vault with the same path a normal turn uses, then wipe
        s.sanitize("")
        s.wipe()
    if parts[0] == "/vault":
        if not s.known:
            return "Elwind Vault: nothing hidden in this project."
        rows = sorted(s.known.items(), key=lambda kv: kv[0])
        lines = [f"- `{ph}` {vault.peek(v)}" for ph, v in rows]
        return f"Elwind Vault · {len(rows)} value(s) hidden from the AI\n" + "\n".join(lines) + "\n\n" + VAULT_HELP
    if len(parts) != 2:
        return VAULT_HELP
    ph = parts[1]
    if ph not in s.known:
        return f"{ph} is not in this session's vault. /vault lists what is."
    ok, why = vault.owner_ok(f"copy {ph} from the Elwind vault")
    if not ok:
        log(f"vault copy {ph}: {why}")
        return f"Not copied ({why.removeprefix('refused: ')})."
    clip = vault.helper("elwind_clip")
    if clip is None:
        return "Not copied: the clipboard helper is not available on this machine."
    p = subprocess.Popen([str(clip), str(vault.CLEAR_AFTER)], stdin=subprocess.PIPE, start_new_session=True)
    p.stdin.write(s.known[ph].encode())
    p.stdin.close()
    log(f"vault copy {ph}: confirmed by the owner (value not logged)")
    return f"{ph} is on your clipboard, concealed from clipboard history, cleared in {vault.CLEAR_AFTER} s."


def kill_tree(proc):
    """the agent and everything it started (its own process group): a shell's children keep the pipes open"""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, AttributeError):
        proc.kill()


def run_turn(s: Session, blocks: list) -> str:
    if not s.lock.acquire(blocking=False):
        return "Elwind is still working on the previous message in this session. Try again when it is done."
    s.cancelled = False
    try:
        return _run_turn(s, blocks)
    finally:
        s.proc = None
        s.wipe()  # the copy with real values and the mapping never outlive the turn, also on errors
        s.lock.release()


def _run_turn(s: Session, blocks: list) -> str:
    local = vault_command(s, prompt_text(blocks).strip())
    if local is not None:
        policy.audit(s.cwd, s.policy, {"session": s.id, "policy": s.policy["source"], "decision": "vault_local"})
        return local
    tid = "sanitize-" + uuid.uuid4().hex[:6]
    tool(s.id, tid, "Elwind: sanitizing workspace", "in_progress", kind="read", new=True)
    user_real = prompt_text(blocks)
    shadow, mp, user_masked = s.sanitize(user_real)
    n_prompt = len(PH.findall(user_masked))
    held = f" {s.held} file(s) held back by policy (keys, .env, ...)." if s.held else ""
    tool(s.id, tid, "", "completed", text=f"{len(s.mapping)} sensitive values in the workspace replaced by "
                                           f"placeholders ({n_prompt} in your message). Real values never leave "
                                           f"this machine.{held}")
    pol = s.policy
    rec = {"session": s.id, "policy": pol["source"], "guard": pol["guard"], "masked_values": len(s.mapping),
           "masked_in_message": n_prompt, "files_held_back": s.held}
    if n_prompt and pol["guard"] == "confirm" and not confirm_send(s.id, n_prompt):
        policy.audit(s.cwd, pol, {**rec, "decision": "not_sent"})
        s.wipe()
        return "Not sent. Your message stayed on this machine."
    if n_prompt and pol["guard"] == "notify":
        tid_g = "guard-" + uuid.uuid4().hex[:6]
        tool(s.id, tid_g, f"Hold on: your message contains {n_prompt} sensitive value(s). Masked before sending.",
             "completed", new=True)
    before = snapshot(shadow)
    before_text = {str(p.relative_to(shadow)): p.read_bytes().decode("utf-8", "surrogateescape")
                   for p in shadow.rglob("*") if p.is_file() and p.stat().st_size < 1_000_000}
    down = os.environ.get("VG_DOWNSTREAM")
    tid2 = "agent-" + uuid.uuid4().hex[:6]
    tool(s.id, tid2, f"Downstream agent: {down or 'chat LLM'} (sees only the sanitized copy)", "in_progress",
         kind="execute", new=True)
    if down:
        hist = "".join(f"\n[{m['role']}]: {s.mask(m['content'])}" for m in s.history[-6:])
        task = (f"Earlier conversation:{hist}\n\n" if hist else "") + user_masked
        outgoing = task + "".join(p.read_text(errors="replace") for p in shadow.rglob("*")
                                  if p.is_file() and p.stat().st_size < 1_000_000)
        s.proc = subprocess.Popen(shlex.split(down) + [task], cwd=shadow, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, start_new_session=True)
        if s.cancelled:
            kill_tree(s.proc)
        try:
            out, err = s.proc.communicate(timeout=1800)
        except subprocess.TimeoutExpired:
            kill_tree(s.proc)
            out, err = s.proc.communicate()
        answer = out if s.proc.returncode == 0 else (out + "\n" + (err or "")[-2000:])
    else:
        files = [p for p in sorted(shadow.rglob("*")) if p.is_file() and p.stat().st_size < 15000][:10]
        ctx = "\n\n".join(f"FILE: {p.relative_to(shadow)}\n```\n{p.read_text(errors='replace')}\n```" for p in files)
        msgs = [{"role": "system", "content": SYSTEM + "\n\nProject files:\n" + s.mask(ctx, s.spread)}]
        msgs += [{"role": m["role"], "content": s.mask(m["content"])} for m in s.history[-6:]]
        msgs.append({"role": "user", "content": user_masked})
        outgoing = "\n".join(m["content"] for m in msgs)  # raw text: json escapes would hide a value with " or \\
        answer = chat(msgs)
        for m in re.finditer(r"FILE:\s*(\S+)\s*\n```[\w+-]*\n(.*?)```", answer, re.S):
            target = (shadow / m.group(1)).resolve()
            if str(target).startswith(str(shadow.resolve())):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(m.group(2))
    if s.cancelled:  # stopped by the user: nothing the agent did lands in the project
        tool(s.id, tid2, "", "failed", text="Cancelled. No file in the project was changed.")
        policy.audit(s.cwd, pol, {**rec, "decision": "cancelled"})
        return ""
    leaks = real_values_in(s, outgoing)
    tool(s.id, tid2, "", "completed", text=f"Checked what left: {len(outgoing):,} characters, "
                                            f"{leaks} real value(s) in it.")
    # restore changed files into the real workspace
    after = snapshot(shadow)
    changed = [f for f, h in after.items() if before.get(f) != h and s.restorable(f)]
    refused = [f for f, h in after.items() if before.get(f) != h and not s.restorable(f)]
    deleted = [f for f in before if f not in after]
    if refused or deleted:  # reported, never applied: Elwind does not delete files or write outside the project
        tidr = "restore-skip-" + uuid.uuid4().hex[:6]
        msg = ([f"Not written (held back, build dir or outside the project): {', '.join(refused[:5])}"] if refused else []) + \
              ([f"Deleted by the agent, kept here (delete them yourself if wanted): {', '.join(deleted[:5])}"] if deleted else [])
        tool(s.id, tidr, "Elwind: changes not applied", "completed", kind="edit", text="\n".join(msg), new=True)
    if changed:
        tid3 = "restore-" + uuid.uuid4().hex[:6]
        tool(s.id, tid3, f"Elwind: restoring {len(changed)} changed file(s)", "in_progress", kind="edit", new=True)
        risky = risky_uses(s, before_text, shadow, changed) if pol["restore"] != "off" else []
        kept = set()
        if risky and not (pol["restore"] == "confirm" and confirm_restore(s.id, risky)):
            kept = {(f, i) for f, i, _, _ in risky}
        conflicts = s.restore_files(shadow, changed, kept)
        rec["restore_guard"] = {"risky": len(risky), "kept": len(kept)}
        note = f"\n{len(kept)} line(s) kept with placeholders (restore guard)." if kept else ""
        if conflicts:
            note += ("\nNot written, you changed them while the agent worked (your version kept, ask again to "
                     "redo): " + ", ".join(conflicts[:5]))
            changed = [f for f in changed if f not in conflicts]
        tool(s.id, tid3, "", "completed", text="\n".join(changed) + note, diffs=getattr(s, "diffs", []))
    real_answer = s.unmask(answer)
    s.history += [{"role": "user", "content": user_real}, {"role": "assistant", "content": real_answer}]
    policy.audit(s.cwd, pol, {**rec, "decision": "sent", "downstream": "cli" if down else "chat",
                              "chars_sent": len(outgoing), "real_values_sent": leaks, "files_changed": len(changed)})
    return real_answer


SESSIONS: dict[str, Session] = {}
atexit.register(lambda: [(shutil.rmtree(x.work, ignore_errors=True), x.wipe()) for x in SESSIONS.values()])
FILE_BLOCK = re.compile(r"FILE:\s*(\S+)\s*\n```[\w+-]*\n.*?```", re.S)


def for_chat(answer: str) -> str:
    """the chat shows which files changed, not their full content again (the edits are already in the editor)"""
    return FILE_BLOCK.sub(lambda m: f"*(changed `{m.group(1)}`)*", answer)



def announce(sid: str):
    notify(sid, {"sessionUpdate": "available_commands_update", "availableCommands": [
        {"name": "vault", "description": "Elwind Vault: what is hidden from the AI (local)"},
        {"name": "copy", "description": "Touch ID, then copy a hidden value (local, never in chat)",
         "input": {"hint": "<PLACEHOLDER>"}}]})


def handle(msg: dict):
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    after = None
    try:
        if method == "initialize":
            res = {"protocolVersion": 1,
                   "agentCapabilities": {"loadSession": False,
                                         "promptCapabilities": {"image": False, "audio": False,
                                                                "embeddedContext": True}},
                   "authMethods": [],
                   "agentInfo": {"name": "elwind", "title": "Elwind", "version": "0.2.0"}}
        elif method == "authenticate":
            res = {}
        elif method == "session/new":
            s = Session(params.get("cwd") or os.getcwd())
            SESSIONS[s.id] = s
            log("new session", s.id, s.cwd)
            res = {"sessionId": s.id}
            after = lambda sid=s.id: announce(sid)  # noqa: E731  once Air knows the session id
        elif method == "session/prompt":
            s = SESSIONS[params["sessionId"]]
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
                proc = s.proc
                if proc and proc.poll() is None:
                    kill_tree(proc)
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
    if after:
        after()


def main():
    log("started")
    # Air stops the agent with SIGTERM: exit through atexit, so no copy with real values stays in /tmp
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if "method" not in msg:
            slot = PENDING.get(msg.get("id"))
            if slot:  # response to one of our requests (session/request_permission)
                slot[1] = msg
                slot[0].set()
            continue
        if msg["method"] == "session/prompt":
            threading.Thread(target=handle, args=(msg,), daemon=True).start()
        else:
            handle(msg)


if __name__ == "__main__":
    main()
