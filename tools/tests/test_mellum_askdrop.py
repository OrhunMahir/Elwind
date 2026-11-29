"""Rule-dropped values that Mellum2 is asked about (router.ASK_DROP), offline: a scripted fake server on
127.0.0.1, fake key, no network. The fixture is made up here: values under key names the rules do not know.

- they are asked after the gray zone, in batches of their own, at most MELLUM_MAX_DROP values per repo
- SECRET masks one, SAFE and UNSURE leave it (MELLUM_DROP_UNSURE=mask: UNSURE masks it); a value that was
  not asked is left as the rules decided
- no answer (garbage, a cut-off answer, 429 until the time budget ends) leaves them dropped, while the gray
  zone fails closed
- every request refused, or Mellum2 unreachable: the output is byte for byte the plain rules one, and
  sanitize ends inside GATEWAY_BUDGET_S (the extra questions share the gray zone's deadline)
- VG_ASK_DROP= (empty) asks none of them; without Mellum2 the output equals plain rules
- a rule-dropped candidate whose span another candidate masks anyway is not asked

python3 tools/tests/test_mellum_askdrop.py
"""
import json
import os
import re
import subprocess
import sys
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import gateway  # noqa: E402
import mellum  # noqa: E402
import router  # noqa: E402
import rules  # noqa: E402

ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


SLOTS = ["Wq8Lm2Xc", "Hd4Kp9Zt", "Bn6Rv3Yw", "Tj5Ms8Qe", "Lc2Xf7Ga", "Pz9Dk4Vu", "Yr3Nb6Ho", "Gm7Sw2Ji", "Ke8Tq5Lx",
         "Vd4Hc9Rp", "Zs6Jn3Fb", "Qa5Wg8Mk", "Xu2Py7Dc", "Rf9Lz4Tn", "Ob3Vk6Se", "Ih7Cq2Gw", "Mw4Bx9Kd", "Dn8Fr5Zj"]
GRAY = "Tr0ub4dor-horse-battery"  # under a password key: the rules mask it, its bucket is in the gray zone
REPO = {"svc/slots.py": "".join(f'slot_{i:02d} = "{v}"\n' for i, v in enumerate(SLOTS)),
        "app/config.py": f'DB_PASSWORD = "{GRAY}"\n'}
SEEN = []  # per request: the values it asked about, in order
LAST = {}  # of the last run: "dt" wall time of sanitize, "out" the sanitized files


