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
an item is left out of the answer). --fp-rate/--fn-rate give one-sided errors instead of --accuracy: real
Mellum2 mostly calls decoys SECRET (recall 0.987, precision 0.92 on sample 5). --unsure turns a share of the
wrong answers into `N: UNSURE`, to measure what an "I don't know" answer is worth.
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
    secrets, decoys, by_repo = set(), set(), {}
    for lab in bench.rglob("*.labels.json"):
        d = json.loads(lab.read_text())
        infra, dec = {}, set()
        for s in d["secrets"]:
            secrets.update(f for f in s["forms"] if f and len(f) >= 3)
            if s["category"] in ("Internal Host", "Internal IP"):
                for f in s["forms"]:
                    infra[f] = s["category"]
            elif s["category"].startswith("PII"):
                for f in s["forms"]:
                    infra[f] = "PII"
        for x in d["decoys"]:
            if x.get("value"):
                decoys.add(x["value"])
                dec.add(x["value"])
        if infra:
            by_repo[d["repo"]] = (infra, dec)
    return secrets, decoys, by_repo


HOSTLIKE = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$")
IPLIKE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
NAMELIKE = re.compile(r"^[A-ZÄÖÜ][a-zäöüß]+ [A-ZÄÖÜ][a-zäöüß-]+$")


def context_answer(st, prompt, rng, accuracy, mode="noisy"):
    """the repo-docs prompt of gateway/context.py: list the labelled facts that occur in the shown lines.
    mode "noisy": each fact is left out with probability 1 - accuracy, or (half of those) given the opposite kind.
    mode "wrong": plausible but wrong on purpose: public hosts and IPs listed as internal, internal hosts as
    public, the domains of public hosts as internal zones, real people as invented, internal nets left out."""
    shown = prompt.split("Lines:", 1)[-1]
    # which repo is this? the one whose labelled internal hosts/IPs occur most in the shown lines
    best, hits = None, 0
    for repo, (infra, _dec) in st.by_repo.items():
        n = sum(1 for v in infra if v in shown)
        if n > hits:
            best, hits = repo, n
    if best is None:
        return []
    infra, dec = st.by_repo[best]
    facts = []
    if mode == "wrong":
        out = []
        for v, cat in infra.items():
            if v in shown and cat == "Internal Host":
                out.append(f"PUBLIC_HOST: {v}")
            elif v in shown and cat == "PII" and NAMELIKE.match(v):
                out.append(f"FAKE_PERSON: {v}")
        for v in dec:
            if v in shown and HOSTLIKE.match(v):
                out.append(f"INTERNAL_HOST: {v}")
                out.append(f"INTERNAL_ZONE: {'.'.join(v.split('.')[-2:])}")
            elif v in shown and IPLIKE.match(v):
                out.append(f"INTERNAL_NET: {v}")
        return sorted(set(out))
    for v, cat in infra.items():
        if v in shown and cat != "PII":
            facts.append(("INTERNAL_NET" if cat == "Internal IP" else "INTERNAL_HOST", v))
    for v in dec:
        if v in shown:
            if HOSTLIKE.match(v):
                facts.append(("PUBLIC_HOST", v))
            elif IPLIKE.match(v):
                facts.append(("PUBLIC_IP", v))
            elif NAMELIKE.match(v):
                facts.append(("FAKE_PERSON", v))
    flip = {"INTERNAL_HOST": "PUBLIC_HOST", "PUBLIC_HOST": "INTERNAL_HOST", "INTERNAL_NET": "PUBLIC_IP",
            "PUBLIC_IP": "INTERNAL_NET", "FAKE_PERSON": None}
    out = []
    for k, v in sorted(facts):
        if rng.random() > accuracy:
            if rng.random() < 0.5 and flip[k]:
                out.append(f"{flip[k]}: {v}")
            continue
        out.append(f"{k}: {v}")
    return out


class State:
    def __init__(self, a):
        self.a = a
        self.lock = threading.Lock()
        self.window = deque()  # (time, tokens)
        self.rng = random.Random(a.seed)
        self.secrets, self.decoys, self.by_repo = load_truth(Path(a.labels))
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
        is_ctx = "INTERNAL_ZONE:" in prompt
        items = [] if is_ctx else parse_items(prompt)
        pt = len(prompt) // 3
        ct = 900 if is_ctx else 260 * len(items) + 10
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
            lines = context_answer(st, prompt, st.rng, a.accuracy if a.ctx_accuracy is None else a.ctx_accuracy,
                                   a.ctx_mode) if is_ctx else []
            if is_ctx and not lines:
                lines = ["NONE"]
            for n, v in items:
                if st.rng.random() < a.drop:
                    continue
                truth = st.is_secret(v)
                if a.fp_rate is not None or a.fn_rate is not None:  # one-sided errors, like the real model
                    wrong = st.rng.random() < ((a.fn_rate or 0.0) if truth else (a.fp_rate or 0.0))
                else:
                    wrong = st.rng.random() > a.accuracy
                if wrong and st.rng.random() < a.unsure:
                    lines.append(f"{n}: UNSURE")  # a model that says it does not know instead of guessing
                    continue
                lines.append(f"{n}: {'SECRET' if truth != wrong else 'SAFE'}")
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
    ap.add_argument("--fp-rate", type=float, default=None,
                    help="share of non-secrets answered SECRET (with --fn-rate: replaces --accuracy for items)")
    ap.add_argument("--fn-rate", type=float, default=None, help="share of secrets answered SAFE")
    ap.add_argument("--unsure", type=float, default=0.0, help="share of the wrong answers given as UNSURE instead")
    ap.add_argument("--ctx-accuracy", type=float, default=None, help="accuracy of the docs answer (default --accuracy)")
    ap.add_argument("--ctx-mode", choices=["noisy", "wrong"], default="noisy", help="docs answer: noisy or wrong on purpose")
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
