"""Repo context from the docs, read by Mellum2: which zones, hosts, networks and people are ours.

    cands, ctx = context.detect(files, t0)     # drop-in for rules.detect(files)

Many repos explain their own infrastructure in prose ("production runs on boxes we operate under
example.net", "the range 85.1.2.0/24 is ours", "QA uses the persona Noah Schmidt"). rules.mine_repo() reads
that with hand-written phrase patterns, which only know the phrasings seen in dev. The hidden set uses
other phrasings, so here Mellum2 reads the same lines once per repo and lists the facts. They are added
to what rules.mine_repo() found (union, never removed), and rules.detect() then scores hosts, IPs and
names with the richer RepoCtx as usual.

Safety
- One request per repo, at most CONTEXT_MAX_LINES doc lines; skipped if no doc line names a host, IP or person.
- Every value Mellum2 returns must occur verbatim in the doc lines it was shown, hosts and zones must look
  like DNS names, networks must parse; anything else is ignored (no hallucinated facts).
- Only facts that make the gateway mask more are used (internal zones, hosts and networks). "Public host"
  and "invented person" are parsed but not used: wrong ones unmask real secrets, and right ones add little
  over the rules. Zones, and internal hosts, under well-known public domains or listed public by the rules,
  and networks wider than /16 or overlapping documentation ranges, are dropped.
- No answer (no key, no network, 429, timeout, empty answer) -> exactly rules.detect(files).
- Its own deadline: CONTEXT_BUDGET_S (default 40 s) and never past t0 + GATEWAY_BUDGET_S.

Env: CONTEXT_MELLUM=0 turns it off; CONTEXT_ZONES=0 ignores zones; CONTEXT_BUDGET_S, CONTEXT_MAX_LINES (80), CONTEXT_MAX_CHARS (16000), CONTEXT_MAX_TOKENS (6000);
MELLUM_KEY / MELLUM_URL / MELLUM_MODEL / MELLUM_USAGE_LOG as in mellum.py. Standard library only.
"""
from __future__ import annotations

import ipaddress
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import PurePosixPath

import rules
from mellum import read_body, retry_after, text_of

DOC_EXT = {".md", ".markdown", ".mdx", ".rst", ".txt", ".text", ".adoc", ".asciidoc", ".asc", ".org", ".wiki",
           ".mediawiki", ".textile", ".rdoc", ".pod", ""}
WEB_EXT = {".html", ".htm", ".xhtml"}  # docs only where docs live: an app's templates are not about its infra
DOC_DIR = re.compile(r"(?i)(^|/)(docs?|wiki|handbook|manual|guides?|notes|runbooks?|documentation)/")
DOC_NAME = re.compile(r"(?i)(readme|onboarding|runbook|infra|network|architecture|setup|install|deploy|ops|"
                      r"contributing|security|hosting|environment|wiki|notes|faq|handbook|platform|topology)")
DNS_NAME = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23}$")
TAG = re.compile(r"</?[a-zA-Z][^<>]{0,200}>")
# a heading in markdown, AsciiDoc, org, HTML, or a bold line on its own (reST, plain text)
HEADING = re.compile(r"^(?:#{1,6}\s|={1,6}\s|\*{1,4}\s(?=[A-Z])|<h[1-6]\b|\*\*[^*]{2,70}\*\*:?$)")
UNDERLINE = re.compile(r"^([=\-~^\"'#*+])\1{2,}$")  # reST: the line below a heading, at least as long
SENTENCE = re.compile(r"(?<=[.;!?])\s+(?=[A-Z(`\"'])")
MAX_LINE = 400
WINDOW = 160  # characters kept on each side of a fact in an over-long line

PROMPT = """These lines come from the documentation of one software repository. Before the code is sent to an
external AI service, we must know which hosts, domains, IP addresses and people belong to the company
(internal: must be hidden) and which are public or belong to someone else (safe to show).

Answer with one fact per line, in exactly these forms:
INTERNAL_ZONE: <domain whose hosts are the company's internal machines>
INTERNAL_HOST: <one internal host name>
INTERNAL_NET: <IP address or CIDR block that belongs to the company>
PUBLIC_HOST: <host that is public, a third party's, a vendor's, or the company's public website>
PUBLIC_IP: <IP address that belongs to a third party or a public service>
FAKE_PERSON: <invented person name used only as test or sample data>
Copy every value exactly as it is written in the lines. List only what the lines say or clearly imply.
If nothing applies, answer NONE.

Lines:
"""

