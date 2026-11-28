"""gateway/mellum.py against the fake endpoint tools/mock_mellum.py (127.0.0.1; no key, no tokens).

    python3 tools/tests/test_mellum_mock.py

Checks only the decide() contract, so it keeps working when the prompt or batching changes:
the oracle's secret is judged SECRET everywhere it occurs, a harmless value SAFE, and a broken or
unreachable endpoint ends well inside the time budget.
"""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import mellum  # noqa: E402
from rules import Cand  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  ({detail})"))
    if not ok:
        FAILS.append(name)


def start_mock(*args):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    p = subprocess.Popen([sys.executable, str(ROOT / "tools/mock_mellum.py"), "--port", str(port),
                          "--labels", str(ROOT / "bench/dev"), *args], stdout=subprocess.PIPE, text=True)
    p.stdout.readline()  # ready
    return p, f"http://127.0.0.1:{port}"


def env(**kv):
    for k in [k for k in os.environ if k.startswith(("MELLUM_", "GATEWAY_"))]:
        del os.environ[k]
    os.environ.update({k: str(v) for k, v in kv.items()})


lab = json.loads(sorted((ROOT / "bench/dev").glob("*.labels.json"))[0].read_text())
secret = next(f for s in lab["secrets"] for f in s["forms"] if len(f) >= 10 and "\n" not in f and "'" not in f)
files = {"a.py": f'TOKEN = "{secret}"\nNAME = "build-cache-dir"\n', "b.py": f'x = "{secret}"\n'}
ta, tb = files["a.py"], files["b.py"]
c1 = Cand(ta.index(secret), ta.index(secret) + len(secret), 0.4, "assign:neutral", 1)
c2 = Cand(ta.index("build-cache-dir"), ta.index("build-cache-dir") + 15, 0.6, "assign:neutral", 2)
c3 = Cand(tb.index(secret), tb.index(secret) + len(secret), 0.4, "assign:neutral", 1)
gray = [("a.py", c1), ("a.py", c2), ("b.py", c3)]
key = lambda rel, c: (rel, c.start, c.end)  # noqa: E731

mock, url = start_mock("--speed", "50")
try:
    env(MELLUM_URL=url, MELLUM_KEY="mock")
    out = mellum.decide(gray, files, time.monotonic())
    check("oracle: secret judged SECRET in both files", out.get(key("a.py", c1)) is True
          and out.get(key("b.py", c3)) is True, out)
    check("oracle: harmless value judged SAFE", out.get(key("a.py", c2)) is False, out)
finally:
    mock.terminate()

mock, url = start_mock("--fail", "1.0")
try:
    env(MELLUM_URL=url, MELLUM_KEY="mock", GATEWAY_BUDGET_S=200)
    t0 = time.monotonic()
    out = mellum.decide(gray, files, t0)
    dt = time.monotonic() - t0
    check("HTTP 500 on every request: never SAFE", not any(v is False for v in out.values()), out)
    check("HTTP 500 on every request: ends within 90 s", dt < 90, f"{dt:.0f}s")
finally:
    mock.terminate()

env(MELLUM_URL="http://127.0.0.1:9", MELLUM_KEY="mock", GATEWAY_BUDGET_S=200)  # nothing listens (no network)
t0 = time.monotonic()
out = mellum.decide(gray, files, t0)
dt = time.monotonic() - t0
check("unreachable: never SAFE", not any(v is False for v in out.values()), out)
check("unreachable: ends within 30 s", dt < 30, f"{dt:.0f}s")

print(f"{len(FAILS)} failed" if FAILS else "all ok")
sys.exit(1 if FAILS else 0)
