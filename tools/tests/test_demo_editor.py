"""Presenter page, Live demo editor: whatever is typed is what the real gateway scans, sends and restores.

Rehearsal server (--fake, local stand-in LLM, no key): text that is not the sample (prose, .env, JSON) under any file
name, a judge's number typed into the task, an input with no secret, and bad input the server must refuse.

python3 tools/tests/test_demo_editor.py
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM", "VG_", "CONTEXT_"))}
    env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "elwind_view.py"), "--fake", "--no-browser", "--port",
                            str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    def run(body):
        req = urllib.request.Request(base + "/api/run", json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            return 200, json.loads(op.open(req, timeout=120).read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def masked(o):  # real values the gateway took out of the file and the task
        vals = {sg["t"] for f in o["files"] for r in f["rows"] for sg in r[0] if sg.get("ph")}
        return vals | {sg["t"] for sg in o["task_left"] if sg.get("ph")}

    try:
        for _ in range(80):
            try:
                op.open(base + "/", timeout=2).read()
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise SystemExit("FAIL server did not start")
        sample = (ROOT / "demo" / "sample_app" / "app" / "config.py").read_text()

        prose = ("Handover: the staging box is at 10.12.4.77, admin login is root / Tz8#kQ2vLm91.\n"
                 "Call me on +49 170 5559012 or mail jan.becker@gmail.com.\n")
        code, o = run({"task": "Summarize this note", "code": prose, "name": "handover.txt"})
        check(code == 200 and o["edit"] == "handover.txt", "prose under its own file name is scanned")
        check({"10.12.4.77", "Tz8#kQ2vLm91", "jan.becker@gmail.com"} <= masked(o), "prose: IP, password, email masked")
        check(o["leaked"] == [] and "Tz8#kQ2vLm91" not in json.dumps(o["task_right"]), "prose: 0 real values sent")
        check("Wq7!vR2pLx9z" not in json.dumps(o["files"]), "the sample file is not what was scanned")

        envf = "DATABASE_URL=postgres://app:Hj4k9LpQ2wE7@db.internal.acme.io:5432/app\nTIMEOUT=5\n"
        code, o = run({"task": "raise TIMEOUT to 30", "code": envf, "name": ".env"})
        check(code == 200 and "Hj4k9LpQ2wE7" in masked(o) and o["leaked"] == [], ".env: DSN password masked, 0 sent")

        number = "4829105736"  # the judge's number, typed into the task on stage
        code, o = run({"task": f'Set the db password to "{number}" and raise TIMEOUT in app/config.py to 30',
                       "code": sample})
        check(code == 200 and number in masked(o) and o["leaked"] == [], "judge's number masked, never sent")
        check(o["restored_ok"] and any(number in line for line in o["after"]), "judge's number restored into the file")

        code, o = run({"task": "raise TIMEOUT to 30", "code": "TIMEOUT = 5\n"})
        check(code == 200 and o["protected"] == 0 and o["leaked"] == [], "no secret: 0 protected, no error")
        code, o = run({"task": "anything", "code": ""})
        check(code == 200 and o["protected"] == 0, "empty editor: no error")

        code, o = run({"task": "x", "code": "a", "name": "../escape.py"})
        check(code == 400, "a path as file name is refused")
        code, o = run({"task": "x", "name": "config.py"})
        check(code == 400, "a file name without code is refused")
        code, o = run({"task": "x", "code": "a" * 200_001})
        check(code == 413, "an editor over the size limit is refused")
    finally:
        srv.terminate()
        srv.wait()
    print("demo editor ok" if ok else "demo editor FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
