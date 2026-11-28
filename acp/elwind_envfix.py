#!/usr/bin/env python3
"""Elwind "move to .env": hardcoded secrets in Python code become os.environ lookups, values go to .env.

    python3 acp/elwind_envfix.py --project DIR            plan only (default): what would move, nothing changes
    python3 acp/elwind_envfix.py --project DIR --apply    asks y/N for every secret, then edits
    python3 acp/elwind_envfix.py --project DIR --apply --yes   approve all (scripts/tests)

Rules:
  * Only `NAME = "literal"` assignments in .py files, on one line, where the literal holds a value the Elwind
    detector flags. The whole literal moves (a DB URL with a password moves as one variable).
  * `.env` gets NAME=value, `.gitignore` gets `.env`, the file gets `import os` if it has none.
  * Logs (*.log, logs/) are never edited: masked in the agent path anyway, listed here as a warning.
  * Other files (YAML, JSON, JS, ...) are listed for a manual move.
  * A value that is already in git history is flagged: moving it does not help, rotate the key.
Values are never printed in full (first characters only) and never passed on a command line.
Detector: the gateway's rules (`--route`, offline). `--mellum` uses Mellum2 if MELLUM_KEY is set.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GW = ROOT / "gateway" / "gateway.py"
PH = re.compile(r"<SECRET_\d+>")
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".idea", "build", "dist", ".elwind"}


def peek(v: str) -> str:
    return (v[:1] if len(v) <= 6 else v[:4]) + "••••"


def detect(project: Path, mellum: bool) -> tuple[dict, Path, Path]:
    """sanitize a copy; returns (mapping, raw copy, shadow copy)"""
    work = Path(tempfile.mkdtemp(prefix="elwind-envfix-"))
    raw, shadow, mp = work / "raw", work / "shadow", work / "mapping.json"
    skip = shutil.ignore_patterns(*SKIP, ".env", ".env.*")

    def ignore(d, names):  # symlinks (dangling ones crashed copytree) are not copied
        return set(skip(d, names)) | {n for n in names if os.path.islink(os.path.join(d, n))}
    try:
        shutil.copytree(project, raw, ignore=ignore)
        subprocess.run([sys.executable, str(GW), "--mellum" if mellum else "--route", "sanitize", "--in", str(raw),
                        "--out", str(shadow), "--map", str(mp)], check=True, capture_output=True)
        mapping = json.loads(mp.read_text())
        mp.unlink()
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)  # never leave a copy with real values in /tmp
        raise
    return mapping, raw, shadow


def py_proposals(rel: str, text: str, values: list[str]) -> list[dict]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        else:
            continue
        if not (isinstance(target, ast.Name) and isinstance(value, ast.Constant) and isinstance(value.value, str)):
            continue
        if value.lineno != value.end_lineno:
            continue
        hits = [v for v in values if v in value.value]
        if hits:
            out.append({"file": rel, "line": value.lineno, "col": value.col_offset, "end": value.end_col_offset,
                        "name": target.id, "env": re.sub(r"\W", "_", target.id).upper(), "value": value.value,
                        "secrets": hits})
    return out


def in_history(project: Path, values: list[str]) -> set[str]:
    """values that appear in any committed diff; streamed from git, so no value is put on a command line"""
    if not (project / ".git").exists() or not shutil.which("git"):
        return set()
    p = subprocess.run(["git", "-C", str(project), "log", "-p", "--all", "--no-color", "-n", "2000"],
                       capture_output=True, text=True, errors="replace")
    log = p.stdout
    return {v for v in values if v in log}


def ensure_import_os(text: str) -> str:
    if re.search(r"(?m)^\s*import os\b|^\s*from os import|^\s*import .*\bos\b", text):
        return text
    tree = ast.parse(text)
    insert_after = 0
    for node in tree.body:
        is_doc = isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) \
            and isinstance(node.value.value, str)
        is_future = isinstance(node, ast.ImportFrom) and node.module == "__future__"
        if (is_doc and insert_after == 0) or is_future:
            insert_after = node.end_lineno
        else:
            break
    lines = text.split("\n")
    lines.insert(insert_after, "import os\r" if "\r\n" in text else "import os")
    return "\n".join(lines)


def env_quote(v: str) -> str:
    return v if re.fullmatch(r"[\w@%+=:,./!-]*", v) else "'" + v.replace("'", "'\"'\"'") + "'"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project", type=Path, default=Path.cwd())
    ap.add_argument("--apply", action="store_true", help="edit files after a y/N per secret")
    ap.add_argument("--yes", action="store_true", help="with --apply: approve every proposal")
    ap.add_argument("--mellum", action="store_true", help="use Mellum2 in the detector (MELLUM_KEY)")
    a = ap.parse_args(argv)
    project = a.project.resolve()
    mapping, raw, shadow = detect(project, a.mellum)
    values = sorted({v for v in mapping.values() if len(v) >= 4}, key=len, reverse=True)
    proposals, manual, logs = [], [], []
    for p in sorted(shadow.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(shadow).as_posix()
        s_text = p.read_text(errors="replace")
        if not PH.search(s_text):
            continue
        if rel.endswith(".log") or rel.startswith("logs/") or "/logs/" in rel:
            logs.append(rel)
        elif rel.endswith(".py"):
            found = py_proposals(rel, (raw / rel).read_text(errors="replace"), values)
            proposals += found
            if not found:
                manual.append(rel)
        else:
            manual.append(rel)
    shutil.rmtree(raw.parent, ignore_errors=True)
    # one env name per value: two files with STRIPE_KEY = "<different keys>" get STRIPE_KEY and STRIPE_KEY_2
    # (one shared name made both read the last key in .env); a name .env already holds with another value too
    env_now = {}
    if (project / ".env").exists():
        for ln in (project / ".env").read_text(errors="replace").splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                env_now[k.strip()] = v.strip().strip("'\"")
    taken = dict(env_now)
    for pr in proposals:
        name, n = pr["env"], 1
        while name in taken and taken[name] != pr["value"]:
            n += 1
            name = f"{pr['env']}_{n}"
        pr["env"] = name
        taken[name] = pr["value"]
    committed = in_history(project, [v for pr in proposals for v in pr["secrets"]])

    if not proposals and not manual and not logs:
        print("Elwind: no hardcoded secrets found.")
        return 0
    print(f"Elwind found {len(proposals)} hardcoded secret(s) it can move to .env:\n")
    for i, pr in enumerate(proposals, 1):
        warn = "  ! already in git history: rotate this key, moving it is not enough" \
            if any(v in committed for v in pr["secrets"]) else ""
        print(f"  {i}. {pr['file']}:{pr['line']}  {pr['name']} = \"{peek(pr['value'])}\"  ->  "
              f"os.environ[\"{pr['env']}\"]{warn}")
    if manual:
        print("\nMove by hand (not a simple Python assignment):\n  " + "\n  ".join(manual))
    if logs:
        print("\nLogs with secrets (never edited; Elwind masks them before any LLM sees them):\n  " + "\n  ".join(logs))
    if not a.apply:
        print("\nPlan only. Run again with --apply to choose what moves.")
        return 0

    env_path, chosen = project / ".env", []
    existing = {}
    if env_path.exists():
        for ln in env_path.read_text().splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                existing[k.strip()] = v.strip().strip("'\"")
    for i, pr in enumerate(proposals, 1):
        if pr["env"] in existing and existing[pr["env"]] != pr["value"]:
            print(f"  skip {i}: .env already has a different {pr['env']}")
            continue
        ok = a.yes or input(f"Move {i} ({pr['file']}:{pr['line']} {pr['name']})? [y/N] ").strip().lower() == "y"
        if ok:
            chosen.append(pr)
    if not chosen:
        print("Nothing moved.")
        return 0
    by_file: dict[str, list] = {}
    for pr in chosen:
        by_file.setdefault(pr["file"], []).append(pr)
    for rel, prs in by_file.items():
        path = project / rel
        lines = path.read_bytes().decode("utf-8", "surrogateescape").split("\n")  # CRLF and odd bytes kept
        for pr in sorted(prs, key=lambda x: (x["line"], -x["col"]), reverse=True):
            ln = lines[pr["line"] - 1].encode()
            ln = ln[:pr["col"]] + f'os.environ["{pr["env"]}"]'.encode() + ln[pr["end"]:]
            lines[pr["line"] - 1] = ln.decode()
        path.write_bytes(ensure_import_os("\n".join(lines)).encode("utf-8", "surrogateescape"))
    with open(env_path, "a") as f:
        if env_path.stat().st_size and not env_path.read_text().endswith("\n"):
            f.write("\n")
        for pr in chosen:
            if pr["env"] not in existing:
                f.write(f"{pr['env']}={env_quote(pr['value'])}\n")
    gi = project / ".gitignore"
    gi_text = gi.read_text() if gi.exists() else ""
    if not re.search(r"(?m)^/?\.env$", gi_text):
        gi.write_text(gi_text + ("" if gi_text.endswith("\n") or not gi_text else "\n") + ".env\n")
    print(f"Moved {len(chosen)} secret(s) to .env (git-ignored). Load it before running, e.g. "
          "`set -a; . ./.env; set +a`.")
    if any(v in committed for pr in chosen for v in pr["secrets"]):
        print("Some of these values are in git history: rotate them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
