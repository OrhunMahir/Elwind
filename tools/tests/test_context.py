"""gateway/context.py offline: fact parsing and validation, and the no-answer paths (no key, unreachable).

    python3 tools/tests/test_context.py
"""
import ipaddress
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import context  # noqa: E402
import rules  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  ({detail})"))
    if not ok:
        FAILS.append(name)


DOC = """# Ops
Everything below lives on hardware we operate under kelpie.systems and is firewalled:
- pallas.kelpie.systems: database
- mq.kelpie.systems: queue
We own the range 185.150.13.0/24 (tunnel endpoint 185.150.13.16).
Partner endpoints: api.datafjord.com, webhooks from 140.82.113.4.
www.kelpie.systems is the marketing site. Fixtures reference the persona Lina Koch.
"""
files = {"docs/ops.md": DOC, "src/app.py": 'DB = "pallas.kelpie.systems"\nX = "evil.example.org"\n',
         "README.md": "Build with make. Maintained by Sara Vogel.\n"}

lines = context.doc_lines(files, 80)
check("doc_lines: docs and README lines with hosts/IPs/names, no code", any("kelpie.systems" in l for l in lines)
      and any("Sara Vogel" in l for l in lines) and not any("evil.example.org" in l for l in lines), lines)

shown = "\n".join(lines)
answer = """INTERNAL_ZONE: kelpie.systems
INTERNAL_HOST: `pallas.kelpie.systems`
INTERNAL_HOST: mq.kelpie.systems
INTERNAL_NET: 185.150.13.0/24
INTERNAL_NET: 185.150.13.16
PUBLIC_HOST: api.datafjord.com
PUBLIC_HOST: www.kelpie.systems
PUBLIC_IP: 140.82.113.4
FAKE_PERSON: Lina Koch
INTERNAL_HOST: made-up.kelpie.systems
PUBLIC_HOST: pallas.kelpie.systems
INTERNAL_NET: 10.0.0.0/8
FAKE_PERSON: Max Power
INTERNAL_HOST: config.yaml"""
f = context.parse_facts(answer, shown)
check("parse: zone, host, nets, public host, person", f["internal_zones"] == {"kelpie.systems"}
      and f["internal_hosts"] == {"pallas.kelpie.systems", "mq.kelpie.systems"} and f["fake_people"] == {"Lina Koch"}
      and ipaddress.ip_network("185.150.13.0/24") in f["internal_nets"], f)
check("parse: values not in the docs are dropped (no hallucinated facts)",
      "made-up.kelpie.systems" not in f["internal_hosts"] and "Max Power" not in f["fake_people"]
      and ipaddress.ip_network("10.0.0.0/8") not in f["internal_nets"], f)
check("parse: a host called both internal and public stays internal", "pallas.kelpie.systems" not in f["public_hosts"], f)
check("parse: file names are not hosts", "config.yaml" not in f["internal_hosts"], f)
check("parse: NONE / garbage gives no facts", not any(context.parse_facts("NONE\nfoo: bar", shown).values()))

# merged context changes the rule scores: the internal host in code scores high, the public one does not
ctx = rules.mine_repo(files)
context.merge(ctx, f)
check("merge: internal host in code scores as internal", rules.host_score("pallas.kelpie.systems", ctx) >= 0.8,
      rules.host_score("pallas.kelpie.systems", ctx))
check("merge: 'public host' facts are not used (they could unmask a real host)",
      "www.kelpie.systems" not in ctx.public_hosts and "api.datafjord.com" not in ctx.public_hosts)
check("merge: 'invented person' facts are not used", "Lina Koch" not in ctx.fake_people)
N = ipaddress.ip_network
g = context.sane({"internal_hosts": {"api.github.com", "db.kelpie.systems", "mq.kelpie.systems", "api.vendor.io"},
                  "internal_nets": [N("10.0.0.0/8"), N("192.0.2.0/24"), N("185.150.13.0/24"), N("185.150.13.16"),
                                    N("140.82.113.4")]}, rules.RepoCtx())
check("sane: public-domain and lone hosts, nets wider than /16, doc ranges, lone IPs dropped",
      g["internal_hosts"] == {"db.kelpie.systems", "mq.kelpie.systems"}
      and g["internal_nets"] == [N("185.150.13.0/24"), N("185.150.13.16")], g)
