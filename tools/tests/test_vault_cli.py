"""Elwind Vault CLI (acp/elwind_vault.py) on demo/sample_app, offline, no Mac needed.

Checks: the list shows typed placeholders and never a full value; reveal refuses without a terminal; reveal and
copy refuse without owner authentication (no fallback); copy hands the value to the clipboard helper on stdin,
never on the command line; temp copies are gone afterwards; the project is untouched.

python3 tools/tests/test_vault_cli.py
"""
import contextlib
import io
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "demo" / "sample_app"
sys.path.insert(0, str(ROOT / "acp"))
import elwind_vault as vault  # noqa: E402

ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = vault.main([str(APP), *args])
    return code, out.getvalue(), err.getvalue()


before = {p: p.read_bytes() for p in APP.rglob("*") if p.is_file()}
tmp_before = set(Path(tempfile.gettempdir()).glob("elwind-acp-*"))
rows = vault.collect(APP)
values = [r["value"] for r in rows]
check(len(rows) >= 5, f"vault lists the sample's secrets ({len(rows)})")
check(all(r["ph"].startswith("<") and "SECRET" not in r["ph"] for r in rows if r["kind"] != "SECRET"),
      "typed placeholders, as the agent uses them")

code, out, _ = run()
check(code == 0 and "<DB_PASSWORD_1>" in out, "list prints placeholders with their kind")
check(not any(v in out for v in values if len(v) > 4), "list never prints a full value")

code, out, err = run("--reveal", rows[0]["ph"])  # stdout is a StringIO: not a terminal
check(code == 1 and "terminal" in err and rows[0]["value"] not in out + err, "reveal refuses without a terminal")

real_owner, real_helper = vault.owner_ok, vault.helper
vault.owner_ok = lambda reason: (False, "refused: not confirmed")
code, out, err = run("--copy", rows[0]["ph"])
check(code == 1 and rows[0]["value"] not in out + err, "copy refuses without owner authentication")
vault.owner_ok = real_owner
if sys.platform != "darwin":
    code, out, err = run("--copy", rows[0]["ph"])
    check(code == 1 and "no fallback" in err, "no Touch ID on this machine: refused, no fallback")

with tempfile.TemporaryDirectory() as d:
    got, argv = Path(d) / "stdin", Path(d) / "argv"
    fake = Path(d) / "clip"
    fake.write_text(f"#!/bin/sh\necho \"$@\" > {argv}\ncat > {got}\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    vault.owner_ok = lambda reason: (True, "")
    vault.helper = lambda name: fake
    code, out, err = run("--copy", rows[0]["ph"])
    vault.owner_ok, vault.helper = real_owner, real_helper
    import time
    for _ in range(50):
        if got.exists() and got.read_text():
            break
        time.sleep(0.1)
    check(code == 0 and got.read_text() == rows[0]["value"], "copy after confirmation: value reaches the helper on stdin")
    check(rows[0]["value"] not in argv.read_text() and rows[0]["value"] not in out + err,
          "value never on the command line or in the output")

check(run("--reveal", "<NOPE_9>")[0] == 1, "unknown placeholder refused")
check(set(Path(tempfile.gettempdir()).glob("elwind-acp-*")) == tmp_before, "temp copies wiped")
check({p: p.read_bytes() for p in APP.rglob("*") if p.is_file()} == before, "project untouched")
sys.exit(0 if ok else 1)
