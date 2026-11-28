"""Elwind demo: put any coding agent behind the gateway.

    python3 demo/elwind_wrap.py --project ~/code/myapp -- aider --yes --message "fix the db retry logic"
    python3 demo/elwind_wrap.py --project demo/sample_app --edit app/config.py "add a timeout to the db client"

1. sanitize   the project into a shadow copy (secrets -> <SECRET_n>, mapping stays local)
2. agent      runs on the shadow copy only: the agent / cloud LLM never sees a real value
3. restore    every file the agent changed or created is restored and written back to the real project;
              the agent's answer is restored before it is printed

Without an agent command the built-in mini agent is used: it sends the sanitized file(s) and the task to an
Mellum2 chat endpoint (MELLUM_KEY; no other model) and, with
--edit, writes the returned file back into the shadow copy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GW = ROOT / "gateway" / "gateway.py"
PH = re.compile(r"<SECRET_\d+>")
SKIP = (".git", ".idea", ".venv", "venv", "node_modules", "__pycache__", ".DS_Store")  # never scanned, never sent

C = {"dim": "\033[2m", "red": "\033[31m", "grn": "\033[32m", "yel": "\033[33m", "b": "\033[1m", "x": "\033[0m"}
if not sys.stdout.isatty():
    C = {k: "" for k in C}


def h(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def through_link(proj: Path, rel: str) -> bool:
    """True if writing proj/rel would go through a symlink (and possibly out of the project)"""
    p = proj
    for part in Path(rel).parts:
        p = p / part
        if p.is_symlink():
            return True
    return False


def snapshot(d: Path) -> dict:
    return {str(p.relative_to(d)): h(p) for p in d.rglob("*") if p.is_file()}


def chat(messages) -> str:
    # Mellum2 only (challenge rule): no switch to another model or endpoint, MELLUM_URL is the proxy/test hook
    url = os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg")
    key = os.environ.get("MELLUM_KEY", "")
    model = "JetBrains/Mellum2.1-12B-A2.5B-Thinking"
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 6000}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    data = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return data["choices"][0]["message"].get("content") or ""


def mini_agent(shadow: Path, task: str, edit: str | None, outbox: Path) -> str:
    files = [edit] if edit else [str(p.relative_to(shadow)) for p in sorted(shadow.rglob("*"))
                                 if p.is_file() and p.stat().st_size < 20000][:8]
    ctx = "\n\n".join(f"### {f}\n```\n{(shadow / f).read_text(errors='replace')}\n```" for f in files)
    sys_msg = ("You are a coding assistant. Placeholders like <SECRET_1> stand for values you are not allowed to "
               "see; keep them exactly as they are.")
    if edit:
        user = f"{ctx}\n\nTask: {task}\nReturn the complete new content of {edit} in one fenced code block."
    else:
        user = f"{ctx}\n\nTask: {task}"
    # what actually leaves the machine
    (outbox / "request.txt").write_text(sys_msg + "\n\n" + user)
    ans = chat([{"role": "system", "content": sys_msg}, {"role": "user", "content": user}])
    (outbox / "response.txt").write_text(ans)
    if edit:
        m = re.search(r"```[\w+-]*\n(.*?)```", ans, re.S)
        if m:
            (shadow / edit).write_text(m.group(1))
    return ans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--edit", help="built-in agent: file to rewrite")
    ap.add_argument("--keep", action="store_true", help="keep the shadow folder")
    ap.add_argument("--dry-run", action="store_true", help="only sanitize and show what the agent would see")
    ap.add_argument("rest", nargs=argparse.REMAINDER, help="task, or -- agent command ...")
    a = ap.parse_args()
    work = Path(tempfile.mkdtemp(prefix="elwind-"))
    side = Path(tempfile.mkdtemp(prefix="elwind-shadow-"))  # the agent's folder: nothing real next to it
    try:
        run(a, work, side)
    finally:
        if a.keep:
            print(f"\nkept: shadow copy {side}, request/response and mapping {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)
            shutil.rmtree(side, ignore_errors=True)


def run(a, work: Path, side: Path):
    proj = a.project.resolve()
    raw, mp, outbox = work / "raw", work / "mapping.json", work / "outbox"
    shadow = side / proj.name
    outbox.mkdir()
    # symlinks are left out: a key under a harmless name, or a folder outside the project, is never read
    shutil.copytree(proj, raw, ignore=lambda d, names: [x for x in names if x in SKIP or os.path.islink(os.path.join(d, x))])
    gw_args = ["--mellum"] if os.environ.get("MELLUM_KEY") and not os.environ.get("VG_OFFLINE") else ["--route"]

    print(f"{C['b']}[1/3] sanitize{C['x']} {proj} -> shadow copy")
    subprocess.run([sys.executable, str(GW), *gw_args, "sanitize", "--in", str(raw), "--out", str(shadow),
                    "--map", str(mp)], check=True)
    mapping = json.loads(mp.read_text())
    shutil.rmtree(raw, ignore_errors=True)  # the real copy goes before any agent runs
    print(f"      {len(mapping)} sensitive values replaced by placeholders (mapping stays on this machine)")
    for ph, v in list(mapping.items())[:12]:
        shown = v[:4] + "…" if len(v) > 6 else "…"
        print(f"      {C['yel']}{ph:<13}{C['x']} {C['dim']}{shown} ({len(v)} chars){C['x']}")
    if a.dry_run:
        print(f"shadow copy: {shadow}")
        return
    before = snapshot(shadow)

    rest = a.rest[1:] if a.rest[:1] == ["--"] else a.rest
    print(f"{C['b']}[2/3] agent{C['x']} runs on the shadow copy")
    if rest and a.rest[:1] == ["--"]:
        r = subprocess.run(rest, cwd=shadow, capture_output=True, text=True)
        answer = r.stdout + (r.stderr if r.returncode else "")
    else:
        answer = mini_agent(shadow, " ".join(rest), a.edit, outbox)
        sent = (outbox / "request.txt").read_text()
        leaked = [v for v in mapping.values() if len(v) >= 6 and v in sent]
        n_ph = len(set(PH.findall(sent)) & set(mapping))  # not the <SECRET_1> example in the system prompt
        print(f"      request sent: {len(sent)} chars, {n_ph} placeholders, "
              f"{C['red'] if leaked else C['grn']}{len(leaked)} real values{C['x']}")

    print(f"{C['b']}[3/3] restore{C['x']} agent changes -> real project")
    after = snapshot(shadow)
    changed = [f for f, d in after.items() if before.get(f) != d]
    refused = [f for f in changed if Path(f).parts[0] in SKIP or through_link(proj, f)]
    changed = [f for f in changed if f not in refused]  # a write into .git & co never reaches the project
    deleted = [f for f in before if f not in after]
    restore_out = work / "restored"
    subprocess.run([sys.executable, str(GW), "restore", "--in", str(shadow), "--out", str(restore_out), "--map",
                    str(mp)], check=True)
    for f in changed:
        dst = proj / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(restore_out / f, dst)
        print(f"      {C['grn']}updated{C['x']} {f}")
    for f in refused:
        print(f"      {C['yel']}agent wrote {f}: held-back path, not applied{C['x']}")
    for f in deleted:
        print(f"      {C['yel']}agent deleted {f} in the shadow copy (not applied){C['x']}")
    if not changed:
        print("      no file changes")
    restored = PH.sub(lambda m: mapping.get(m.group(0), m.group(0)), answer)
    print(f"\n{C['b']}agent answer (restored):{C['x']}\n{restored.strip()[:4000]}")


if __name__ == "__main__":
    main()