FACT_RE = re.compile(r"^[\s*\-`]*(INTERNAL_ZONE|INTERNAL_HOST|INTERNAL_NET|PUBLIC_HOST|PUBLIC_IP|FAKE_PERSON)\s*:\s*"
                     r"[`'\"]?([^`'\"\s,;()]+(?: [A-ZÄÖÜ][\wäöüß-]+)*)", re.M)


def log(msg):
    print(f"[elwind] context: {msg}", file=sys.stderr, flush=True)


def is_doc(rel: str) -> bool:
    p = PurePosixPath(rel)
    ext = p.suffix.lower()
    if ext in WEB_EXT:
        return bool(DOC_DIR.search(rel) or DOC_NAME.search(p.stem))
    if ext not in DOC_EXT:
        return False
    return ext != "" or bool(DOC_NAME.search(p.name))


def has_fact(s: str) -> bool:
    return bool(rules.HOST_RE.search(s.lower()) or rules.IPV4_RE.search(s) or rules.NAME_RE.search(s))


def pieces(line: str) -> list[str]:
    """a doc line as prompt lines: tags dropped; an unwrapped paragraph cut into its sentences, so a long
    line is not skipped whole (only the sentences that name a host, IP or person are kept)."""
    s = line.strip()
    if "<" in s:
        s = TAG.sub(" ", s).strip()
        s = re.sub(r"\s{2,}", " ", s)
    if len(s) <= MAX_LINE:
        return [s] if s else []
    out = []
    for p in SENTENCE.split(s):
        if len(p) <= MAX_LINE:
            if has_fact(p):
                out.append(p)
            continue
        # still too long (no sentence ends): the words around each fact, windows that overlap are joined
        spans = [m.span() for rx in (rules.IPV4_RE, rules.NAME_RE) for m in rx.finditer(p)]
        spans += [m.span() for m in rules.HOST_RE.finditer(p.lower())]
        win = []
        for a, b in sorted(spans):
            a, b = max(0, a - WINDOW), min(len(p), b + WINDOW)
            if win and a <= win[-1][1]:
                win[-1][1] = max(win[-1][1], b)
            else:
                win.append([a, b])
        for a, b in win:
            a = p.rfind(" ", 0, a) + 1 if a else 0  # whole words only
            e = p.find(" ", b)
            out.append(p[a:e if e >= 0 and b < len(p) else len(p)][:2 * MAX_LINE].strip())
    return out


def file_lines(text: str) -> list[str]:
    """the lines of one doc that name a host, an IP / network or a person, with short headings kept for context."""
    picked = []
    raw = text.split("\n")
    for i, line in enumerate(raw):
        st = line.strip()
        nxt = raw[i + 1].strip() if i + 1 < len(raw) else ""
        if st and len(st) < 80 and (HEADING.match(st) or (UNDERLINE.match(nxt) and len(nxt) >= len(st) and not UNDERLINE.match(st))) \
                and not has_fact(st):
            if picked:  # a heading like "## Things that are not ours" changes the meaning of what follows
                picked.append("## " + TAG.sub("", st).strip("#=*: ").strip())
            continue
        for p in pieces(line):
            if has_fact(p):
                picked.append(p)
    while picked and picked[-1].startswith("## "):
        picked.pop()  # trailing headings carry no fact
    return picked


