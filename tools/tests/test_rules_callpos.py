"""Passwords passed positionally to login/connect calls: the call's own arguments decide, not the line.

    python3 tools/tests/test_rules_callpos.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402


def masked(rel, text):
    allc, _ = rules.detect({rel: text})
    return {text[c.start:c.end] for c in allc[rel] if c.score >= 0.5}


PW = "harbor7Kite"
cases = [
    ("plain call", "a.py", f'client.login("svc_report", "{PW}")\n', {PW}),
    ("log call first", "b.py", f'log.info("connecting"); client.login("svc_report", "{PW}")\n', {PW}),
    ("log call first, js", "c.js", f'console.log("auth start"); api.login("svc_report", "{PW}");\n', {PW}),
    ("host and port first", "d.py", f'return open_conn("db1.example.org", 5432, "svc_report", "{PW}")\n', {PW}),
    ("user attribute first", "e.py", f'client.login(self.user, "{PW}")\n', {PW}),
    ("neutral variable", "f.py", f'def run():\n    p = "{PW}"\n    client.login("svc_report", p)\n', {PW}),
    ("variable reassigned", "g.py", f'def run():\n    p = "{PW}"\n    p = read_pw()\n    client.login("svc_report", p)\n', set()),
    ("variable of another function", "h.py", f'def a():\n        p = "{PW}"\ndef b():\n    client.login("svc_report", p)\n', set()),
    ("keyword arguments", "i.py", 'client.login(username="svc_report", password=pw)\n', set()),
    ("one-argument call", "j.js", "passport.authenticate('github', { failureRedirect: '/signin' })\n", set()),
    ("unknown variable before a literal", "k.py", 'add_login(user, date, "smtp", client)\n', set()),
]
bad = 0
for name, rel, text, want in cases:
    got = masked(rel, text) - {"db1.example.org"}
    ok = got == want
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"got {got}, want {want}")
sys.exit(1 if bad else 0)
