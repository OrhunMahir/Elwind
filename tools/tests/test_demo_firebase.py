"""Demo page, real-life Firebase scenario, rehearsal mode (--fake: no key, no network).

Switches the page to the Firebase example, runs the default task and checks: both keys masked, none of them in the
request, the web block restored with the real Android key. The editor holds the sample's invented keys whole, so Send
scans the full 39-character keys that are on screen.

python3 tools/tests/test_demo_firebase.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEY = re.compile(r"AIza[0-9A-Za-z_-]{35}")


def main():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {k: v for k, v in os.environ.items() if k not in ("MELLUM_KEY", "MELLUM_URL")}
    env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "elwind_view.py"), "--fake", "--no-browser",
                            "--port", str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"

    def call(path, body=None):
        req = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        return opener.open(req, timeout=120).read().decode()

    fails = []
    try:
        for _ in range(50):
            try:
                call("/api/info")
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise SystemExit("FAIL server did not start")
        sw = json.loads(call("/api/scenario", {"name": "firebase"}))
        info = json.loads(call("/api/info"))
        orig = json.loads(call("/api/original"))
        typed = orig["text"]  # what the editor holds: the page sends exactly this on Send
        raw = [call("/api/original"), call("/api/run", {"task": info["task"], "code": typed, "name": "firebase_options.dart"}),
               call("/api/reread", {}),
               call("/api/reveal", {"ph": "<SECRET_1>"}), call("/api/proof")]
        d = json.loads(raw[1])
        rr = json.loads(raw[2])
        after = "\n".join(d["after"])
        checks = {
            "switched": sw.get("ok") and info["scenario"] == "firebase" and info["edit"] == "lib/firebase_options.dart",
            "two keys protected": d["protected"] == 2 and d["by_cat"] == {"API key / token": 2},
            "nothing leaked": d["leaked"] == [] and rr["leaked"] == [],
            "restored": d["restored_ok"] and "FirebaseOptions web" in after and "return web;" in after,
            "web reuses android key": re.findall(r"apiKey: '([^']*)'", after)[0] == re.findall(r"apiKey: '([^']*)'", after)[1],
            "editor holds both whole keys": len(set(KEY.findall(typed))) == 2 and "…" not in typed,
            "leaked stays empty": d["leaked"] == [],
            "any other key still masked on screen": "AIzaSy…" in call("/api/run", {
                "task": "x", "code": "k = '" + "AIzaSy" + "Qw3e" * 8 + "Q'\n", "name": "k.py"}) + call("/api/original"),
            "back to sample": json.loads(call("/api/scenario", {"name": "sample"})).get("ok")
                              and json.loads(call("/api/info"))["edit"] == "app/config.py",
        }
        fails = [k for k, ok in checks.items() if not ok]
    finally:
        srv.terminate()
        srv.wait(10)
    print("FAIL " + ", ".join(fails) if fails else "ok: firebase scenario: both whole keys typed, both masked, restored")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