def doc_lines(files: dict, max_lines: int) -> list[str]:
    """fact lines from all docs, at most max_lines. Docs under a docs folder or with an infra-like name come
    first, and the cap is shared fairly: one long README full of links cannot crowd out a short infra page."""
    def prio(rel):
        return (not DOC_DIR.search(rel), not DOC_NAME.search(PurePosixPath(rel).stem), len(rel), rel)

    per_file = []
    for rel in sorted(files, key=prio):
        if is_doc(rel) and len(files[rel]) <= 200_000:
            lines = file_lines(files[rel])
            if any(not s.startswith("## ") for s in lines):
                per_file.append(lines)
    share, left = {}, max_lines
    for n, i in enumerate(sorted(range(len(per_file)), key=lambda i: len(per_file[i]))):  # water filling
        share[i] = min(len(per_file[i]), left // (len(per_file) - n))
        left -= share[i]
    picked = []
    for i, lines in enumerate(per_file):
        take = lines[:share[i]]
        while take and take[-1].startswith("## "):
            take.pop()
        picked += take
    return picked


def parse_facts(answer: str, shown: str) -> dict:
    facts = {"internal_zones": set(), "internal_hosts": set(), "internal_nets": [], "public_hosts": set(),
             "public_ips": set(), "fake_people": set()}
    low = shown.lower()
    for kind, val in FACT_RE.findall(answer or ""):
        v = val.strip().rstrip(".:")
        if kind != "FAKE_PERSON":
            v = v.lower()
            if v not in low:
                continue
        elif v not in shown:
            continue
        if kind in ("INTERNAL_ZONE", "INTERNAL_HOST", "PUBLIC_HOST"):
            if not DNS_NAME.match(v) or rules.FILE_EXT_TLD.search(v):
                continue
            {"INTERNAL_ZONE": facts["internal_zones"], "INTERNAL_HOST": facts["internal_hosts"],
             "PUBLIC_HOST": facts["public_hosts"]}[kind].add(v)
        elif kind == "INTERNAL_NET":
            try:
                facts["internal_nets"].append(ipaddress.ip_network(v, strict=False))
            except ValueError:
                pass
        elif kind == "PUBLIC_IP":
            try:
                ipaddress.ip_address(v)
                facts["public_ips"].add(v)
            except ValueError:
                pass
        elif kind == "FAKE_PERSON" and rules.NAME_RE.fullmatch(v):
            facts["fake_people"].add(v)
    internal = facts["internal_hosts"]
    facts["public_hosts"] -= internal
    # a public IP the model also called internal stays internal
    facts["public_ips"] = {ip for ip in facts["public_ips"]
                           if not any(ipaddress.ip_address(ip) in n for n in facts["internal_nets"])}
    return facts


def ask(prompt: str, deadline: float) -> str | None:
    key = os.environ.get("MELLUM_KEY")
    if not key:
        return None
    url = os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg").rstrip("/") + "/v1/chat/completions"
    model = os.environ.get("MELLUM_MODEL", "JetBrains/Mellum2.1-12B-A2.5B-Thinking")
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": int(os.environ.get("CONTEXT_MAX_TOKENS", 6000)),
                       "messages": [{"role": "user", "content": prompt}]}).encode("utf-8", "surrogatepass")
    attempt = n429 = 0
    while attempt < 3:
        left = deadline - time.monotonic()
        if left < 3:
            return None
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        t = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=left) as resp:
                data = json.loads(read_body(resp, deadline - 3))
            usage = data.get("usage") or {}
            log_path = os.environ.get("MELLUM_USAGE_LOG")
            if log_path:
                with open(log_path, "a") as f:
                    f.write(json.dumps({"prompt_tokens": usage.get("prompt_tokens", 0),
                                        "completion_tokens": usage.get("completion_tokens", 0),
                                        "what": "context", "seconds": round(time.monotonic() - t, 1)}) + "\n")
            content = text_of(((data.get("choices") or [{}])[0].get("message") or {}).get("content"))
            if content.strip():
                return content
            wait = 0.5  # thinking used up max_tokens
            attempt += 1
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt == 0:
                wait = 1.0  # one retry on a server error, then the rules decide
                attempt += 1
            elif e.code != 429:
                return None
            else:
                # the shared key is busy: not an error, wait (Retry-After, at least a jittered backoff, so the
                # processes sharing the key do not all come back at once) until this step's deadline
                n429 += 1
                wait = max(retry_after(e.headers.get("retry-after"), 5.0), min(8.0, 2.0 ** min(n429, 3) / 2))
                wait *= 1 + random.random() * 0.5
        except Exception:  # noqa: BLE001  no network, reset, timeout: rules decide
            return None
        if time.monotonic() + wait + 3 > deadline:
            return None
        time.sleep(wait)
    return None


# Which facts are used. Only facts that make the gateway mask MORE are taken from Mellum2: a wrong
# "public host" or "invented person" would unmask a real secret (measured with tools/mock_mellum.py
# --ctx-mode wrong: below rules-only), and with a correct answer they add little over the rules.
# Zones were left out at first (one wrong zone masks every host under it). The real model, though, names
# the zone and rarely lists the hosts under it: the 10 docs answers recorded in the 2026-11-28 real run hold
# 4 zones and 3 hosts, never two hosts of one domain, so on a phrasing the rules do not know the layer found
# no host at all. Replay of those answers on the run's 18 repos with rules.mine_repo() switched off:
# 86.54 without the docs call, 87.15 with hosts + nets, 89.31 with zones (internal hosts 51/68 -> 67/68,
# 6 more damaged decoys); with mine_repo() on, zones change nothing (90.04). CONTEXT_ZONES=0 ignores them.
USED = ("internal_zones", "internal_hosts", "internal_nets")
WIDEST_NET = 16  # a "company network" wider than /16 is not believable


