"""ACP agent and product pieces, second hardening round, offline (VG_OFFLINE=1, shell scripts as the agent).

- the downstream agent finds no real copy and no mapping next to its folder (../raw, ../mapping.json)
- a UTF-16 file with a key is held back, never sent
- a known value is replaced as a whole token only, and a value that is everywhere (a common word) is not spread
- restore never overwrites a file the user changed while the agent worked
- the pre-commit hook checks staged files in build/, .idea/ and the like
- an .elwind.toml is read without tomllib, and an unreadable one fails closed (confirm)
- envfix: two files with the same variable name get two env names; CRLF is kept

python3 tools/tests/test_acp_isolation.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "acp"))
from test_acp_hardening import Agent, ws_dir  # noqa: E402
import elwind_policy as policy  # noqa: E402

KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def turn(ws: Path, down: str, text="go"):
    a = Agent(ws, down)
    a.prompt(10, text)
    a.wait(10)
    a.close()
    return a


def main():
    # 1. nothing real next to the agent's folder
    base, ws = ws_dir()
    (ws / "cfg.py").write_text(f'STRIPE = "{KEY}"\n')
    seen = base / "seen"
    turn(ws, f"sh -c 'ls -a .. > {seen}; cat ../mapping.json ../raw/cfg.py >> {seen} 2>/dev/null; true' x")
    out = seen.read_text()
    check(KEY not in out and "mapping.json" not in out and "raw" not in out.split(),
          "no real copy or mapping next to the downstream agent's folder")

    # 2. UTF-16 file held back
    base, ws = ws_dir()
    (ws / "app.py").write_text("x = 1\n")
    (ws / "deploy.ps1").write_bytes(f'$env:STRIPE = "{KEY}"\r\n'.encode("utf-16"))
    seen = base / "seen"
    a = turn(ws, f"sh -c 'ls > {seen}; cat * >> {seen} 2>/dev/null; true' x")
    raw = seen.read_bytes()
    check(b"deploy.ps1" not in raw and KEY.encode("utf-16-le") not in raw, "UTF-16 file with a key is held back")
    check("held back" in json.dumps(a.msgs), "the held-back file is counted in Air")

    # 3. whole tokens, common words not spread
    base, ws = ws_dir()
    (ws / "settings.py").write_text('DB_PASSWORD = "postgres"\nDSN = "postgres://u@localhost/postgres"\n'
                                    "def connect_postgres():\n    return 1\n")
    (ws / "README.md").write_text("Runs on postgres. Start postgres first, then postgres migrations.\n")
    seen = base / "seen"
    turn(ws, f"sh -c 'cat settings.py README.md > {seen}' x")
    out = seen.read_text()
    check("connect_postgres" in out and "postgres://" in out, "no placeholder inside identifiers or URL schemes")
    check("Runs on postgres" in out, "a value that is everywhere (common word) is not spread to other files")

    # 4. restore never overwrites the user's edit made meanwhile
    base, ws = ws_dir()
    (ws / "app.py").write_text("x = 1\n")
    a = Agent(ws, "sh -c 'sleep 1.5; echo agent >> app.py' x")
    a.prompt(10, "slow")
    time.sleep(0.6)
    (ws / "app.py").write_text("x = 1\nuser = True\n")
    a.wait(10)
    a.close()
    check((ws / "app.py").read_text() == "x = 1\nuser = True\n", "user's edit during the turn is kept")
    check("you changed them while the agent worked" in json.dumps(a.msgs), "the skipped file is reported")

    # 5. pre-commit checks staged build/ and .idea/ files
    repo = Path(tempfile.mkdtemp(prefix="elwind-pc-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM", "VG_"))}
    g = lambda *x: subprocess.run(["git", *x], cwd=repo, capture_output=True, env=env)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")
    (repo / ".idea").mkdir()
    (repo / ".idea" / "dataSources.xml").write_text(f'<property name="password" value="{KEY}"/>\n')
    (repo / "build").mkdir()
    (repo / "build" / "conf.py").write_text(f'STRIPE = "{KEY}"\n')
    g("add", "-f", ".")
    r = subprocess.run([sys.executable, str(ROOT / "acp" / "elwind_precommit.py")], cwd=repo, capture_output=True,
                       text=True, env=env)
    check(r.returncode == 1 and "build/conf.py" in r.stderr, f"pre-commit blocks a staged build/ file ({r.returncode})")

    # 6. policy without tomllib, and an unreadable one
    t = '[prompt]\nguard = "confirm"  # ask\n[send]\nnever = [\n  "secrets/**",\n]\n'
    check(policy.mini_toml(t) == {"prompt": {"guard": "confirm"}, "send": {"never": ["secrets/**"]}},
          "the small TOML reader reads the policy keys")
    d = Path(tempfile.mkdtemp())
    (d / ".elwind.toml").write_text("[prompt\nguard = confirm\n")
    check(policy.load(d)["guard"] == "confirm", "an unreadable .elwind.toml fails closed (guard=confirm)")

    # 7. envfix: unique env names, CRLF kept
    d = Path(tempfile.mkdtemp(prefix="elwind-ef-"))
    (d / "a").mkdir()
    (d / "b").mkdir()
    (d / "a" / "billing.py").write_bytes(f'STRIPE_KEY = "{KEY}"\r\nX = 1\r\n'.encode())
    (d / "b" / "refunds.py").write_text('STRIPE_KEY = "sk_live_9fK2mQ7xL4pR8vB1nC6dZz0q"\n')
    subprocess.run([sys.executable, str(ROOT / "acp" / "elwind_envfix.py"), "--project", str(d), "--apply", "--yes"],
                   capture_output=True, env=env)
    envf = (d / ".env").read_text()
    check("STRIPE_KEY=" in envf and "STRIPE_KEY_2=" in envf, "two different keys get two env names")
    check(b"\r\n" in (d / "a" / "billing.py").read_bytes() and
          b"\nX" not in (d / "a" / "billing.py").read_bytes().replace(b"\r\nX", b""), "CRLF line endings kept")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
