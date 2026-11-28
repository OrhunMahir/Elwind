"""Elwind Vault inside Air: /vault and /copy are answered by the agent itself, never sent to an LLM. Offline.

Checks: the agent announces both commands; /vault lists placeholders with first characters only and makes no LLM
call; /copy without the owner's confirmation copies nothing; /copy after confirmation hands the value to the
clipboard helper on stdin and the chat answer never contains it.
    python3 tools/tests/test_acp_vault_cmd.py
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_acp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "acp"))
SECRETS = ["Wq7!vR2pLx9z", "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"]
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def agent_turns():
    srv = HTTPServer(("127.0.0.1", 0), test_acp.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    env = dict(os.environ, MELLUM_URL=f"http://127.0.0.1:{srv.server_port}", MELLUM_KEY="x", VG_OFFLINE="1",
               NO_PROXY="127.0.0.1")
    env.pop("VG_DOWNSTREAM", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)

    def tx(m):
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()

    def until(i):
        seen = []
        while True:
            m = json.loads(p.stdout.readline())
            seen.append(m)
            if m.get("id") == i:
                return seen

    tx({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}})
    until(1)
    tx({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": str(ws), "mcpServers": []}})
    sid = until(2)[-1]["result"]["sessionId"]
    test_acp.SEEN.clear()
    out = {}
    for i, cmd in ((3, "/vault"), (4, "/copy <DB_PASSWORD_1>")):
        tx({"jsonrpc": "2.0", "id": i, "method": "session/prompt", "params": {"sessionId": sid, "prompt": [
            {"type": "text", "text": cmd}]}})
        out[cmd] = json.dumps(until(i))
    p.stdin.close()
    p.wait(timeout=30)
    srv.shutdown()
    return out, list(test_acp.SEEN)


def main():
    out, seen = agent_turns()
    allmsgs = "\n".join(out.values())
    check("available_commands_update" in allmsgs and "\"copy\"" in allmsgs, "agent announces /vault and /copy to Air")
    check("<DB_PASSWORD_1>" in out["/vault"] and "Wq7!" in out["/vault"], "/vault lists placeholders, first characters")
    check(not any(v in allmsgs for v in SECRETS), "no full value in any chat message")
    check(not seen, "no LLM call for /vault or /copy")
    if sys.platform != "darwin":
        check("Not copied" in out["/copy <DB_PASSWORD_1>"], "/copy without Touch ID: nothing copied, no fallback")

    import elwind_acp as acp
    import elwind_vault as vault
    acp.log = lambda *a: None
    os.environ["VG_OFFLINE"] = "1"
    s = acp.Session(str(ROOT / "demo" / "sample_app"))
    with tempfile.TemporaryDirectory() as d:
        got, argv, fake = Path(d) / "stdin", Path(d) / "argv", Path(d) / "clip"
        fake.write_text(f"#!/bin/sh\necho \"$@\" > {argv}\ncat > {got}\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        vault.owner_ok = lambda reason: (False, "refused: not confirmed")
        ans = acp.vault_command(s, "/copy <DB_PASSWORD_1>")
        check("Not copied" in ans and not got.exists(), "/copy denied: nothing copied")
        vault.owner_ok = lambda reason: (True, "")
        vault.helper = lambda name: fake
        ans = acp.vault_command(s, "/copy <DB_PASSWORD_1>")
        for _ in range(50):
            if got.exists() and got.read_text():
                break
            time.sleep(0.1)
        check(got.read_text() == SECRETS[0], "/copy confirmed: value reaches the clipboard helper on stdin")
        check(SECRETS[0] not in ans and SECRETS[0] not in argv.read_text(), "value not in the chat answer or argv")
    check(acp.vault_command(s, "fix the bug") is None, "normal prompts are not vault commands")
    shutil.rmtree(s.work, ignore_errors=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
