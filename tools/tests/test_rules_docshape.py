"""Doc wording robustness and international PII rows (rules only, no Mellum2).

    python3 tools/tests/test_rules_docshape.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


def masked(files):
    cands, _ = rules.detect(files)
    return {(rel, files[rel][c.start:c.end]) for rel, cs in cands.items() for c in cs if c.score >= rules.MASK}


# infra doc in words no phrase list knows: read by its shape (bullet hosts of one zone + an address block)
doc = ("# Infrastructure\n\nLive traffic is served from racks we rent, all named under kelpie.systems:\n\n"
       "- pallas.kelpie.systems: monitoring and dashboards\n- hermes.kelpie.systems: primary database\n\n"
       "Internal addressing comes out of 185.150.13.0/24.\n\n## Third-party dependencies\n\n"
       "- api.datafjord.com: payments\n- files.datafjord.com: exports\n")
ctx = rules.mine_repo({"docs/infra.md": doc})
check("bullet zone", ctx.internal_zones == {"kelpie.systems"}, ctx.internal_zones)
check("address block", [str(n) for n in ctx.internal_nets] == ["185.150.13.0/24"], ctx.internal_nets)
inline = ("# Network\n\nDNS suffix acme.systems. Machines: hermes.acme.systems (dashboards), vega.acme.systems (queue).\n"
          "We were assigned 91.2.114.0/24.\nSaaS we depend on: api.nord.com (payments), files.nord.com (exports).\n")
ctx = rules.mine_repo({"docs/network.md": inline})
check("inline role list", ctx.internal_zones == {"acme.systems"}, ctx.internal_zones)
ctx = rules.mine_repo({"README.md": "# Links\n\n- docs.foo.org: documentation\n- forum.foo.org: questions\n"})
check("no address block, no zone", not ctx.internal_zones, ctx.internal_zones)

# `public` in a URL path does not make the host public
xml = "<mirrors><mirror><url>https://hr.default.svc.cluster.local/repository/maven-public/</url></mirror></mirrors>\n"
check("maven-public path", ("s.xml", "hr.default.svc.cluster.local") in masked({"s.xml": xml}))

# names in any script inside a person's row; national phone numbers in such rows
row = "1000\tLucía Patel\tlucia.patel95@outlook.com\t(041) 7744 6017\tpro\n"
m = masked({"d.tsv": row})
check("accented name in a row", ("d.tsv", "Lucía Patel") in m, m)
check("national phone in a row", ("d.tsv", "(041) 7744 6017") in m, m)
sql = "  ('Selin Şahin', 'selin.sahin61@mail.com', '+81 90-9910-6322'),\n"
check("folded first name", ("x.sql", "Selin Şahin") in masked({"x.sql": sql}))
crt = "Subject: C=ZA, L=Cape Town, O=Thawte, CN=Premium Server/emailAddress=premium-server@thawte.com\n"
check("certificate subject is no person", not any(k == "name" for k in [c.kind for c in rules.detect({"a.crt": crt})[0].get("a.crt", [])]))
check("prose with a phone-less e-mail", not masked({"a.py": '    "Andrzej Bistram <andrzej.bistram@gmail.com>",\n'}) & {("a.py", "Andrzej Bistram")})
sys.exit(1 if bad else 0)
