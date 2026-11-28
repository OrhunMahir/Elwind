"""Policy test for the Elwind ACP agent (.elwind.toml), offline against the fake LLM from test_acp.py.

Workspace = demo/sample_app plus a .env, a key file and secrets/, with
    [prompt] guard = "confirm"   [send] never = ["secrets/**"]   [audit] enabled = true
Checks:
  * "Don't send" on the permission request: the LLM is never called, the turn ends, audit says not_sent
  * "Send masked": .env, *.pem and secrets/ never reach the LLM, no real value either
  * the agent's egress check reports 0 real values; the audit log has counts only, no secret value
  * temp copies and the mapping file are gone after each turn
    python3 tools/tests/test_acp_policy.py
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
ENV_SECRET = "envOnlyValue_9fK2mQ7x"
PEM = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n-----END PRIVATE KEY-----\n"
VAULT_NOTE = "vault-note-Hj4kP0qZ"


def main():
    srv = HTTPServer(("127.0.0.1", 0), test_acp.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    (ws / ".env").write_text(f"API_TOKEN={ENV_SECRET}\n")
    (ws / "deploy.pem").write_text(PEM)
    (ws / "secrets").mkdir()
    (ws / "secrets" / "notes.txt").write_text(VAULT_NOTE + "\n")
    (ws / ".elwind.toml").write_text('[prompt]\nguard = "confirm"\n[send]\nnever = ["secrets/**"]\n[audit]\nenabled = true\n')
    typed = "Zt8kq2Lmv0pQ"
    tmp = Path(tempfile.mkdtemp())
    env = dict(os.environ, MELLUM_URL=f"http://127.0.0.1:{srv.server_port}", MELLUM_KEY="x", VG_OFFLINE="1",
               NO_PROXY="127.0.0.1", TMPDIR=str(tmp))
    env.pop("VG_DOWNSTREAM", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)

    def tx(m):
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()

    def turn(i, sid, answer_option):
        """sends a prompt, answers the permission request with answer_option, returns (result, notes, asked)"""
        tx({"jsonrpc": "2.0", "id": i, "method": "session/prompt", "params": {"sessionId": sid, "prompt": [
            {"type": "text", "text": f"Raise the db timeout to 30. The admin password is password={typed}"}]}})
        notes, asked = [], False
        while True:
            m = json.loads(p.stdout.readline())
            if m.get("method") == "session/request_permission":
                asked = True
                tx({"jsonrpc": "2.0", "id": m["id"],
                    "result": {"outcome": {"outcome": "selected", "optionId": answer_option}}})
            elif m.get("id") == i:
                return m, notes, asked
            else:
                notes.append(m)

    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    tx({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}})
    json.loads(p.stdout.readline())
    tx({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": str(ws), "mcpServers": []}})
    sid = json.loads(p.stdout.readline())["result"]["sessionId"]

    r, notes, asked = turn(3, sid, "cancel")
    check(asked, "guard=confirm asks before sending a message with a secret")
    check(r.get("result", {}).get("stopReason") == "end_turn", "\"Don't send\": the turn ends normally")
    check(not test_acp.SEEN, "\"Don't send\": the LLM was never called")
    check("TIMEOUT = 5" in (ws / "app" / "config.py").read_text(), "\"Don't send\": workspace unchanged")

    r, notes, asked = turn(4, sid, "send")
    p.stdin.close()
    p.wait(timeout=30)
    sent = "\n".join(test_acp.SEEN)
    check(asked and len(test_acp.SEEN) == 1, "\"Send masked\": exactly one LLM call")
    check(ENV_SECRET not in sent and ".env" not in sent, ".env never sent")
    check("PRIVATE KEY" not in sent and "deploy.pem" not in sent, "key file never sent")
    check(VAULT_NOTE not in sent and "secrets/notes.txt" not in sent, "policy path secrets/** never sent")
    check(typed not in sent and "Wq7!vR2pLx9z" not in sent, "no real value from code or message sent")
    texts = json.dumps(notes)
    check("0 real value(s) in it" in texts, "egress check reported 0 real values")
    check("TIMEOUT = 30" in (ws / "app" / "config.py").read_text(), "edit restored into the workspace")
    audit = (ws / ".elwind" / "audit.jsonl").read_text().splitlines()
    recs = [json.loads(x) for x in audit]
    check([x["decision"] for x in recs] == ["not_sent", "sent"], f"audit has both turns ({[x['decision'] for x in recs]})")
    check(recs[-1].get("real_values_sent") == 0 and recs[-1].get("files_held_back", 0) >= 3,
          f"audit counts: {recs[-1]}")
    raw = "\n".join(audit)
    check(all(v not in raw for v in (typed, "Wq7!vR2pLx9z", ENV_SECRET, VAULT_NOTE)), "audit log holds no secret value")
    left = [q for q in tmp.rglob("*") if q.name in ("mapping.json", "raw", "shadow", "restored")]
    check(not left, f"temp copies and mapping wiped ({left[:3]})")
    srv.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
