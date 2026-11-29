"""Mellum2 judge for the uncertain middle band of candidates.

- Only candidates with LO <= score < HI are sent; identical values are asked once.
- Most uncertain first (score closest to 0.5), batched per file so the model sees related lines together.
- Fails closed: a batch without a clear verdict (error, 429 until the deadline, cut-off answer) is masked.
  The exception is a candidate the rules drop (router.ASK_DROP): it is an extra question, so without an answer
  it stays dropped. Masking it would turn every rate-limited batch into false alarms.
- An explicit `N: UNSURE` is not a missing verdict: that candidate keeps the rules' decision (MELLUM_UNSURE=0: masked).
- Candidates never asked because the time budget ran out fall back to the rule score (score >= MID).
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROMPT = """You are a security reviewer inside a privacy gateway. Code is about to be sent to an external LLM.
For each numbered candidate decide if the VALUE must be hidden.

SECRET = a real hardcoded credential (password, API key, token, private key material, signing/encryption key,
  credentials in a URL or an Authorization header, also when obfuscated, base64/hex encoded, split or mentioned
  in a comment), internal infrastructure (internal/private hostnames, the company's own server IPs, private
  database endpoints), or personal data of a real person (name, personal email, phone, home address, IBAN).
SAFE = anything else: placeholders, example/documentation values, test fixtures named as such, hashes,
  checksums, commit ids, UUIDs, versions, identifiers, variable or env-var names, public well-known hosts and
  IPs (github, npm, DNS resolvers, docker defaults), role mailboxes (security@, press@, noreply@), public
  publishable keys, sample tokens from documentation, plain words.
Decoys that look random but are SAFE: sha1/sha256/md5 digests and integrity hashes, UUIDs/GUIDs, build or
  version ids, obvious placeholders (containing EXAMPLE, xxx, changeme, dummy or your_..._here, or one
  character repeated), template or env references (${VAR}, {{ var }}, os.environ[...]).
Where a value sits (README, docs, tests) does not make it SAFE on its own: judge the value itself.
Random-looking alone is not enough for SECRET either: decide from the value, the key name and the line.
If you cannot tell, answer `N: UNSURE`; the gateway then keeps its own rule-based decision.

Answer with exactly one line per candidate, `N: SECRET`, `N: SAFE` or `N: UNSURE`, nothing else.

