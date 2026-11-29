"""Codex review follow-ups: multi-line call arguments, multi-line credential lists, numeric passwords in prose,
UTF-16 text files. Positive and negative pairs, rules only (no Mellum2).

    python3 tools/tests/test_rules_codex2.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import rules  # noqa: E402

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


def masked(rel, text):
    cands, _ = rules.detect({rel: text})
    return {text[c.start:c.end] for c in cands.get(rel, []) if c.score >= rules.MASK}


# (a) positional credentials of a call written one argument per line
check("multi-line login", "Tolbe77Grand" in masked("a.py", 'session.login(\n    "svc_report",\n    "Tolbe77Grand",\n)\n'))
check("multi-line call, no user/password shape",
      not masked("a.py", 'log.info(\n    "connecting",\n    "to the server",\n)\n'))
check("multi-line call with a comment is left alone",
      "Tolbe77Grand" not in masked("a.py", 'session.login(\n    "svc_report",  # user\n    "Tolbe77Grand",\n)\n'))
# (b) credential lists written one value per line, each value judged on its own
m = masked("b.py", 'ALLOWED_TOKENS = [\n    "ghp_x",\n    "Zq8vLm2pWx9rTk4n",\n]\n')
check("multi-line token list", "Zq8vLm2pWx9rTk4n" in m and "ghp_x" not in m, m)
check("yaml list under a password key", "Zq8vLm2pWx9rTk4n" in masked("b.yaml", "passwords:\n  - Zq8vLm2pWx9rTk4n\n"))
check("list under a neutral key", not masked("b.py", 'NAMES = [\n    "Zq8vLm2pWx9rTk4n",\n]\n'))
check("list of calls is no value list", not rules.key_list_below(
    rules.FileCtx("b.py", 'TOKENS = [\n    make_token("Zq8vLm2pWx9rTk4n"),\n]\n', rules.mine_repo({})), "TOKENS = [", 0))
# (d) numeric passwords in prose
check("prose numeric password", "739154" in masked("d.md", "The admin password is 739154.\n"))
for txt in ("The minimum password length is 12.\n", "The password is 12 characters long.\n",
            "Pin is 2024 for the demo.\n", "The password is 1234 in the example.\n"):
    check(f"prose negative: {txt.strip()}", not masked("d.md", txt), masked("d.md", txt))

# (c) UTF-16 text files are scanned, written back in UTF-16, restored byte for byte
conf = "[auth]\r\napi_key = sk_live_4eC39HqLyjWDarjtT1zdp7dc\r\n"
blob = b"\xff\xfe\x00\xd8garbage"  # starts like UTF-16 but is not text
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "in").mkdir()
    orig = b"\xff\xfe" + conf.encode("utf-16-le")
    (d / "in" / "app.config").write_bytes(orig)
    (d / "in" / "x.bin").write_bytes(blob)
    gw = [sys.executable, str(ROOT / "gateway" / "gateway.py")]
    subprocess.run(gw + ["sanitize", "--in", str(d / "in"), "--out", str(d / "out"), "--map", str(d / "m.json")], check=True)
    out = (d / "out" / "app.config").read_bytes()
    check("utf-16 masked", "sk_live" not in out.decode("utf-16") and out[:2] == b"\xff\xfe", out[:80])
    check("utf-16 line count kept", out.decode("utf-16").count("\n") == conf.count("\n"))
    check("binary with an FF FE start untouched", (d / "out" / "x.bin").read_bytes() == blob)
    subprocess.run(gw + ["restore", "--in", str(d / "out"), "--out", str(d / "back"), "--map", str(d / "m.json")], check=True)
    check("utf-16 restore exact", (d / "back" / "app.config").read_bytes() == orig)
    check("mapping has the key", "sk_live_4eC39HqLyjWDarjtT1zdp7dc" in json.loads((d / "m.json").read_text()).values())
sys.exit(1 if bad else 0)
