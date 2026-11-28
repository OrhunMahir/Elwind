"""Mellum2 layer fails closed on odd answers, offline: scripted fake servers on 127.0.0.1, fake key, no network.

- answer content as a list of content parts -> read as text, the repo still gets output
- 429 with Retry-After -1 / nan in the context step -> no crash
- an answer whose body trickles in byte by byte -> cut at the time budget, not taken as a verdict
- a crash inside the Mellum2 layer -> the gateway still writes every file, the rules decide
- verdict parsing: "SAFELY", "Safe-looking", a second verdict word on the line, conflicting lines and an
  unclosed <think> never give SAFE

python3 tools/tests/test_mellum_failclosed.py
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import mellum  # noqa: E402

ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def server(handle):
    """handle(handler) answers one POST; returns (url, stop)"""
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                handle(self)
            except (BrokenPipeError, ConnectionResetError):
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv.shutdown


def answer(h, content, code=200, headers=None):
    body = json.dumps({"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 10}}).encode()
    h.send_response(code)
    for k, v in (headers or {}).items():
        h.send_header(k, v)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


REPO = {"app/config.py": 'DB_PASSWORD = "Tr0ub4dor-horse-battery"\nAPI_TOKEN = "tok_9fK2mQ7xL4pR8vB1nC6d"\n'
                         'HOST = "db.internal.example"\n'}


def gateway(url, extra=None, timeout=120):
    tmp = Path(tempfile.mkdtemp(prefix="elwind-fc-"))
    src, dst = tmp / "in", tmp / "out"
    for rel, text in REPO.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_", "CONTEXT_"))}
    env.update(MELLUM_URL=url, MELLUM_KEY="fake-test-key", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1",
               MELLUM_RETRIES="2", **(extra or {}))
    t = time.monotonic()
    r = subprocess.run([sys.executable, str(ROOT / "gateway" / "gateway.py"), "--mellum", "sanitize", "--in", str(src),
                        "--out", str(dst), "--map", str(tmp / "mapping.json")], env=env, capture_output=True,
                       text=True, timeout=timeout)
    took = time.monotonic() - t
    out = {rel: (dst / rel).read_text() for rel in REPO if (dst / rel).exists()}
    return r, out, took


def main():
    # 1. content parts list: read as text, run finishes
    url, stop = server(lambda h: answer(h, [{"type": "text", "text": "1: SECRET\n2: SECRET\n3: SECRET"}]))
    r, out, _ = gateway(url)
    stop()
    check(r.returncode == 0 and len(out) == len(REPO), f"content-parts answer: gateway finishes ({r.returncode})")
    check("tok_9fK2mQ7xL4pR8vB1nC6d" not in out.get("app/config.py", "tok_"), "content-parts answer: token masked")
    check(mellum.text_of([{"type": "text", "text": "1: "}, {"type": "text", "text": "SAFE"}]) == "1: SAFE"
          and mellum.text_of(None) == "" and mellum.text_of({"x": 1}) == "", "text_of reads parts, rejects odd types")

    # 2. 429 with a negative / NaN Retry-After
    for ra in ("-1", "nan"):
        url, stop = server(lambda h, ra=ra: answer(h, "", 429, {"Retry-After": ra}))
        r, out, took = gateway(url, {"GATEWAY_BUDGET_S": "30"})
        stop()
        check(r.returncode == 0 and len(out) == len(REPO), f"Retry-After {ra}: no crash ({r.returncode}, {took:.0f}s)")
    check(mellum.retry_after("-1") == 0.0 and mellum.retry_after("nan") == 6.0, "retry_after clamps -1 and nan")

    # 3. a drip-fed body is cut at the budget
    def drip(h):
        body = json.dumps({"choices": [{"message": {"content": "1: SAFE\n2: SAFE\n3: SAFE"}}]}).encode()
        h.send_response(200)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        for b in body:
            h.wfile.write(bytes([b]))
            h.wfile.flush()
            time.sleep(0.5)

    url, stop = server(drip)
    r, out, took = gateway(url, {"GATEWAY_BUDGET_S": "16", "CONTEXT_MELLUM": "0"}, timeout=200)
    stop()
    check(r.returncode == 0 and took < 30, f"drip-fed answer cut at the budget ({took:.0f}s, budget 16s)")
    check("tok_9fK2mQ7xL4pR8vB1nC6d" not in out.get("app/config.py", "tok_"),
          "drip-fed SAFE not taken as a verdict (rules decide)")

    # 4. a crash in the layer: still every file out
    url, stop = server(lambda h: answer(h, "1: SECRET"))
    r, out, _ = gateway(url, {"MELLUM_BATCH": "not-a-number"})
    stop()
    check(r.returncode == 0 and len(out) == len(REPO) and "rules decide" in r.stderr,
          f"exception in the Mellum2 layer: output written, rules decide ({r.returncode})")

    # 5. verdict parsing
    P = mellum.parse_verdicts
    check(P("1: SAFE\n2: SECRET\n3: UNSURE") == {1: False, 2: True, 3: mellum.UNSURE}, "plain verdicts")
    check(P("1: SAFE (public docs host)") == {1: False}, "a short reason after SAFE keeps SAFE")
    check(P("1. **SAFE**") == {1: False}, "markdown bold verdict")
    check(1 not in P("1: SAFELY a secret, SECRET") or P("1: SAFELY a secret, SECRET")[1] is True, "SAFELY is not SAFE")
    check(P("1: Safe-looking but SECRET").get(1, True) is True, "Safe-looking is not SAFE")
    check(P("1: SAFE? no. SECRET") == {1: True}, "second verdict word on the line: SECRET")
    check(P("1: SECRET\n1: SAFE") == {1: True}, "conflicting lines for one number: SECRET")
    check(P("<think>1: SAFE") == {}, "unclosed <think>: no verdict")
    check(P("<think>1: SAFE maybe</think>\n1: SECRET") == {1: True}, "only the text after </think> counts")
    # the real model often copies the placeholder of the answer format: "N: SECRET" on every line
    check(P("N: SECRET\nN: SAFE\nN: UNSURE", 3) == {1: True, 2: False, 3: mellum.UNSURE}, "unnumbered lines count by position")
    check(P("N: SECRET\nN: SAFE", 3) == {}, "one line short: nothing is read")
    check(P("N: SECRET\nN: SAFE\nN: SAFE", 2) == {}, "one line too many: nothing is read")
    check(P("N: SECRET\nN: SAFE") == {}, "no expected count: nothing is read")
    check(P("1: SECRET\nN: SAFE", 2) == {1: True}, "a numbered line: only numbered lines count")
    check(P("Verdicts:\nN: SECRET\nN: SAFE", 2) == {}, "a line that is not a verdict: nothing is read")
    check(P("N: NOT SAFE", 1) == {} and P("Not SAFE", 1) == {}, "NOT SAFE is not SAFE")
    check(P("N: SAFE? no. SECRET\nN: SAFE", 2) == {1: True, 2: False}, "second verdict word on an unnumbered line: SECRET")
    check(P("- N: **SAFE**\n- N: **SECRET**", 2) == {1: False, 2: True}, "unnumbered markdown lines")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
