"""Offline end-to-end test of the Elwind ACP agent (no Mellum2, no key, no network).

A fake OpenAI-compatible server on 127.0.0.1 plays the downstream LLM. It records what it receives and answers with
an edit of app/config.py that keeps the placeholder. The test checks:
  * the ACP handshake (initialize, session/new, session/prompt -> session/update notifications, stopReason)
  * no real secret from the workspace or from the user's message reaches the LLM
  * the edit lands in the real workspace with the real value restored
    python3 tools/tests/test_acp.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEEN = []


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = "\n".join(m["content"] for m in body["messages"])
        SEEN.append(text)
        m = re.search(r'STRIPE_KEY = "(<SECRET_\d+>)"', text)
        ph = m.group(1) if m else "MISSING"
        cfg = re.search(r"FILE: app/config.py\n```\n(.*?)```", text, re.S).group(1)
        new = cfg.replace("TIMEOUT = 5", "TIMEOUT = 30")
        ans = f"Raised the timeout. The Stripe key stays {ph}.\nFILE: app/config.py\n```\n{new}```"
        out = json.dumps({"choices": [{"message": {"content": ans}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def main():
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    secrets = ["Wq7!vR2pLx9z", "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq", "lena.hoffmann@gmail.com"]
    typed = "Zt8kq2Lmv0pQ"  # a password typed into the chat
    env = dict(os.environ, LLM_URL=f"http://127.0.0.1:{srv.server_port}", LLM_KEY="x", VG_OFFLINE="1",
               NO_PROXY="127.0.0.1")
    env.pop("MELLUM_KEY", None)
    env.pop("VG_DOWNSTREAM", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)

    def tx(m):
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()

    def rx(i):
        notes = []
        while True:
            m = json.loads(p.stdout.readline())
            if m.get("id") == i:
                return m, notes
            notes.append(m)

    tx({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}})
    r, _ = rx(1)
    assert r["result"]["protocolVersion"] == 1, r
    tx({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": str(ws), "mcpServers": []}})
    sid = rx(2)[0]["result"]["sessionId"]
    tx({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": sid, "prompt": [
        {"type": "text", "text": f"Raise the db timeout to 30. The admin password is password={typed}"}]}})
    r, notes = rx(3)
    p.stdin.close()
    assert r["result"]["stopReason"] == "end_turn", r
    kinds = [n["params"]["update"]["sessionUpdate"] for n in notes]
    assert "tool_call" in kinds and "agent_message_chunk" in kinds, kinds
    sent = "\n".join(SEEN)
    leaked = [s for s in secrets + [typed] if s in sent]
    assert not leaked, f"leaked to the LLM: {leaked}"
    cfg = (ws / "app" / "config.py").read_text()
    assert "TIMEOUT = 30" in cfg and secrets[1] in cfg and "<SECRET_" not in cfg, cfg
    answer = [n for n in notes if n["params"]["update"]["sessionUpdate"] == "agent_message_chunk"][0]
    assert secrets[1] in answer["params"]["update"]["content"]["text"]
    print("ACP test ok: handshake, nothing leaked, edit restored into the real workspace")


if __name__ == "__main__":
    main()
