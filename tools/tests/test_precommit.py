"""Elwind pre-commit hook (acp/elwind_precommit.py) in a throwaway git repo, offline.

Checks: --install writes the hook; a staged file with secrets is refused and the output shows no full value;
a staged .env is refused by name; a clean change commits; .env.example without values commits; the hook reads
the staged content (a secret only in the work tree does not block, a staged one does).
    python3 tools/tests/test_precommit.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def main():
    repo = Path(tempfile.mkdtemp()) / "r"
    repo.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null")
    g = lambda *a: subprocess.run(["git", *a], cwd=repo, env=env, capture_output=True, text=True)  # noqa: E731
    g("init", "-q")
    g("config", "core.hooksPath", ".git/hooks")
    r = subprocess.run([sys.executable, str(ROOT / "acp" / "elwind_precommit.py"), "--install"], cwd=repo, env=env,
                       capture_output=True, text=True)
    check(r.returncode == 0 and (repo / ".git" / "hooks" / "pre-commit").exists(), "--install writes the hook")

    (repo / "main.py").write_text("print('hello')\n")
    g("add", "main.py")
    check(g("commit", "-qm", "clean").returncode == 0, "clean change commits")

    shutil.copy(ROOT / "demo" / "sample_app" / "app" / "config.py", repo / "config.py")
    g("add", "config.py")
    r = g("commit", "-qm", "secrets")
    out = r.stdout + r.stderr
    check(r.returncode != 0 and "commit stopped" in out, "staged secrets: commit refused")
    check("<DB_PASSWORD_1>" in out and "Wq7!vR2pLx9z" not in out, "output names the value by placeholder, no full value")
    g("rm", "-q", "--cached", "config.py")

    (repo / ".env").write_text("X=1\n")
    g("add", "-f", ".env")
    r = g("commit", "-qm", "env")
    check(r.returncode != 0 and ".env: key or env file" in r.stderr, ".env refused by name")
    g("rm", "-q", "--cached", ".env")

    (repo / ".env.example").write_text("DB_PASSWORD=\nAPI_KEY=\n")
    g("add", ".env.example")
    check(g("commit", "-qm", "template").returncode == 0, ".env.example without values commits")

    (repo / "main.py").write_text("print('hello again')\n")
    g("add", "main.py")
    (repo / "main.py").write_text('print("hello again")\nPASSWORD = "Hq3!vZ8rTn2w"\n')  # only in the work tree
    check(g("commit", "-qm", "staged is clean").returncode == 0, "checks staged content: work-tree secret not blocking")
    g("add", "main.py")
    check(g("commit", "-qm", "now staged").returncode != 0, "same secret once staged: refused")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