"""


UNSURE = object()  # the model's explicit "cannot tell"; distinct from a missing line, which fails closed
MASK = 0.5  # rules.MASK: at or above it the rules mask a candidate
# What an UNSURE means for a value the rules drop (an extra question, router.ASK_DROP): "rules" keeps it
# dropped, "mask" hides it. In the dropped-bucket run of 2026-11-29, 13 of the 17 such UNSURE answers were
# real secrets (all 13 on the re-keyed CredData set; on val both were harmless).
DROP_UNSURE = os.environ.get("MELLUM_DROP_UNSURE", "rules")


def note(msg: str):
    """stderr, plus MELLUM_LOG file if set (the scorer swallows the gateway's stderr)"""
    print(msg, file=sys.stderr)
    path = os.environ.get("MELLUM_LOG")
    if path:
        with open(path, "a") as f:
            f.write(msg + "\n")


class Budget:
    def __init__(self, t0: float):
        self.deadline = t0 + float(os.environ.get("GATEWAY_BUDGET_S", 200))
        self.lock = threading.Lock()
        self.tokens = 0
        self.requests = 0
        self.net_fail = 0      # consecutive connection-level failures (no HTTP answer at all)
        self.down = False      # circuit open: Mellum2 unreachable, stop asking, rules decide the rest
        self.pause_until = 0.0  # monotonic time before which no thread of this process sends (after a 429)
        self.n429 = 0

    def left(self):
        return self.deadline - time.monotonic()


def ask(content: str, budget: Budget) -> str | None:
    url = os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg").rstrip("/") + "/v1/chat/completions"
    key = os.environ["MELLUM_KEY"]
    model = os.environ.get("MELLUM_MODEL", "JetBrains/Mellum2.1-12B-A2.5B-Thinking")
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": int(os.environ.get("MELLUM_MAX_TOKENS", 8000)),
                       "messages": [{"role": "user", "content": content}]}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    attempt = 0   # failures other than 429 (5xx, network): at most MELLUM_RETRIES
    n429 = 0      # 429 is the shared key being busy, not an error: wait and retry until the time budget ends
    while attempt < int(os.environ.get("MELLUM_RETRIES", 6)):
        err = None
        left = budget.left()
        if left < 8 or budget.down:
            return None
        with budget.lock:
            hold = budget.pause_until - time.monotonic()
        if hold > 0:  # a thread got a 429: all threads wait it out instead of sending into it
            time.sleep(min(hold, max(0.0, left - 8)) + random.random() * 0.5)
            continue
        try:
            with urllib.request.urlopen(req, timeout=min(180, left)) as resp:
                data = json.loads(read_body(resp, budget.deadline - 4))
            usage = data.get("usage", {}) or {}
            with budget.lock:
                budget.requests += 1
                budget.tokens += int(usage.get("total_tokens", 0) or 0)
                log = os.environ.get("MELLUM_USAGE_LOG")
                if log:  # tools/mellum_score.sh sums these into mellum_usage.tsv
                    with open(log, "a") as f:
                        f.write(json.dumps({"prompt_tokens": usage.get("prompt_tokens", 0),
                                            "completion_tokens": usage.get("completion_tokens", 0)}) + "\n")
            budget.net_fail = 0
            msg = data["choices"][0]["message"]
            content = text_of(msg.get("content"))
            if content:
                return content
            # empty: thinking used up max_tokens. The same prompt at temperature 0 runs out again, so do not
            # resend it; the caller splits the batch instead (smaller batch = shorter thinking)
            note("[elwind] mellum empty answer (thinking hit max_tokens)")
            return ""
        except urllib.error.HTTPError as e:
            err = e
            if e.code == 429:
                n429 += 1
                with budget.lock:
                    budget.n429 += 1
                # Retry-After if given, at least an exponential backoff (a "too many parallel requests" 429
                # says 1 s, and every process sharing the key would come back at the same moment), jittered
                floor = min(float(os.environ.get("MELLUM_BACKOFF_MAX", 16)), 2.0 ** min(n429, 4) / 2)
                wait = max(retry_after(e.headers.get("retry-after"), 2.0), floor)
                wait *= 1 + random.random() * 0.5
                with budget.lock:
                    budget.pause_until = max(budget.pause_until, time.monotonic() + min(wait, 60))
                note(f"[elwind] mellum 429 #{n429}, wait {wait:.0f}s")
                continue
            wait = 2 + 3 * attempt
            attempt += 1
        except Exception as e:  # noqa: BLE001  no HTTP answer: DNS, refused, proxy, TLS, timeout
            err = e
            wait = 2 + 3 * attempt
            attempt += 1
            with budget.lock:
                budget.net_fail += 1
                if budget.net_fail >= int(os.environ.get("MELLUM_TRIP", 4)):
                    budget.down = True
                    note("[elwind] mellum unreachable, circuit open: remaining candidates keep the rules decision")
                    return None
        note(f"[elwind] mellum retry {attempt}, wait {wait:.0f}s ({type(err).__name__ if err else 'empty'})")
        time.sleep(max(0.0, min(wait, 30, budget.left() - 8)))
    return None


def read_body(resp, deadline: float) -> bytes:
    """a body that trickles in is cut at the deadline: each blocking read may wait only for the time left, not
    for the whole socket timeout of the request (up to 180 s), so a stalled body cannot push past the budget"""
    sock = getattr(getattr(getattr(resp, "fp", None), "raw", None), "_sock", None)
    buf = bytearray()
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("answer still arriving at the time budget")
        if sock is not None:
            try:
                sock.settimeout(max(0.05, left))
            except OSError:
                pass
        chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
        if not chunk:
            return bytes(buf)
        buf += chunk


