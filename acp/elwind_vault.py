#!/usr/bin/env python3
"""Elwind Vault for your own project: what Elwind hides before anything leaves this machine.

  python3 acp/elwind_vault.py [PROJECT]                 list: placeholder, kind, file:line, first characters only
  python3 acp/elwind_vault.py [PROJECT] --reveal PH     Touch ID, then the value for 10 s on this terminal line
  python3 acp/elwind_vault.py [PROJECT] --copy PH       Touch ID, then a concealed clipboard entry, cleared after 30 s

The list runs the same path as the Air agent's first turn (same gateway, same typed placeholders, same
.elwind.toml exclusions), offline: no Mellum2 call, no tokens. With MELLUM_KEY set, the agent also asks Mellum2
about borderline candidates, so its list can differ slightly from this one.

Security:
  - the list never prints a full value; nothing is written to disk except a temp copy that is deleted at exit
  - reveal and copy need the Mac owner (Touch ID or login password) every time. No Mac, no helper: refused.
    There is no fallback, so an agent with a shell cannot read a value without a human at the keyboard.
  - reveal refuses when stdout is not a terminal (no pipes, no files), and overwrites the line after 10 s
  - the value is never logged and never passed on a command line (clipboard helper reads stdin)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

TOUCHID = ROOT / "demo" / "touchid"
BIN = Path.home() / ".elwind" / "bin"
SHOW_S = 10
CLEAR_AFTER = 30


def peek(v: str) -> str:
    return v[:1] + "•••" if len(v) <= 6 else v[:4] + "••••"


def collect(project: Path, skip_dirs=None) -> list[dict]:
    """[{ph, kind, value, where}] for the project, via the agent's own Session (offline).
    skip_dirs=() scans build/, .idea/, node_modules/ & co too (the pre-commit hook: what is staged gets checked)"""
    os.environ["VG_OFFLINE"] = "1"
    import elwind_acp as acp
    acp.log = lambda *a: None
    s = acp.Session(str(project), skip_dirs)
    try:
        shadow, _mp, _ = s.sanitize("")
        where: dict = {}
        files: dict = {}
        for p in sorted(shadow.rglob("*")):
            if not p.is_file():
                continue
            for i, line in enumerate(p.read_bytes().decode("utf-8", "surrogateescape").splitlines(), 1):
                for m in acp.PH.finditer(line):
                    where.setdefault(m.group(0), f"{p.relative_to(shadow)}:{i}")
                    files.setdefault(m.group(0), []).append(f"{p.relative_to(shadow)}:{i}")
        rows = [{"ph": ph, "kind": ph[1:-1].rsplit("_", 1)[0], "value": v, "where": where.get(ph, "?"),
                 "all": files.get(ph, [])}
                for ph, v in s.mapping.items()]
        return sorted(rows, key=lambda r: (r["kind"], int(r["ph"][1:-1].rsplit("_", 1)[1])))
    finally:
        s.wipe()
        shutil.rmtree(s.work, ignore_errors=True)


def helper(name: str) -> Path | None:
    src, dst = TOUCHID / f"{name}.swift", BIN / name.replace("_", "-")
    if sys.platform != "darwin" or not src.exists():
        return None
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    if not shutil.which("swiftc"):
        return None
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["swiftc", "-O", str(src), "-o", str(dst)], capture_output=True, text=True)
    return dst if r.returncode == 0 else None


def owner_ok(reason: str) -> tuple[bool, str]:
    auth = helper("elwind_auth")
    if auth is None:
        return False, "refused: owner authentication needs a Mac with Touch ID or a login password (no fallback)"
    try:
        code = subprocess.run([str(auth), reason], timeout=90).returncode
    except subprocess.TimeoutExpired:
        return False, "refused: no confirmation within 90 s"
    if code == 0:
        return True, ""
    return False, "refused: this Mac cannot ask for the owner" if code == 2 else "refused: not confirmed"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Elwind Vault: what Elwind hides in a project")
    ap.add_argument("project", nargs="?", default=".", type=Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--reveal", metavar="PH")
    g.add_argument("--copy", metavar="PH")
    a = ap.parse_args(argv)
    project = a.project.resolve()
    if not project.is_dir():
        print(f"not a folder: {project}", file=sys.stderr)
        return 2
    rows = collect(project)
    if not (a.reveal or a.copy):
        print(f"Elwind Vault · {project.name} · {len(rows)} value(s) hidden before anything is sent")
        last = None
        for r in rows:
            if r["kind"] != last:
                print(f"\n  {r['kind']}")
                last = r["kind"]
            print(f"    {r['ph']:<20} {peek(r['value']):<10} {r['where']}")
        if rows:
            print("\nreveal or copy one (Touch ID every time): --reveal <PH> / --copy <PH>")
        return 0
    ph = a.reveal or a.copy
    hit = next((r for r in rows if r["ph"] == ph), None)
    if hit is None:
        print(f"{ph}: not in this project's vault", file=sys.stderr)
        return 1
    if a.reveal and not sys.stdout.isatty():
        print("refused: --reveal shows a value only on a terminal (no pipe, no file)", file=sys.stderr)
        return 1
    ok, why = owner_ok(f"{'reveal' if a.reveal else 'copy'} {ph} from the Elwind vault")
    if not ok:
        print(why, file=sys.stderr)
        return 1
    if a.copy:
        clip = helper("elwind_clip")
        if clip is None:
            print("refused: clipboard helper not available", file=sys.stderr)
            return 1
        p = subprocess.Popen([str(clip), str(CLEAR_AFTER)], stdin=subprocess.PIPE, start_new_session=True)
        p.stdin.write(hit["value"].encode())
        p.stdin.close()
        print(f"{ph} copied (concealed from clipboard history), cleared in {CLEAR_AFTER} s")
        return 0
    try:
        for left in range(SHOW_S, 0, -1):
            sys.stdout.write(f"\r\033[K{ph} = {hit['value']}   (hides in {left} s)")
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    sys.stdout.write(f"\r\033[K{ph} = {peek(hit['value'])}   (hidden)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
