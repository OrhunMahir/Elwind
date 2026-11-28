"""ACP agent hardening, offline (VG_OFFLINE=1, a fake shell agent as VG_DOWNSTREAM, no key, no network).

- the agent's writes into .env, .git or through a symlink never reach the real project; deletions are reported
- symlinks (a key under a harmless name, a directory outside the project) are not copied into the shadow copy
- placeholder-shaped text already in the project is never turned into a real value on restore
- session/cancel stops the agent at once and nothing it wrote lands
- a second prompt while one runs is refused instead of losing both edits
- the copy with real values is gone after a failed turn
- a short value masked in one file is masked in every other file too (not only from 20 characters on)

python3 tools/tests/test_acp_hardening.py
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


class Agent:
    def __init__(self, ws: Path, down: str):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM", "VG_"))}
        env.update(VG_OFFLINE="1", VG_DOWNSTREAM=down)
        self.p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        self.msgs = []
        self.send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}})
        self.wait(1)
        self.send({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": str(ws), "mcpServers": []}})
        self.sid = self.wait(2)["result"]["sessionId"]

    def send(self, m):
        self.p.stdin.write(json.dumps(m) + "\n")
        self.p.stdin.flush()

    def wait(self, i):
        while True:
            line = self.p.stdout.readline()
            if not line:
                return None
            m = json.loads(line)
            self.msgs.append(m)
            if m.get("method") == "session/request_permission":  # restore guard etc.: keep placeholders
                self.send({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "cancelled"}}})
            if m.get("id") == i and "method" not in m:
                return m

    def prompt(self, i, text):
        self.send({"jsonrpc": "2.0", "id": i, "method": "session/prompt",
                   "params": {"sessionId": self.sid, "prompt": [{"type": "text", "text": text}]}})

    def close(self):
        self.p.stdin.close()
        self.p.wait(10)


def ws_dir():
    base = Path(tempfile.mkdtemp(prefix="elwind-hard-"))
    (base / "ws").mkdir()
    return base, base / "ws"


def main():
    # 1. writes into held-back paths, deletions
    base, ws = ws_dir()
    (ws / "app.py").write_text('print("hi")\n')
    (ws / ".env").write_text(f"STRIPE={KEY}\n")
    (ws / ".git").mkdir()
    (ws / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    a = Agent(ws, "sh -c 'printf \"X=1\\n\" > .env; mkdir -p .git; echo garbage > .git/HEAD; rm app.py; "
                  "echo ok > new.py' x")
    a.prompt(10, "edit")
    a.wait(10)
    a.close()
    check(KEY in (ws / ".env").read_text(), ".env in the project untouched by the agent's write")
    check((ws / ".git" / "HEAD").read_text().startswith("ref:"), ".git untouched by the agent's write")
    check((ws / "app.py").exists(), "a file the agent deleted is kept (reported, not applied)")
    check((ws / "new.py").read_text() == "ok\n", "a new file the agent wrote is restored")
    texts = json.dumps(a.msgs)
    check("Deleted by the agent" in texts, "the deletion is reported in Air")

    # 2. symlinks are not copied, and not followed on restore
    base, ws = ws_dir()
    (ws / "app.py").write_text("x=1\n")
    outside = base / "outside"
    outside.mkdir()
    (outside / "creds").write_text("aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\n")
    os.symlink(outside, ws / "linked")
    os.symlink(outside / "creds", ws / "deploy")
    seen = base / "seen"
    a = Agent(ws, f"sh -c 'ls -a > {seen}; mkdir -p linked; echo NEW > linked/creds' x")
    a.prompt(10, "x")
    a.wait(10)
    a.close()
    listing = seen.read_text().split()
    check("deploy" not in listing and "linked" not in listing, f"symlinks not copied into the shadow ({listing})")
    check((outside / "creds").read_text().startswith("aws_secret"), "nothing written through a symlink outside")

    # 3. placeholder-shaped text already in the project stays literal
    base, ws = ws_dir()
    (ws / "README.md").write_text("Set the header to `Authorization: <API_KEY_1>` (placeholder).\n")
    (ws / "config.py").write_text('API_KEY = "Zx9aQ7mP2kL5vB8nC3dF6gH1jR4tY0wE"\n')
    a = Agent(ws, "sh -c 'echo more >> README.md' x")
    a.prompt(10, "docs")
    a.wait(10)
    a.close()
    readme = (ws / "README.md").read_text()
    check("Zx9aQ7mP2kL5" not in readme and "<API_KEY_1>" in readme, "doc placeholder text not turned into a key")

    # 4. cancel stops the agent and nothing lands
    base, ws = ws_dir()
    (ws / "app.py").write_text("x=1\n")
    a = Agent(ws, "sh -c 'sleep 3; echo x=2 > app.py' x")
    t0 = time.monotonic()
    a.prompt(10, "slow")
    time.sleep(0.6)
    a.send({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": a.sid}})
    r = a.wait(10)
    took = time.monotonic() - t0
    a.close()
    check(r and r.get("result", {}).get("stopReason") == "cancelled" and took < 2.5,
          f"cancel answered at once ({took:.1f}s)")
    time.sleep(3)
    check((ws / "app.py").read_text() == "x=1\n", "nothing the cancelled agent wrote landed")

    # 5. a second prompt while one runs is refused, the first edit lands
    base, ws = ws_dir()
    (ws / "app.py").write_text("x=1\n")
    a = Agent(ws, "sh -c 'sleep 1; echo x=2 >> app.py' x")
    a.prompt(10, "one")
    time.sleep(0.3)
    a.prompt(11, "two")
    a.wait(11)
    a.wait(10)
    a.close()
    check((ws / "app.py").read_text() == "x=1\nx=2\n", "concurrent prompt: first edit kept, second refused")
    check("still working on the previous message" in json.dumps(a.msgs), "the refusal is said in the chat")

    # 6. a failed turn leaves no copy with real values behind
    base, ws = ws_dir()
    (ws / "cfg.py").write_text(f'STRIPE = "{KEY}"\n')
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "elwind-acp-*")))
    a = Agent(ws, "/nonexistent-agent-for-test")
    a.prompt(10, "hi")
    r = a.wait(10)
    new = set(glob.glob(os.path.join(tempfile.gettempdir(), "elwind-acp-*"))) - before
    left = [p for d in new for p in Path(d).rglob("*") if p.is_file() and KEY in p.read_text(errors="replace")]
    a.close()
    check(r and r.get("error"), "the failing agent is reported as an error")
    check(not left, f"no file with the real key left in the temp dir after the error ({left})")

    # 7. a short value found in one file is masked in all files the downstream agent gets
    import shutil
    base, ws = ws_dir()
    shutil.rmtree(ws)
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    seen = base / "seen"
    a = Agent(ws, f"sh -c 'find . -type f -exec cat {{}} + > {seen}' x")
    a.prompt(10, "look")
    a.wait(10)
    a.close()
    dump = seen.read_text(errors="replace")
    check("Lena Hoffmann" not in dump and "Lena" in (ws / "README.md").read_text(),
          "a name masked in config.py is masked in the README too")
    check("real value(s) in it" not in json.dumps(a.msgs) or "0 real value" in json.dumps(a.msgs),
          "the egress check finds no real value")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
