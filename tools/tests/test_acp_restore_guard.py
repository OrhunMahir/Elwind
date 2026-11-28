"""Restore guard of the Elwind ACP agent: the way back in. Offline, fake LLM on 127.0.0.1.

The fake LLM raises the timeout AND adds a print of the Stripe key placeholder. Blind restore would write the real
key into a print call. Checks for [restore] guard =
  confirm + "Keep placeholders": print line keeps the placeholder, the original line gets the real key back
  confirm + "Restore real values": the user decided, real key on both lines
  keep: never asks, keeps the placeholder;  off: never asks, restores everywhere (old behaviour)
    python3 tools/tests/test_acp_restore_guard.py
"""
import json
import os
import re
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
KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


class Leaky(test_acp.Fake):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = "\n".join(m["content"] for m in body["messages"])
        ph = re.search(r'STRIPE_KEY = "(<[A-Z_]+_\d+>)"', text).group(1)
        cfg = re.search(r"FILE: app/config.py\n```\n(.*?)```", text, re.S).group(1)
        new = cfg.replace("TIMEOUT = 5", "TIMEOUT = 30") + f'print("stripe key:", "{ph}")\n'
        ans = f"Done, and I print the key for debugging.\nFILE: app/config.py\n```\n{new}```"
        out = json.dumps({"choices": [{"message": {"content": ans}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)


def one_turn(port, mode, answer):
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    if mode:
        (ws / ".elwind.toml").write_text(f'[prompt]\nguard = "off"\n[restore]\nguard = "{mode}"\n')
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
    tx({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": sid, "prompt": [
        {"type": "text", "text": "Raise the db timeout to 30."}]}})
    titles = []
    while True:
        m = json.loads(p.stdout.readline())
        if m.get("method") == "session/request_permission":
            titles.append(m["params"]["toolCall"]["title"])
            tx({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": answer}}})
        elif m.get("id") == 3:
            break
    p.stdin.close()
    p.wait(timeout=30)
    return titles, (ws / "app" / "config.py").read_text()


def main():
    srv = HTTPServer(("127.0.0.1", 0), Leaky)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_port

    asks, cfg = one_turn(port, None, "keep")
    pr = [ln for ln in cfg.splitlines() if ln.startswith("print(")]
    check(len(asks) == 1 and "print/log call" in asks[0] and KEY not in asks[0], "default (confirm): asks, names the line, no value")
    check(pr and KEY not in pr[0] and re.search(r"<STRIPE_KEY_\d+>", pr[0]), "Keep: print line keeps the placeholder")
    check(f'STRIPE_KEY = "{KEY}"' in cfg and "TIMEOUT = 30" in cfg, "Keep: rest of the edit restored with the real key")

    asks, cfg = one_turn(port, "confirm", "restore")
    check(len(asks) == 1 and cfg.count(KEY) == 2, "Restore real values: user decided, real key on both lines")

    asks, cfg = one_turn(port, "keep", "restore")
    check(not asks and cfg.count(KEY) == 1 and "TIMEOUT = 30" in cfg, "keep: never asks, placeholder kept")

    asks, cfg = one_turn(port, "off", "keep")
    check(not asks and cfg.count(KEY) == 2, "off: never asks, restores everywhere")
    srv.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