def text_of(content) -> str:
    """message content is a string, or a list of OpenAI content parts; anything else counts as no answer"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict) and isinstance(p.get("text"), str))
    return ""


VERDICT = re.compile(r"(?m)^\W*(\d+)\W*[:\-.)]\s*\**\s*(SECRET|SAFE|UNSURE)(?![\w-])(.*)$", re.I)
WORD = re.compile(r"\b(SECRET|SAFE|UNSURE)\b", re.I)


# "N: SECRET": the real model often copies the placeholder letter of the answer format instead of the number
UNNUMBERED = re.compile(r"^\W*(?:[A-Za-z]\W*[:\-.)])?\s*\**\s*(SECRET|SAFE|UNSURE)(?![\w-])(.*)$", re.I)


def parse_verdicts(ans: str, expect: int = 0) -> dict:
    """number -> True (SECRET) / False (SAFE) / UNSURE. The verdict must be a whole word ("1: SAFELY ..." and
    "1: Safe-looking ..." give nothing, so fail closed); a short reason after it is fine, but a second verdict
    word on the line ("1: SAFE? no. SECRET") makes it SECRET. Reasoning inside <think>
    is not an answer; an unclosed <think> means it was cut off, so there is no answer. Two different
    answers for one number: SECRET.
    Lines without a number ("N: SECRET", the answer format copied literally) count by position, but only if no
    line has a number, every line is a verdict and there are exactly `expect` of them: one line too few or
    too many and nothing is read (fail closed)."""
    if "</think>" in ans:
        ans = ans.rsplit("</think>", 1)[-1]
    elif "<think>" in ans.lower():
        return {}
    got = {}
    for m in VERDICT.finditer(ans):
        n, val = int(m.group(1)), {"SECRET": True, "SAFE": False}.get(m.group(2).upper(), UNSURE)
        if any(w.upper() != m.group(2).upper() for w in WORD.findall(m.group(3))):
            val = True
        if n in got and got[n] is not val:
            val = True
        got[n] = val
    if not got and expect and os.environ.get("MELLUM_UNNUMBERED", "1") == "1":
        lines = [ln for ln in ans.splitlines() if ln.strip()]
        ms = [UNNUMBERED.match(ln) for ln in lines]
        if len(lines) == expect and all(ms):
            for n, m in enumerate(ms, 1):
                val = {"SECRET": True, "SAFE": False}.get(m.group(1).upper(), UNSURE)
                if any(w.upper() != m.group(1).upper() for w in WORD.findall(m.group(2))):
                    val = True
                got[n] = val
    return got


def retry_after(v, default=6.0) -> float:
    """Retry-After is seconds or an HTTP date (RFC 9110); anything unreadable waits the default"""
    if not v:
        return default
    try:
        f = float(v)
        return max(0.0, f) if f == f else default  # NaN waits the default
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        from datetime import datetime, timezone
        d = parsedate_to_datetime(v)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return max(0.0, (d - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, IndexError, OverflowError):
        return default


def prev_line(text: str, ls: int) -> str:
    """nearest non-blank line above (section header, key of a multi-line value, comment), or ''"""
    end = ls - 1
    for _ in range(3):
        if end <= 0:
            return ""
        s = text.rfind("\n", 0, end) + 1
        ln = text[s:end].strip()
        if ln:
            return ln[:100]
        end = s - 1
    return ""


def render(rel, c, files) -> str:
    text = files[rel]
    v = text[c.start:c.end]
    ls = text.rfind("\n", 0, c.start) + 1
    le = text.find("\n", c.end)
    full = text[ls:le if le >= 0 else len(text)]
    a = max(0, c.start - ls - 110)
    line = full[a:a + 240].strip()
    kind = c.kind.split(":")[0]
    out = f"value {v[:120]!r} ({kind}) in line: {line}"
    if os.environ.get("MELLUM_PREV", "1") == "1":
        p = prev_line(text, ls)
        if p:
            out += f"  | line above: {p}"
    return out


PUBLIC_TLD = re.compile(r"\.(com|net|org|de|io|dev|eu|co|uk|app|cloud|systems|tech|ai|at|ch|fr|nl)$")


def repo_context(ctx) -> str:
    """facts the rules mined from the repo's own docs, so Mellum2 judges hosts/IPs/names against them"""
    if ctx is None or os.environ.get("MELLUM_REPO_CTX", "1") != "1":
        return ""

    def few(xs, n=8):
        xs = sorted(str(x) for x in xs)
        return ", ".join(xs[:n]) + (" ..." if len(xs) > n else "")

    parts = []
    if getattr(ctx, "internal_zones", None):
        parts.append(f"internal DNS zones of this company (hosts in them are SECRET): {few(ctx.internal_zones)}")
    if getattr(ctx, "internal_nets", None):
        parts.append(f"this company's own networks (IPs in them are SECRET): {few(ctx.internal_nets)}")
    pub = [h for h in getattr(ctx, "public_hosts", ()) or () if PUBLIC_TLD.search(h)]  # skip code like fmt.sprintf
    if pub:
        parts.append(f"public or third-party hosts named in the docs (SAFE): {few(pub)}")
    if getattr(ctx, "fake_people", None):
        parts.append(f"invented example people named in the docs (SAFE): {few(ctx.fake_people)}")
    if not parts:
        return ""
    return "Repository context, from this repo's own documentation:\n- " + "\n- ".join(parts) + "\n\n"


