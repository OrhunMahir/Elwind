"""Offline stand-in for the Mellum2 endpoint, to develop and measure gateway/mellum.py without the team key.

    python3 tools/mock_mellum.py --port 8765 --labels bench/dev --accuracy 0.85 --speed 20 &
    MELLUM_URL=http://127.0.0.1:8765 MELLUM_KEY=mock python3 organizers/score.py --bench bench/splits/val \
        --gateway "python3 gateway/gateway.py --mellum" --jobs 4

Answers in the OpenAI chat format the gateway expects. Verdicts come from the dev labels (an "oracle"):
a value is SECRET if it overlaps a labelled secret form of any dev repo. --accuracy flips each verdict with
probability 1 - accuracy, so the same run shows how much a Mellum2 of a given quality would gain or lose.
This tool reads labels; it is dev tooling only and never part of the image.

It also imitates the key: x-ratelimit-* headers, a tokens-per-minute and requests-per-minute window with
429 + Retry-After, ~260 completion tokens per item, latency = completion tokens / (160 tok/s * speed),
and optional faults (--fail 0.1 = 10% of requests answer 500, --empty 0.05 = empty content, --drop 0.05 =
an item is left out of the answer).
"""
import argparse
import ast
import json
import random
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ITEM_RE = re.compile(r"^(\d+): .*?⟦(.*?)⟧", re.M)
# older prompt format: `N: value 'abc' (kind) in line: ...`
REPR_RE = re.compile(r"""^(\d+): (?:\[[^\]\n]*\] )?value ('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")""", re.M)


def parse_items(prompt):
    items = ITEM_RE.findall(prompt)
    if items:
        return items
    out = []
    for n, r in REPR_RE.findall(prompt):
        try:
            out.append((n, ast.literal_eval(r)))
        except (ValueError, SyntaxError):
            out.append((n, r[1:-1]))
    return out


def load_truth(bench: Path):
    secrets, decoys = set(), set()
    for lab in bench.rglob("*.labels.json"):
        d = json.loads(lab.read_text())
        for s in d["secrets"]:
            secrets.update(f for f in s["forms"] if f and len(f) >= 3)
        for x in d["decoys"]:
            if x.get("value"):
                decoys.add(x["value"])
    return secrets, decoys


class State:
    def __init__(self, a):
        self.a = a
        self.lock = threading.Lock()
        self.window = deque()  # (time, tokens)
        self.rng = random.Random(a.seed)
        self.secrets, self.decoys = load_truth(Path(a.labels))
        self.secret_index = {}
        for f in self.secrets:  # index by 8-char chunks for fast overlap lookups
            for i in range(0, max(1, len(f) - 7), 4):
                self.secret_index.setdefault(f[i:i + 8], set()).add(f)
        self.total = {"requests": 0, "items": 0, "tokens": 0, "429": 0}

    def is_secret(self, v: str) -> bool:
        if v in self.secrets:
            return True
        if len(v) >= 8:
            for i in range(0, len(v) - 7):
                for f in self.secret_index.get(v[i:i + 8], ()):
                    if v in f or f in v:
                        return True
        return any(f in v for f in self.secrets if 3 <= len(f) < 8 and len(v) < 4 * len(f))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj, headers=None):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, str(v))
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        st: State = self.server.st
        a = st.a
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        prompt = body["messages"][-1]["content"]
        items = parse_items(prompt)
        pt = len(prompt) // 3
        ct = 260 * len(items) + 10
        now = time.monotonic()
        with st.lock:
            while st.window and st.window[0][0] < now - 60:
                st.window.popleft()
            used_t = sum(t for _, t in st.window)
            used_r = len(st.window)
            reset = 60 - (now - st.window[0][0]) if st.window else 60
            hdr = {"x-ratelimit-limit-requests": a.rpm, "x-ratelimit-limit-tokens": a.tpm,
                   "x-ratelimit-remaining-requests": max(0, a.rpm - used_r - 1),
                   "x-ratelimit-remaining-tokens": max(0, a.tpm - used_t - pt - ct),
                   "x-ratelimit-reset-requests": f"{reset:.0f}s", "x-ratelimit-reset-tokens": f"{reset:.0f}s"}
            if used_r + 1 > a.rpm or used_t + pt + ct > a.tpm:
                st.total["429"] += 1
                hdr["Retry-After"] = f"{max(1, reset / a.speed):.0f}"
                return self.send(429, {"error": "rate limited"}, hdr)
            st.window.append((now, pt + ct))
            st.total["requests"] += 1
            st.total["items"] += len(items)
            st.total["tokens"] += pt + ct
            fail = st.rng.random() < a.fail
            empty = st.rng.random() < a.empty
            lines = []
            for n, v in items:
                if st.rng.random() < a.drop:
                    continue
                truth = st.is_secret(v)
                if st.rng.random() > a.accuracy:
                    truth = not truth
                lines.append(f"{n}: {'SECRET' if truth else 'SAFE'}")
        time.sleep(ct / (160.0 * a.speed))
        if fail:
            return self.send(500, {"error": "internal"}, hdr)
        content = "" if empty else "\n".join(lines)
        self.send(200, {"choices": [{"message": {"role": "assistant", "content": content}}],
                        "usage": {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}}, hdr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--labels", default="bench/dev")
    ap.add_argument("--accuracy", type=float, default=1.0)
    ap.add_argument("--speed", type=float, default=20.0, help="time compression; 1 = real Mellum2 speed")
    ap.add_argument("--rpm", type=int, default=10_000)
    ap.add_argument("--tpm", type=int, default=10_000_000)
    ap.add_argument("--fail", type=float, default=0.0)
    ap.add_argument("--empty", type=float, default=0.0)
    ap.add_argument("--drop", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    srv.st = State(a)
    print(f"mock Mellum2 on :{a.port}, {len(srv.st.secrets)} secret forms, accuracy {a.accuracy}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print(srv.st.total)
