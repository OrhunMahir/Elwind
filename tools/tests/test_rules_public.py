"""Doc lines that call hosts public: negation, the clause's subject and code keywords.

    python3 tools/tests/test_rules_public.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402

CODE = 'DB_HOST = "db-prod-3.orbit-harbor.net"\n'
cases = [
    ("negated public zone", "The private DNS zone `orbit-harbor.net` is not public.\n", {"orbit-harbor.net"}, set()),
    ("negated public host", "`db-prod-3.orbit-harbor.net` is internal only and is not public.\n",
     {"db-prod-3.orbit-harbor.net"}, set()),
    ("ours, while public", "`db-prod-3.orbit-harbor.net` is ours, while `status.vendorcloud.io` is public.\n",
     {"db-prod-3.orbit-harbor.net"}, {"status.vendorcloud.io"}),
    ("plain public", "Our status page status.vendorcloud.io is public.\n", set(), {"status.vendorcloud.io"}),
]
bad = 0
for name, doc, zones, public in cases:
    ctx = rules.mine_repo({"app/settings.py": CODE, "docs/infra.md": "# Infra\n\n" + doc})
    ok = ctx.internal_zones == zones and ctx.public_hosts == public
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"zones {ctx.internal_zones} public {ctx.public_hosts}")
java = 'class Db {\n    public static final String HOST = "db-prod-3.orbit-harbor.internal";\n}\n'
ctx = rules.mine_repo({"src/Db.java": java})
ok = not ctx.public_hosts
bad += not ok
print(("ok  " if ok else "FAIL"), "`public static final` marks nothing", "" if ok else ctx.public_hosts)
sys.exit(1 if bad else 0)
