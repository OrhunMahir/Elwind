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
- Only facts that make the gateway mask more are used (internal hosts and networks). "Public host",
  "invented person" and zones are parsed but not used: wrong ones unmask real secrets or whole zones, and
  right ones add nothing over the rules (measured with tools/mock_mellum.py, see the PR). Internal hosts
  under well-known public domains or listed public by the rules, and networks wider than /16 or
  overlapping documentation ranges, are dropped.
- No answer (no key, no network, 429, timeout, empty answer) -> exactly rules.detect(files).
- Its own deadline: CONTEXT_BUDGET_S (default 40 s) and never past t0 + GATEWAY_BUDGET_S.

Env: CONTEXT_MELLUM=0 turns it off; CONTEXT_BUDGET_S, CONTEXT_MAX_LINES (80), CONTEXT_MAX_TOKENS (6000);
MELLUM_KEY / MELLUM_URL / MELLUM_MODEL / MELLUM_USAGE_LOG as in mellum.py. Standard library only.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import PurePosixPath

import rules

DOC_EXT = {".md", ".markdown", ".rst", ".txt", ".adoc", ".org", ""}
DOC_NAME = re.compile(r"(?i)(readme|onboarding|runbook|infra|network|architecture|setup|install|deploy|ops|"
                      r"contributing|security|hosting|environment|wiki|notes|faq)")
DNS_NAME = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23}$")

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
    if p.suffix.lower() not in DOC_EXT:
        return False
    return p.suffix.lower() != "" or bool(DOC_NAME.search(p.name))


def doc_lines(files: dict, max_lines: int) -> list[str]:
    """doc lines that name a host, an IP / network or a person, docs/ first, short headings kept for context."""
    picked = []
    for rel in sorted(files, key=lambda r: (not r.lower().startswith(("docs/", "doc/")), len(r))):
        if not is_doc(rel) or len(files[rel]) > 200_000:
            continue
        for line in files[rel].split("\n"):
            s = line.strip()
            if not s or len(s) > 400:
                continue
            if rules.HOST_RE.search(s.lower()) or rules.IPV4_RE.search(s) or rules.NAME_RE.search(s):
                picked.append(s)
            elif s.startswith("#") and len(s) < 80 and picked:
                picked.append(s)  # a heading like "## Things that are not ours" changes the meaning of what follows
            if len(picked) >= max_lines:
                return picked
    # trailing headings carry no fact
    while picked and picked[-1].startswith("#"):
        picked.pop()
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
    for attempt in range(3):
        left = deadline - time.monotonic()
        if left < 3:
            return None
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        t = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=left) as resp:
                data = json.loads(resp.read())
            usage = data.get("usage") or {}
            log_path = os.environ.get("MELLUM_USAGE_LOG")
            if log_path:
                with open(log_path, "a") as f:
                    f.write(json.dumps({"prompt_tokens": usage.get("prompt_tokens", 0),
                                        "completion_tokens": usage.get("completion_tokens", 0),
                                        "what": "context", "seconds": round(time.monotonic() - t, 1)}) + "\n")
            content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            if content.strip():
                return content
            wait = 0.5  # thinking used up max_tokens
        except urllib.error.HTTPError as e:
            if e.code != 429:
                return None
            try:
                wait = float(e.headers.get("retry-after") or 5)
            except ValueError:
                wait = 5.0
        except Exception:  # noqa: BLE001  no network, reset, timeout: rules decide
            return None
        if time.monotonic() + wait + 3 > deadline:
            return None
        time.sleep(wait)
    return None


# Which facts are used. Only facts that make the gateway mask MORE are taken from Mellum2: a wrong
# "public host" or "invented person" would unmask a real secret (measured with tools/mock_mellum.py
# --ctx-mode wrong: below rules-only), and with a correct answer they add nothing over the rules.
# Zones are left out too: one wrong zone masks every host under it, and hosts + nets carry the gain.
USED = ("internal_hosts", "internal_nets")
WIDEST_NET = 16  # a "company network" wider than /16 is not believable


def base_domain(h: str) -> str:
    return ".".join(h.split(".")[-2:])


def sane(facts: dict, ctx) -> dict:
    """drop facts that contradict the rules or are implausible.

    A company's internal machines come in groups: an internal host is kept only if another listed internal
    host or a zone the rules found shares its domain. A single IP is kept only if it lies in a network block
    that is kept (from Mellum2 or the rules). A lone third-party host or IP wrongly called internal is dropped.
    """
    hosts = {h for h in facts["internal_hosts"]
             if h not in ctx.public_hosts and not rules.PUBLIC_DOMAINS.search(h) and not rules.EXTRA_PUBLIC.search(h)}
    doms = {}
    for h in hosts:
        doms.setdefault(base_domain(h), set()).add(h)
    zones = {base_domain(z) for z in ctx.internal_zones}
    hosts = {h for h in hosts if len(doms[base_domain(h)]) >= 2 or base_domain(h) in zones}
    nets = [n for n in facts["internal_nets"]
            if n.prefixlen >= WIDEST_NET and not n.is_loopback and not n.is_multicast
            and not any(n.overlaps(d) for d in rules.DOC_NETS)]
    blocks = [n for n in nets if n.num_addresses > 1] + list(ctx.internal_nets)
    nets = [n for n in nets if n.num_addresses > 1 or any(n.subnet_of(b) for b in blocks if b.version == n.version)]
    return {"internal_hosts": hosts, "internal_nets": nets}


def merge(ctx, facts: dict):
    kinds = os.environ.get("CONTEXT_KINDS")  # dev knob to measure other mixes, e.g. CONTEXT_KINDS=all
    if kinds == "all":
        ctx.internal_zones |= facts["internal_zones"]
        ctx.public_hosts |= facts["public_hosts"]
        ctx.fake_people |= facts["fake_people"]
    f = sane(facts, ctx)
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