def decide(cands, files, t0, priority=lambda c: 0.0, ctx=None):
    """cands: [(rel, Cand)] to ask about: the gray zone and, after it, the rule-dropped candidates the router
    sends (router.ASK_DROP). Sets verdicts[(rel, start, end)] = True/False."""
    budget = Budget(t0)
    head = PROMPT + repo_context(ctx)
    batch = int(os.environ.get("MELLUM_BATCH", 12))
    threads = int(os.environ.get("MELLUM_THREADS", 2))
    max_q = int(os.environ.get("MELLUM_MAX_QUESTIONS", 400))
    max_drop = int(os.environ.get("MELLUM_MAX_DROP", 12))
    drop_batch = max(1, min(batch, int(os.environ.get("MELLUM_DROP_BATCH", 6))))
    # one question per distinct value
    verdicts = {}
    by_val = defaultdict(list)
    for rel, c in cands:
        by_val[files[rel][c.start:c.end]].append((rel, c))
    reps = sorted(by_val.items(), key=lambda kv: min(priority(c) for _, c in kv[1]))[:max_q]
    # a value the rules drop at every place it stands is an extra question: a few per repo, asked last, in
    # batches of their own (the size they were measured with), so the gray zone loses neither time nor context
    extra = [kv for kv in reps if all(c.score < MASK for _, c in kv[1])]
    reps = [kv for kv in reps if not all(c.score < MASK for _, c in kv[1])]

    def batches(vals, size):
        # group by file for context, keep priority order of the file groups
        groups = defaultdict(list)
        order = []
        for v, cs in vals:
            rel = cs[0][0]
            if rel not in groups:
                order.append(rel)
            groups[rel].append((v, cs))
        # fill batches across files (file order kept, so related lines stay together): fewer requests per minute
        flat = [(rel, it) for rel in order for it in groups[rel]]
        return [flat[i:i + size] for i in range(0, len(flat), size)]

    jobs = batches(reps, batch) + batches(extra[:max_drop], drop_batch)
    reps = reps + extra[:max_drop]

    answers = {}  # (rel, start, end) -> what Mellum2 said; positions only, for MELLUM_VERDICTS_OUT
    tally = defaultdict(int)  # (kind, rules decision, answer) -> values; counts only, for the run report

    def count(items, answer):
        with budget.lock:
            for v, cs in items:
                c = cs[0][1]
                tally[f"{c.kind.split(':')[0]}|{'mask' if c.score >= MASK else 'drop'}|{answer}"] += 1

    def run(job):
        items = [it for _, it in job]
        if budget.left() < 15 or budget.down:
            count(items, "not_asked")
            return  # not asked: the rules decision stands
        lines = [f"{n}: [{rel}] {render(cs[0][0], cs[0][1], files)}" for n, (rel, (v, cs)) in enumerate(job, 1)]
        ans = ask(head + "\n".join(lines), budget)
        if ans is None and budget.down:
            count(items, "not_asked")
            return  # Mellum2 unreachable: same as never asked, the rules decide (no timing-dependent batches)
        if ans == "" and len(job) > 1 and os.environ.get("MELLUM_SPLIT", "1") == "1":
            half = len(job) // 2  # empty answer: ask the two halves instead of masking the whole batch
            run(job[:half])
            run(job[half:])
            return
        if ans == "":
            ans = ask(head + "\n".join(lines), budget)  # single value: one more try, then fail closed
        got = parse_verdicts(ans, len(items)) if ans else {}
        for n, (v, cs) in enumerate(items, 1):
            g = got.get(n)
            count([(v, cs)], "none" if g is None else "UNSURE" if g is UNSURE else "SECRET" if g else "SAFE")
            for r, c in cs:
                answers[(r, c.start, c.end)] = "none" if g is None else "UNSURE" if g is UNSURE else "SECRET" if g else "SAFE"
            vd = got.get(n)
            if vd is UNSURE:
                if os.environ.get("MELLUM_UNSURE", "1") != "1":
                    vd = None  # UNSURE switched off: treat like no answer
                elif DROP_UNSURE == "mask" and all(c.score < MASK for _, c in cs):
                    vd = True  # an extra question the model would not call SAFE (see DROP_UNSURE)
                else:
                    continue  # explicit "don't know": no verdict, the rules' decision stands (router.fallback)
            for r, c in cs:
                if vd is not None:
                    verdicts[(r, c.start, c.end)] = vd
                elif c.score >= MASK:
                    verdicts[(r, c.start, c.end)] = True  # no line for it: fail closed
                # else: the rules drop it and Mellum2 gave no answer: it stays dropped

    with ThreadPoolExecutor(threads) as pool:
        list(pool.map(run, jobs))
    note(f"[elwind] mellum: {len(reps)} values asked in {len(jobs)} batches, {budget.requests} requests, "
         f"{budget.tokens} tokens, {budget.n429} x 429, {sum(verdicts.values())} judged secret, {time.monotonic() - t0:.0f}s")
    # one machine-readable line per repo; tools/mellum_score.sh sums them into mellum_verdicts.tsv
    note("[elwind] mellum verdicts " + json.dumps(dict(sorted(tally.items()))))
    out = os.environ.get("MELLUM_VERDICTS_OUT")
    if out:  # demo only (the presenter page shows who decided each value); offsets and answers, never a value
        rows = [{"file": r, "start": c.start, "end": c.end,
                 "answer": answers.get((r, c.start, c.end), "not_asked"),
                 "masked": verdicts.get((r, c.start, c.end))} for r, c in cands]
        try:
            Path(out).write_text(json.dumps({"tokens": budget.tokens, "requests": budget.requests, "rows": rows}))
        except OSError as e:
            note(f"[elwind] could not write MELLUM_VERDICTS_OUT: {e}")
    return verdicts
