"""Offline test of acp/elwind_envfix.py ("move to .env") on a copy of demo/sample_app (rules only, no key).

    python3 tools/tests/test_envfix.py
"""
import ast
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "acp" / "elwind_envfix.py"
KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"


def run(ws, *args):
    return subprocess.run([sys.executable, str(TOOL), "--project", str(ws), *args],
                          capture_output=True, text=True, check=True).stdout


def main():
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    (ws / "logs").mkdir()
    (ws / "logs" / "app.log").write_text(f"2026-11-28 charge failed key={KEY}\n")
    cfg_before = (ws / "app" / "config.py").read_text()
    log_before = (ws / "logs" / "app.log").read_text()

    plan = run(ws)
    check((ws / "app" / "config.py").read_text() == cfg_before and not (ws / ".env").exists(), "plan only: nothing changes")
    check(KEY not in plan and "sk_l••••" in plan, "plan never prints a full value")
    check("logs/app.log" in plan, "log with a secret is listed as a warning")

    out = run(ws, "--apply", "--yes")
    cfg = (ws / "app" / "config.py").read_text()
    ast.parse(cfg)
    check('STRIPE_KEY = os.environ["STRIPE_KEY"]' in cfg and KEY not in cfg, "literal replaced by os.environ lookup")
    check('BUILD_SHA = "3f2c9e1a7b"' in cfg and 'SUPPORT_MAIL = "support@elwind.example"' in cfg, "non-secrets untouched")
    check(cfg.count("import os") == 1, "import os present once")
    env = dict(l.split("=", 1) for l in (ws / ".env").read_text().splitlines() if "=" in l)
    check(env.get("STRIPE_KEY") == KEY, ".env holds the value")
    check(".env" in (ws / ".gitignore").read_text().split(), ".env is git-ignored")
    check((ws / "logs" / "app.log").read_text() == log_before, "log file never edited")
    check(KEY not in out, "apply output never prints a full value")

    ws2 = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws2)
    g = ["git", "-C", str(ws2), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(ws2)], check=True)
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "init"], check=True)
    check("rotate this key" in run(ws2), "value already in git history: rotate warning")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
