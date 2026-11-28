#!/usr/bin/env python3
"""Elwind pre-commit hook: stop a commit that would put a secret into git history.

  python3 acp/elwind_precommit.py --install     in your repo: writes .git/hooks/pre-commit (keeps an existing one)
  python3 acp/elwind_precommit.py               what the hook runs: checks the STAGED content, not the work tree

Same detector as the agent (offline, no Mellum2 call, no tokens). It blocks
  - staged key and env files by name (.env, *.pem, id_rsa, ...; .env.example and friends are scanned instead)
  - any staged file with a value Elwind would mask: printed as placeholder, kind, file:line, first characters only
To commit anyway (for example a test fixture): git commit --no-verify. Once a secret is pushed, rotate it:
removing it from a later commit does not remove it from history.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import elwind_policy as policy  # noqa: E402
import elwind_vault as vault  # noqa: E402

TEMPLATES = (".env.example", ".env.sample", ".env.template", ".env.dist")
BLOCK_BY_NAME = [p for p in policy.DEFAULT_NEVER if not p.startswith(policy.AUDIT_DIR)]
HOOK = """#!/bin/sh
# Elwind: block commits that contain secrets (python3 acp/elwind_precommit.py --install)
exec python3 "{script}"
"""


def git(*args, cwd=None) -> bytes:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


def staged(repo: Path) -> list[str]:
    out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", cwd=repo)
    return [p for p in out.decode("utf-8", "surrogateescape").split("\0") if p]


def check(repo: Path) -> int:
    files = staged(repo)
    by_name = [f for f in files if f.rsplit("/", 1)[-1] not in TEMPLATES and policy.never_sent(f, BLOCK_BY_NAME)]
    rows: list = []
    with tempfile.TemporaryDirectory(prefix="elwind-commit-") as d:
        snap = Path(d)
        for f in files:
            if f in by_name:
                continue
            blob = git("show", f":{f}", cwd=repo)
            if b"\0" in blob[:8000]:  # binary
                continue
            dst = snap / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)
        if any(snap.iterdir()):
            rows = vault.collect(snap, skip_dirs=())  # staged in build/, .idea/ & co: checked too
    if not by_name and not rows:
        return 0
    print("Elwind: commit stopped, it would put secrets into git history.", file=sys.stderr)
    for f in by_name:
        print(f"  {f}: key or env file, keep it out of git (add it to .gitignore)", file=sys.stderr)
    for r in rows:
        for w in dict.fromkeys(r.get("all") or [r["where"]]):  # every staged place, not only the first
            print(f"  {w}: {r['ph']} {vault.peek(r['value'])}", file=sys.stderr)
    print("Move values to .env (python3 acp/elwind_envfix.py), unstage the file, or commit anyway with "
          "git commit --no-verify.", file=sys.stderr)
    return 1


def install(repo: Path) -> int:
    hooks = Path(git("rev-parse", "--git-path", "hooks", cwd=repo).decode().strip())
    hooks = hooks if hooks.is_absolute() else repo / hooks
    hooks.mkdir(parents=True, exist_ok=True)
    hook = hooks / "pre-commit"
    text = HOOK.format(script=Path(__file__).resolve())
    if hook.exists() and "Elwind" not in hook.read_text(errors="replace"):
        print(f"{hook} exists and is not Elwind's; add this line to it instead:\n  python3 \"{Path(__file__).resolve()}\" || exit 1")
        return 1
    hook.write_text(text)
    hook.chmod(0o755)
    print(f"installed: {hook}")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    repo = Path(git("rev-parse", "--show-toplevel").decode().strip())
    return install(repo) if "--install" in argv else check(repo)


if __name__ == "__main__":
    sys.exit(main())
