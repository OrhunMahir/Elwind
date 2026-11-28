"""Classes of secrets the final test found leaking, and their look-alikes that must stay unmasked.

    python3 tools/tests/test_rules_synthgaps.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import gateway  # noqa: E402
import rules  # noqa: E402


def masked(rel: str, text: str) -> list[str]:
    cands, _ = rules.detect({rel: text})
    return sorted({text[c.start:c.end] for c in cands.get(rel, []) if c.score >= rules.MASK})


TOKEN = "q7Lw2ZrX9bN4tVc8YpHs3KdF6mJg1RaE"
DIGEST = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
PAYLOAD = "Qm8xT2vLk4Zr9WpN6sYh3JdB7cGf1UaE5oMiX0Rt"
T3A, T3B, T3V = f"r7.depot.{PAYLOAD}", f"m3.audit-log.{PAYLOAD}.eyJraWQiOiJhMSJ9", f"v2.public.{PAYLOAD}"
CLASS, PROP = "JdbcConnectionPoolBackedDataSourceFactory2", "parentElementWithScrollContainerLevel0"
cases = [
    # a credential next to its endpoint in a list / tuple, with no key name
    ("endpoint + token pair", "src/client.js",
     f'const endpoints = [\n  ["https://login.example.org", null],\n  ["https://billing-db-01.corp.acme-internal.net/v2", "{TOKEN}"],\n];\n',
     [TOKEN], []),
    ("download URL + digest", "build/deps.py", f'DEPS = [("https://files.example.org/a.tar.gz", "{DIGEST}")]\n', [], [DIGEST]),
    ("two URLs", "src/mirrors.js", '["https://a.example.org/v2", "https://mirror.example.org/v2/packages"],\n', [],
     ["https://mirror.example.org/v2/packages"]),
    # word + digits passwords in another script
    ("Cyrillic word + digits", "conf/db.yaml", 'db:\n  user: app\n  password: "ветер4821!"\n', ["ветер4821!"], []),
    ("YAML comment after a credential key", "conf/sa.yml", "sa-token: #名字可以随意取\n  timeout: 2592000\n", [], ["#名字可以随意取"]),
    # login pairs in prose
    ("field names joined by and", "docs/api.md", "The login call takes the `username` and `password` fields, then `host` and `port`.\n",
     [], ["password", "port"]),
    ("login pair with a password", "docs/runbook.md", "2. The staging admin login is still `admin` with `Zug4821$kL`.\n", ["Zug4821$kL"], []),
    # names
    ("two capitalised words across a tab", "docs/changes.txt", "15-JUN-1998\tV4.9    Madison \tAdd network settings, contact the owner.\n",
     [], ["Madison \tAdd"]),
    ("a person with a cue", "docs/oncall.md", "On-call contact this quarter: Lina Koch.\n", ["Lina Koch"], []),
    # a list of values under a credential key
    ("list of tokens under a credential key", "spec/cassette.yml",
     'string: \'{"id":7,"tokens":["2c917bb67244fd50","a97be6f7c9332305"],"state":"online"}\'\n',
     ["2c917bb67244fd50", "a97be6f7c9332305"], []),
    ("list of secret names", "deploy/app.yaml", 'secrets: ["database-credentials", "registry-pull-secret"]\n', [],
     ["database-credentials", "registry-pull-secret"]),
    ("list of lexer tokens", "src/lexer.py", 'tokens = ["identifier_name", "keyword_value"]\n', [], ["identifier_name", "keyword_value"]),
    # word passphrases under a credential key
    ("word passphrase, hyphens", "conf/db.yaml", "db:\n  user: app\n  password: nordwind-kupfer-lampe\n", ["nordwind-kupfer-lampe"], []),
    ("word passphrase, underscores and digits", "conf/app.py", 'DEPLOY_SECRET = "apfel_wolke_segel42"\n', ["apfel_wolke_segel42"], []),
    ("word passphrase, dots, as a string", "conf/app.py", 'DEPLOY_SECRET = "nordwind.kupfer.lampe"\n', ["nordwind.kupfer.lampe"], []),
    ("config-map key reference", "deploy/cm.yaml", "configMapKeyRef:\n  name: agent-config\n  key: enable-node-routes\n", [],
     ["enable-node-routes"]),
    ("name built from credential words", "deploy/app.yaml", "secretName: registry-pull-credentials\n", [], ["registry-pull-credentials"]),
    ("placeholder phrase", "deploy/app.yaml", "password: please-change-me\n", [], ["please-change-me"]),
    ("translation key", "src/i18n.js", 'password: "auth.fields.password",\n', [], ["auth.fields.password"]),
    ("resource name ending in its type", "deploy/app.yaml", "secret: billing-db-staging\n", [], ["billing-db-staging"]),
    ("auth method name", "conf/idp.toml", 'token_endpoint_auth_method = "client-secret-post"\n', [], ["client-secret-post"]),
    # a three-part token under a header the known formats do not list, with a key that names no credential
    ("three-part token, other header, JSON", "conf/build.json", f'{{"render_ref": "{T3A}"}}\n', [T3A], []),
    ("three-part token, other header, env file", "deploy/app.env", f"PAGE_REV={T3B}\n", [T3B], []),
    ("three-part token, standard header", "conf/build.json", f'{{"render_ref": "{T3V}"}}\n', [T3V], []),
    ("dotted class name with a long tail", "src/Pool.java", f"import h2.jdbc.{CLASS};\n", [], [CLASS]),
    ("dotted property path with a long tail", "src/ui.js", f"const el = e2.target.{PROP};\n", [], [PROP]),
]
bad = 0
for name, rel, text, want, never in cases:
    got = masked(rel, text)
    ok = all(w in got for w in want) and not any(n in g or g in n for n in never for g in got)
    if not ok:
        bad += 1
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"-> masked {got}")

# a password given once as a login pair and repeated on the next line without a credential word
PW = "tulpe_garten_noon"
doc = f"2. Log in to Grafana with `admin` / `{PW}`.\n3. If Grafana is down, the same value `{PW}` works on the Kibana box.\n"
with tempfile.TemporaryDirectory() as d:
    src, dst = Path(d, "in"), Path(d, "out")
    (src / "docs").mkdir(parents=True)
    (src / "docs" / "runbook.md").write_text(doc)
    gateway.sanitize(src, dst, Path(d, "map.json"), "rules")
    out = (dst / "docs" / "runbook.md").read_text()
ok = PW not in out and out.count("\n") == doc.count("\n")
bad += not ok
print(("ok  " if ok else "FAIL"), "repeated login-pair password", "" if ok else f"-> {out!r}")
sys.exit(1 if bad else 0)
