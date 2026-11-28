"""URL passwords with %-escapes: judged decoded, masked raw; format templates stay.

    python3 tools/tests/test_rules_urlpct.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402


def masked(rel, text):
    allc, _ = rules.detect({rel: text})
    return {text[c.start:c.end] for c in allc[rel] if c.score >= 0.5}


cases = [
    ("plain", "a.env", "DATABASE_URL=postgres://svc:Kq7harborMint2@db.example.org:5432/app\n", {"Kq7harborMint2"}),
    ("escape first", "b.env", "DATABASE_URL=postgres://svc:%40Kq7harborMint2@db.example.org:5432/app\n",
     {"%40Kq7harborMint2"}),
    ("escaped $ first", "c.py", 'e = create_engine("mysql://svc:%24Kq7harborMint2@db.example.org/app")\n',
     {"%24Kq7harborMint2"}),
    ("escape inside", "d.env", "DATABASE_URL=postgres://svc:Kq7%40harborMint2@db.example.org:5432/app\n",
     {"Kq7%40harborMint2"}),
    ("%s template", "e.env", "DATABASE_URL=postgres://svc:%s@db.example.org:5432/app\n", set()),
    ("%(name)s template", "f.py", 'URL = "postgres://svc:%(password)s@db.example.org/app"\n', set()),
    ("escaped placeholder word", "g.env", "URL=postgres://svc:%3Cpassword%3E@db.example.org/app\n", set()),
]
bad = 0
for name, rel, text, want in cases:
    got = masked(rel, text) - {"db.example.org"}
    ok = got == want
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"got {got}, want {want}")
sys.exit(1 if bad else 0)
