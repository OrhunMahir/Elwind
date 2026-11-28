"""ACP agent: changes shown as diffs in the IDE, and the restore guard catches more output calls. Offline
(VG_OFFLINE=1, shell scripts as the downstream agent).

- a changed file comes back to the IDE as ACP diff content (path, oldText, newText), real value restored in newText
- a file the agent created comes back as a diff with oldText null
- sys.stderr.write / click.echo / warnings.warn / raise X(...) / Rust macros with a placeholder: the line keeps the
  placeholder (the test answers the permission request with "cancelled", which keeps placeholders)
- ordinary code (a client built with the key) is not flagged

python3 tools/tests/test_acp_diff_guard.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "acp"))
os.environ["VG_OFFLINE"] = "1"
from test_acp_hardening import Agent, ws_dir  # noqa: E402
import elwind_acp as acp  # noqa: E402

KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def turn(ws: Path, down: str):
    a = Agent(ws, down)
    a.prompt(10, "go")
    a.wait(10)
    a.close()
    return a


def diffs(a):
    out = []
    for m in a.msgs:
        u = (m.get("params") or {}).get("update") or {}
        cs = u.get("content")
        out += [c for c in cs if isinstance(c, dict) and c.get("type") == "diff"] if isinstance(cs, list) else []
    return out


def main():
    # 1. diff of a changed file and of a new file
    base, ws = ws_dir()
    (ws / "cfg.py").write_text(f'STRIPE = "{KEY}"\nTIMEOUT = 5\n')
    a = turn(ws, "sh -c 'sed -i s/TIMEOUT\\ =\\ 5/TIMEOUT\\ =\\ 30/ cfg.py; echo x = 1 > new.py' x")
    d = {Path(x["path"]).name: x for x in diffs(a)}
    c = d.get("cfg.py", {})
    check("TIMEOUT = 5" in (c.get("oldText") or "") and "TIMEOUT = 30" in (c.get("newText") or ""),
          "changed file shown as a diff (old and new text)")
    check(KEY in (c.get("newText") or "") and Path(c.get("path", "")).is_absolute(),
          "diff carries the restored real file and an absolute path")
    check("new.py" in d and d["new.py"]["oldText"] is None and d["new.py"]["newText"] == "x = 1\n",
          "created file shown as a diff with no old text")
    check((ws / "cfg.py").read_text() == f'STRIPE = "{KEY}"\nTIMEOUT = 30\n', "real file written as before")

    # 2. more output calls keep their placeholder
    base, ws = ws_dir()
    (ws / "cfg.py").write_text(f'STRIPE = "{KEY}"\n')
    lines = ['sys.stderr.write(\\"k=$p\\")', 'click.echo(\\"$p\\")', 'warnings.warn(\\"$p\\")',
             'raise ValueError(\\"bad $p\\")', 'client = Client(api_key=\\"$p\\")']
    script = "p=$(grep -o \"<[A-Z_]*_[0-9]*>\" cfg.py | head -1); " + \
             "; ".join(f'echo "{ln}" >> cfg.py' for ln in lines)
    turn(ws, f"sh -c '{script}' x")
    real = (ws / "cfg.py").read_text().splitlines()
    check(real[0] == f'STRIPE = "{KEY}"', "the original line gets the real key back")
    for ln, what in zip(real[1:5], ("sys.stderr.write", "click.echo", "warnings.warn", "raise ValueError")):
        check(KEY not in ln and acp.PH.search(ln), f"{what}(...) keeps the placeholder")
    check(len(real) > 5 and KEY in real[5], "ordinary code (client built with the key) gets the real value")

    # 3. the regex itself, other languages
    R = acp.RISKY_CALL
    hits = ['eprintln!("{}", k)', 'println!("{}", k)', 'log::warn!("{}", k)', 'panic!("{}", k)',
            'throw new Error(`k ${k}`)', 'panic(k)', 'click.secho(k)', 'sys.stdout.write(k)']
    miss = ["x = compute(k)", "client = Client(api_key=k)", "error_count = 0", "raise", "printer = make()"]
    check(all(R.search(s) for s in hits), "Rust macros, throw new, panic, click.secho, stdout.write are flagged")
    check(not any(R.search(s) for s in miss), "ordinary calls and names are not flagged")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
