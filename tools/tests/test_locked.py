"""Tests for the locked test split (tools/locked.py, tools/split.py). Offline, no Mellum2.

python3 tools/tests/test_locked.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
tmp = Path(tempfile.mkdtemp())
os.environ["ELWIND_LOCKED_TEST"] = str(tmp / "locked-test")
os.environ.pop("ELWIND_JUDGE", None)
import locked  # noqa: E402

fail = []


def refused(fn, what):
    try:
        fn()
    except SystemExit as e:
        if "locked test split" not in str(e):
            fail.append(f"{what}: wrong message {e}")
        return
    fail.append(f"should refuse: {what}")


def run(*args, judge_env=False):
    env = {k: v for k, v in os.environ.items() if k != "ELWIND_JUDGE"}
    if judge_env:
        env["ELWIND_JUDGE"] = "1"
    return subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True)


s = locked.splits()
test_ids = s["test"]
assert len(test_ids) and not set(test_ids) & (set(s["tune"]) | set(s["val"])), "splits overlap"

# split.py: tune/val in bench/splits, test nowhere without the judge, in the locked folder with it.
r = run("tools/split.py")
assert r.returncode == 0, r.stderr
if (locked.SPLITS / "test").exists() and not r.stderr.startswith("WARNING"):
    fail.append("split.py must warn about a stale bench/splits/test")
if (tmp / "locked-test").exists():
    fail.append("split.py wrote the locked split without --judge")
for args, env in ((("tools/split.py", "--judge"), False), (("tools/split.py",), True)):
    run(*args, judge_env=env)
    if (tmp / "locked-test").exists():
        fail.append(f"split.py wrote the locked split with only one of flag/env: {args} env={env}")
r = run("tools/split.py", "--judge", judge_env=True)
listed = (tmp / "locked-test" / "test.txt").read_text().split() if r.returncode == 0 else []
if sorted(listed) != sorted(test_ids):
    fail.append(f"judge split.py did not write the locked list: {r.stderr}")

# guard(): names, paths, copies.
for x in ("tune", "val", "dev", str(ROOT / "bench/splits/val"), str(ROOT / "bench/dev")):
    locked.guard(x)
refused(lambda: locked.guard("test"), "test")
refused(lambda: locked.guard("test", judge=True), "test with --judge but no ELWIND_JUDGE")
refused(lambda: locked.guard(str(tmp / "locked-test" / "test")), "locked folder")
refused(lambda: locked.guard("bench/splits/test"), "old bench/splits/test path")
copy = tmp / "copy"
copy.mkdir()
shutil.copy(locked.DEV / f"{test_ids[0]}.labels.json", copy)
refused(lambda: locked.guard(str(copy)), "a copy holding a test repo")
refused(lambda: locked.guard(str(locked.DEV / test_ids[0])), "a single test repo dir")
locked.guard(str(locked.DEV / s["val"][0]))
os.environ["ELWIND_JUDGE"] = "1"
assert locked.guard("test", judge=True) == tmp / "locked-test" / "test"
locked.guard(str(copy), judge=True)
os.environ.pop("ELWIND_JUDGE")

# The tools refuse it too.
for args in (("tools/calib.py", "--split", "test"), ("tools/mellum_sim.py", "--split", "test"),
             ("tools/diag.py", str(copy)), ("tools/locked.py", "bench", "test", "--judge")):
    r = run(*args)
    if r.returncode == 0 or "locked test split" not in r.stderr:
        fail.append(f"tool did not refuse: {' '.join(args)}")
r = subprocess.run(["sh", "tools/run.sh", "test", "x"], cwd=ROOT, capture_output=True, text=True,
                   env={k: v for k, v in os.environ.items() if k != "ELWIND_JUDGE"})
if r.returncode == 0 or "locked test split" not in r.stderr:
    fail.append("run.sh did not refuse test")

shutil.rmtree(tmp)
if fail:
    print("\n".join("FAIL: " + f for f in fail), file=sys.stderr)
    sys.exit(1)
print("locked split tests: ok")
