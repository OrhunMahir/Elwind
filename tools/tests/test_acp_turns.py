"""Two turns with the Elwind ACP agent (offline, fake LLM from test_acp.py).

  * placeholders are typed (<STRIPE_KEY_1>, <DB_PASSWORD_1>, ...) so the LLM keeps the meaning
  * turn 2 re-reads the project: still only placeholders, and the same names as in turn 1
  * a value seen in turn 1 is masked in turn 2 even where the detector alone would not flag it
    (bare in the message, no "password" next to it), and in the replayed history
    python3 tools/tests/test_acp_turns.py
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
TYPED = "Zt8kq2Lmv0pQ"
REAL = ["Wq7!vR2pLx9z", "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq", "lena.hoffmann@gmail.com", "10.42.7.19", TYPED]


def main():
    srv = HTTPServer(("127.0.0.1", 0), test_acp.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    env = dict(os.environ, MELLUM_URL=f"http://127.0.0.1:{srv.server_port}", MELLUM_KEY="x", VG_OFFLINE="1",
               NO_PROXY="127.0.0.1")
    env.pop("VG_DOWNSTREAM", None)
    p = subprocess.Popen([sys.executable, str(ROOT / "acp" / "elwind_acp.py")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)

    def call(i, method, params):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n")
        p.stdin.flush()
        while True:
            m = json.loads(p.stdout.readline())
            if m.get("id") == i and "method" not in m:
                return m

    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    call(1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}})
    sid = call(2, "session/new", {"cwd": str(ws), "mcpServers": []})["result"]["sessionId"]
    call(3, "session/prompt", {"sessionId": sid, "prompt": [
        {"type": "text", "text": f"Raise the db timeout to 30. The admin password is password={TYPED}"}]})
    call(4, "session/prompt", {"sessionId": sid, "prompt": [
        {"type": "text", "text": f"Open app/config.py again. Also note {TYPED} for later."}]})
    p.stdin.close()
    t1, t2 = test_acp.SEEN[0], test_acp.SEEN[1]
    check(re.search(r"<STRIPE_KEY_1>", t1) and re.search(r"<(DB_)?PASSWORD_\d+>", t1), "typed placeholders in turn 1")
    check(not re.search(r"<SECRET_\d+>", t1 + t2), "no generic <SECRET_n> reaches the LLM")
    check(not [v for v in REAL if v in t1], "turn 1: no real value sent")
    check(not [v for v in REAL if v in t2], f"turn 2 re-read + history: no real value sent ({[v for v in REAL if v in t2]})")
    check('STRIPE_KEY = "<STRIPE_KEY_1>"' in t2, "turn 2 keeps the same placeholder names")
    check(f"note {TYPED}" not in t2 and re.search(r"note <[A-Z_]+_\d+> for later", t2),
          "a value from turn 1 stays masked in turn 2 even without context")
    cfg = (ws / "app" / "config.py").read_text()
    check("TIMEOUT = 30" in cfg and REAL[1] in cfg and not re.search(r"<[A-Z_]+_\d+>", cfg), "workspace holds real values only")
    # the scored gateway is untouched: it still writes only generic <SECRET_n> (typed names live in acp/ only)
    out = Path(tempfile.mkdtemp())
    subprocess.run([sys.executable, str(ROOT / "gateway" / "gateway.py"), "--route", "sanitize", "--in",
                    str(ROOT / "demo" / "sample_app"), "--out", str(out / "s"), "--map", str(out / "m.json")], check=True)
    keys = list(json.loads((out / "m.json").read_text()))
    check(keys and all(re.fullmatch(r"<SECRET_\d+>", k) for k in keys), "scored gateway output format unchanged")
    srv.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
