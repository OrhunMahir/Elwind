"""Prompt guard modes "notify" and "off" of the Elwind ACP agent, offline against the fake LLM from test_acp.py.
("confirm" is covered by test_acp_policy.py.)

  notify: never asks, shows a "Hold on" notice, sends the masked message, no real value reaches the LLM
  off:    never asks, no notice, still masks: the guard only changes what the user is told, never what is sent
    python3 tools/tests/test_acp_guard_modes.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_acp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TYPED = "Zt8kq2Lmv0pQ"
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def one_turn(port: int, mode: str):
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    (ws / ".elwind.toml").write_text(f'[prompt]\nguard = "{mode}"\n')
    env = dict(os.environ, MELLUM_URL=f"http://127.0.0.1:{port}", MELLUM_KEY="x", VG_OFFLINE="1", NO_PROXY="127.0.0.1")
    env.pop("VG_DOWNSTREAM", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)

    def tx(m):
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()

    tx({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}})
    json.loads(p.stdout.readline())
    tx({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": str(ws), "mcpServers": []}})
    sid = json.loads(p.stdout.readline())["result"]["sessionId"]
    test_acp.SEEN.clear()
    tx({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": sid, "prompt": [
        {"type": "text", "text": f"Raise the db timeout to 30. The admin password is password={TYPED}"}]}})
    notes, asked = [], False
    while True:
        m = json.loads(p.stdout.readline())
        if m.get("method") == "session/request_permission":
            asked = True
            tx({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": "send"}}})
        elif m.get("id") == 3:
            break
        else:
            notes.append(json.dumps(m))
    p.stdin.close()
    p.wait(timeout=30)
    return asked, "\n".join(notes), "\n".join(test_acp.SEEN)


def main():
    srv = HTTPServer(("127.0.0.1", 0), test_acp.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for mode in ("notify", "off"):
        asked, notes, sent = one_turn(srv.server_port, mode)
        check(not asked, f"{mode}: never asks")
        check(("Hold on" in notes) == (mode == "notify"), f"{mode}: {'shows' if mode == 'notify' else 'no'} notice")
        check(sent and TYPED not in sent and "Wq7!vR2pLx9z" not in sent, f"{mode}: sent masked, no real value")
    srv.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