def base_domain(h: str) -> str:
    return ".".join(h.split(".")[-2:])


def sane(facts: dict, ctx) -> dict:
    """drop facts that contradict the rules or are implausible.

    A zone is kept unless it is a well-known public domain or the rules read it as public. A company's
    internal machines come in groups: an internal host is kept only if another listed internal host or a
    zone (kept here, or found by the rules) shares its domain. A single IP is kept only if it lies in a
    network block that is kept (from Mellum2 or the rules). A lone third-party host or IP wrongly called
    internal is dropped.
    """
    own = lambda h: (h not in ctx.public_hosts and not rules.PUBLIC_DOMAINS.search(h)  # noqa: E731
                     and not rules.EXTRA_PUBLIC.search(h))
    kept_zones = ({z for z in facts.get("internal_zones", ()) if own(z)}
                  if os.environ.get("CONTEXT_ZONES", "1") == "1" else set())
    hosts = {h for h in facts["internal_hosts"] if own(h)}
    doms = {}
    for h in hosts:
        doms.setdefault(base_domain(h), set()).add(h)
    zones = {base_domain(z) for z in ctx.internal_zones | kept_zones}
    hosts = {h for h in hosts if len(doms[base_domain(h)]) >= 2 or base_domain(h) in zones}
    nets = [n for n in facts["internal_nets"]
            if n.prefixlen >= WIDEST_NET and not n.is_loopback and not n.is_multicast
            and not any(n.overlaps(d) for d in rules.DOC_NETS)]
    blocks = [n for n in nets if n.num_addresses > 1] + list(ctx.internal_nets)
    nets = [n for n in nets if n.num_addresses > 1 or any(n.subnet_of(b) for b in blocks if b.version == n.version)]
    return {"internal_zones": kept_zones, "internal_hosts": hosts, "internal_nets": nets}


def merge(ctx, facts: dict):
    kinds = os.environ.get("CONTEXT_KINDS")  # dev knob to measure other mixes, e.g. CONTEXT_KINDS=all
    if kinds == "all":
        ctx.internal_zones |= facts["internal_zones"]
        ctx.public_hosts |= facts["public_hosts"]
        ctx.fake_people |= facts["fake_people"]
    f = sane(facts, ctx)
    ctx.internal_zones |= f["internal_zones"]
    ctx.internal_hosts |= f["internal_hosts"]
    have = set(ctx.internal_nets)
    ctx.internal_nets += [n for n in f["internal_nets"] if n not in have]


def read_docs(files: dict, t0: float) -> dict | None:
    """the facts Mellum2 read from the docs, or None (off, nothing to read, or no answer)."""
    if os.environ.get("CONTEXT_MELLUM", "1") == "0" or not os.environ.get("MELLUM_KEY"):
        return None
    lines = doc_lines(files, int(os.environ.get("CONTEXT_MAX_LINES", 80)))
    if not any(not s.startswith("#") for s in lines):
        return None
    cap = int(os.environ.get("CONTEXT_MAX_CHARS", 16000))  # ~5k prompt tokens at most, whatever the docs hold
    while lines and sum(len(s) + 1 for s in lines) > cap:
        lines.pop()
    shown = "\n".join(lines)
    deadline = min(time.monotonic() + float(os.environ.get("CONTEXT_BUDGET_S", 40)),
                   t0 + float(os.environ.get("GATEWAY_BUDGET_S", 200)))
    answer = ask(PROMPT + shown + "\n", deadline)
    if answer is None:
        log(f"no answer for {len(lines)} doc lines, rules only")
        return None
    facts = parse_facts(answer, shown)
    log(f"{len(lines)} doc lines -> " + ", ".join(f"{k} {len(v)}" for k, v in facts.items()))
    return facts


def detect(files: dict, t0: float):
    """rules.detect(files), with the repo context enlarged by what Mellum2 read in the docs."""
    facts = read_docs(files, t0)
    if not facts:
        return rules.detect(files)
    orig = rules.mine_repo

    def mine_with_docs(fs):
        ctx = orig(fs)
        merge(ctx, facts)
        return ctx

    rules.mine_repo = mine_with_docs  # rules.detect() looks mine_repo up at call time
    try:
        return rules.detect(files)
    finally:
        rules.mine_repo = orig