def server(reply):
    """reply(values) -> answer text, or an int HTTP status"""
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            vals = re.findall(r"(?m)^\d+: \[[^\]]*\] value '([^']*)'", body["messages"][0]["content"])
            SEEN.append(vals)
            r = reply(vals)
            code, content = (r, "") if isinstance(r, int) else (200, r)
            out = json.dumps({"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 10}}).encode()
            self.send_response(code)
            if code == 429:
                self.send_header("Retry-After", "1")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv.shutdown


def run(url, args=("--mellum",), extra=None):
    tmp = Path(tempfile.mkdtemp(prefix="elwind-ad-"))
    src, dst = tmp / "in", tmp / "out"
    for rel, text in REPO.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_", "CONTEXT_"))}
    env.update(MELLUM_URL=url, MELLUM_KEY="fake-test-key", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1",
               MELLUM_RETRIES="2", MELLUM_THREADS="1", CONTEXT_MELLUM="0", **(extra or {}))
    del SEEN[:]
    t = time.monotonic()
    r = subprocess.run([sys.executable, str(ROOT / "gateway" / "gateway.py"), *args, "sanitize", "--in", str(src),
                        "--out", str(dst), "--map", str(tmp / "mapping.json")], env=env, capture_output=True,
                       text=True, timeout=120)
    LAST["dt"] = time.monotonic() - t
    assert r.returncode == 0, r.stderr[-400:]
    out = "".join((dst / rel).read_text() for rel in REPO)
    LAST["out"] = out
    return {v for v in SLOTS + [GRAY] if v not in out}, [list(v) for v in SEEN]


def lines(vals, verdict):
    return "\n".join(f"{n}: {verdict(v)}" for n, v in enumerate(vals, 1))


def main():
    # the fixture is what this test needs: every slot value is rule-dropped and in a bucket of ASK_DROP
    cands, _ = rules.detect(dict(REPO))
    slot_c = [c for c in cands["svc/slots.py"]]
    check(len(slot_c) == len(SLOTS) and all(router.ask_dropped(c) and router.route(c, rules.MASK) == "ask" for c in slot_c),
          f"fixture: {len(slot_c)} of {len(SLOTS)} made-up values are rule-dropped candidates of ASK_DROP")
    gray_c = cands["app/config.py"][0]
    check(router.route(gray_c, rules.MASK) == "ask" and gray_c.score >= rules.MASK
          and router.priority(gray_c) < min(router.priority(c) for c in slot_c),
          "fixture: the password is a gray-zone candidate and is asked before every rule-dropped one")

    # 1. order, batch size and cap; SECRET masks, SAFE and UNSURE leave, not asked stays
    pick = {}

    def first_secret(vals):
        if GRAY in vals:
            return lines(vals, lambda v: "SECRET")
        pick.setdefault("secret", vals[0])
        if len(vals) > 1:
            pick.setdefault("unsure", vals[1])
        return lines(vals, lambda v: "SECRET" if v == pick["secret"] else "UNSURE" if v == pick.get("unsure") else "SAFE")

    url, stop = server(first_secret)
    hidden, seen = run(url)
    _, seen2 = run(url)
    stop()
    asked = [v for req in seen for v in req if v in SLOTS]
    check(seen and seen[0] == [GRAY], f"the gray zone is asked first, in a request of its own ({[len(r) for r in seen]})")
    check(len(asked) == 12 == len(set(asked)) and all(len(r) <= 6 for r in seen[1:]),
          f"12 rule-dropped values are asked, at most 6 per request ({len(asked)} asked, sizes {[len(r) for r in seen[1:]]})")
    check(hidden == {GRAY, pick["secret"]}, f"only the value called SECRET is hidden; SAFE, UNSURE and not asked stay ({len(hidden) - 1} slot hidden)")
    check(seen2 == seen, "a second run asks the same values in the same order")
    url, stop = server(first_secret)
    hidden, _ = run(url, extra={"MELLUM_DROP_UNSURE": "mask"})
    stop()
    check(hidden == {GRAY, pick["secret"], pick["unsure"]}, "MELLUM_DROP_UNSURE=mask: a rule-dropped value answered UNSURE is hidden too")

    # 2. no answer: the rule-dropped values stay, the gray zone fails closed
    url, stop = server(lambda vals: "I cannot decide this.")
    hidden, seen = run(url)
    stop()
    check(hidden == {GRAY} and len(seen) >= 3, f"an answer without verdicts: no slot value is hidden, the password is ({len(seen)} requests)")
    url, stop = server(lambda vals: lines(vals, lambda v: "SAFE") if GRAY in vals else 429)
    hidden, seen = run(url, extra={"GATEWAY_BUDGET_S": "20"})
    stop()
    n429 = sum(1 for r in seen if GRAY not in r)
    check(not hidden and n429 >= 2, f"429 until the time budget ends: no slot value is hidden ({n429} refused requests)")
    url, stop = server(lambda vals: lines(vals[:-1], lambda v: "SAFE"))
    hidden, seen = run(url, extra={"MELLUM_MAX_DROP": "3"})
    stop()
    n = len({v for r in seen for v in r if v in SLOTS})
    check(hidden == {GRAY} and n == 3,
          f"a cut-off answer: the unanswered slot value stays dropped, the unanswered password is hidden (MELLUM_MAX_DROP=3: {n} asked)")

    # 2b. Mellum2 gives nothing at all: the output is the plain rules one, and the extra questions do not
    #     outlive the time budget (they share the one deadline of GATEWAY_BUDGET_S with the gray zone)
    run("http://127.0.0.1:9", args=())
    plain_out = LAST["out"]
    url, stop = server(lambda vals: 429)
    _, seen = run(url, extra={"GATEWAY_BUDGET_S": "20"})
    stop()
    check(LAST["out"] == plain_out and len(seen) >= 2 and LAST["dt"] < 25,
          f"every request refused (429): same bytes as plain rules, done inside the 20 s budget ({LAST['dt']:.0f} s, {len(seen)} requests)")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    dead = s.getsockname()[1]
    s.close()
    run(f"http://127.0.0.1:{dead}", extra={"MELLUM_TRIP": "2"})  # nothing listens there
    check(LAST["out"] == plain_out, "Mellum2 unreachable: same bytes as plain rules")

    # 3. switched off / offline
    url, stop = server(lambda vals: lines(vals, lambda v: "SECRET"))
    hidden, seen = run(url, extra={"VG_ASK_DROP": ""})
    check(hidden == {GRAY} and seen == [[GRAY]], "VG_ASK_DROP= (empty): only the gray zone is asked")
    plain, seen = run(url, args=())
    routed, seen_r = run(url, args=("--route",))
    stop()
    check(plain == routed == {GRAY} and not seen and not seen_r, "without Mellum2 nothing is asked and the rules decide")

    # 4. a rule-dropped candidate under a span that is masked anyway is not asked
    text = 'slot_00 = "Wq8Lm2Xc"\nslot_01 = "Hd4Kp9Zt"\n'
    a, b = text.index("Wq8Lm2Xc"), text.index("Hd4Kp9Zt")
    cs = {"x.py": [rules.Cand(a, a + 8, 0.28, "assign:neutral", 1), rules.Cand(a, a + 8, 0.95, "fixture:confident", 1),
                   rules.Cand(b, b + 8, 0.28, "assign:neutral", 2)]}
    got = []
    real = mellum.decide
    mellum.decide = lambda gray, files, t0, priority=None, ctx=None: got.extend(gray) or {}
    try:
        spans = gateway.decide({"x.py": text}, cs, True, True, 0.0)
    finally:
        mellum.decide = real
    check([(c.start, c.kind) for _, c in got] == [(b, "assign:neutral")] and (a, a + 8) in spans["x.py"] and (b, b + 8) not in spans["x.py"],
          "a rule-dropped candidate whose span is masked anyway is not asked; the other one is")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