# zones: the real model names the zone and rarely the hosts under it, so a zone from the docs answer is used
fresh = rules.RepoCtx()
context.merge(fresh, f)
check("merge: a zone from the docs answer is used", "kelpie.systems" in fresh.internal_zones, fresh.internal_zones)
check("merge: a host under that zone, never named in the docs, scores as internal",
      rules.host_score("db7.kelpie.systems", fresh) >= 0.8, rules.host_score("db7.kelpie.systems", fresh))
z = context.sane({"internal_zones": {"github.com", "kelpie.systems"}, "internal_hosts": {"db.kelpie.systems"},
                  "internal_nets": []}, rules.RepoCtx())
check("sane: a well-known public domain is no internal zone; a lone host under a kept zone stays",
      z["internal_zones"] == {"kelpie.systems"} and z["internal_hosts"] == {"db.kelpie.systems"}, z)
os.environ["CONTEXT_ZONES"] = "0"
z = context.sane({"internal_zones": {"kelpie.systems"}, "internal_hosts": {"db.kelpie.systems"}, "internal_nets": []},
                 rules.RepoCtx())
check("CONTEXT_ZONES=0: zones are ignored, as before", z["internal_zones"] == set() and z["internal_hosts"] == set(), z)
del os.environ["CONTEXT_ZONES"]


def env(**kv):
    for k in [k for k in os.environ if k.startswith(("MELLUM_", "GATEWAY_", "CONTEXT_"))]:
        del os.environ[k]
    os.environ.update({k: str(v) for k, v in kv.items()})


# doc formats and layouts (tools/restyle_docs.py measures the same on whole splits)
for name, text in [("docs/ops.rst", "Ops\n===\n" + DOC.split("\n", 1)[1]),
                   ("docs/ops.asciidoc", DOC.replace("# Ops", "= Ops")),
                   ("handbook/platform.mdx", DOC),
                   ("docs/ops.html", "\n".join(f"<p>{l}</p>" for l in DOC.split("\n")))]:
    got = context.doc_lines({name: text}, 80)
    check(f"doc_lines reads {name}", any("pallas.kelpie.systems" in l for l in got)
          and not any("<p>" in l for l in got), got)
check("html outside a docs folder is an app template, not a doc", not context.is_doc("src/templates/index.html"))
long = "We own the range 185.150.13.0/24 and nothing else " + "and then the text goes on and on " * 30
got = context.doc_lines({"docs/ops.md": long + "\n"}, 80)
check("over-long line: the words around the fact are kept", got and "185.150.13.0/24" in got[0]
      and len(got[0]) <= 2 * context.MAX_LINE, got)
crowd = {"README.md": "\n".join(f"- https://site{i}.example.org/ docs" for i in range(200)), "wiki/infra.md": DOC}
got = context.doc_lines(crowd, 80)
check("a long README cannot crowd out the infra page", len(got) <= 80 and any("pallas" in l for l in got)
      and any("185.150.13.0/24" in l for l in got), len(got))
check("heading kept before the facts that follow it",
      "## Partners" in context.doc_lines({"docs/a.md": "x.corp.io is ours\n**Partners**\napi.b.com\n"}, 80))

env()
a, _ = context.detect(files, time.monotonic())
b, _ = rules.detect(files)
same = lambda x, y: {r: [(c.start, c.end, c.score) for c in cs] for r, cs in x.items()} == \
    {r: [(c.start, c.end, c.score) for c in cs] for r, cs in y.items()}  # noqa: E731
check("no key: exactly rules.detect()", same(a, b))
env(MELLUM_KEY="mock", MELLUM_URL="http://127.0.0.1:9")
t0 = time.monotonic()
a, _ = context.detect(files, t0)
check("unreachable: exactly rules.detect(), fast", same(a, b) and time.monotonic() - t0 < 5)
check("rules.mine_repo is restored", rules.mine_repo.__name__ == "mine_repo")

print(f"{len(FAILS)} failed" if FAILS else "all ok")
sys.exit(1 if FAILS else 0)
