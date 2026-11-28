"""Elwind's ACP agent against the official ACP TypeScript SDK client (strict schema), with a fake LLM.

    npm i --prefix /tmp/acpsdk @agentclientprotocol/sdk@2.12.0
    python3 tools/acp_sdk/check.py /tmp/acpsdk

Goes through acp/elwind-acp --offline (the launcher Air starts): initialize, session/new, one prompt with a
typed password. Passes if the SDK raises no protocol error, the turn ends with end_turn, nothing real reached
the LLM, and the edit is in the workspace with the real values.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "tests"))
import test_acp  # noqa: E402  (fake LLM)


def main():
    prefix = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/acpsdk")
    shutil.copy(Path(__file__).with_name("client.mjs"), prefix / "client.mjs")
    srv = HTTPServer(("127.0.0.1", 0), test_acp.Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ws = Path(tempfile.mkdtemp()) / "ws"
    shutil.copytree(ROOT / "demo" / "sample_app", ws)
    (ws.parent / "empty.env").write_text("")
    env = dict(os.environ, MELLUM_URL=f"http://127.0.0.1:{srv.server_port}", MELLUM_KEY="x", VG_OFFLINE="1",
               NO_PROXY="127.0.0.1",
               ELWIND_ENV=str(ws.parent / "empty.env"))  # an empty env file: never the real key on this machine
    for k in ("VG_DOWNSTREAM",):
        env.pop(k, None)
    r = subprocess.run(["node", "client.mjs", str(ROOT / "acp" / "elwind-acp"), str(ws)], cwd=prefix, env=env,
                       capture_output=True, text=True, timeout=120)
    print(r.stdout)
    cfg = (ws / "app" / "config.py").read_text()
    leaked = [s for s in ("Wq7!vR2pLx9z", "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq", "Zt8kq2Lmv0pQ")
              if any(s in t for t in test_acp.SEEN)]
    ok = (r.returncode == 0 and "SDK CLIENT OK" in r.stdout and "STOP end_turn" in r.stdout
          and "Error" not in r.stdout + r.stderr and not leaked
          and "TIMEOUT = 30" in cfg and "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq" in cfg)
    print("ACP SDK check", "ok" if ok else f"FAILED (leaked={leaked})\n{r.stderr[-1500:]}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
