"""The locked test split: judge-only, kept outside the repo.

The test split (20% of bench/dev, see tools/split.py) is the only untouched estimate of the hidden-set
score, so rule-building must never score it. Its symlinks and list live in a folder outside the repo
(default: <folder that holds the main checkout>/locked-test, override with ELWIND_LOCKED_TEST), never in
bench/splits/. Every tool that takes a split or a bench directory calls `guard()` first. A bench that holds
any test repo is refused unless BOTH the `--judge` flag is passed AND ELWIND_JUDGE=1 is set in the
environment. The agents' Bash guard (tools/hooks/guard-bash.sh) blocks commands that mention either.

This is a seatbelt against mistakes, not a sandbox: bench/dev itself still holds the test repos.

CLI (used by the shell scripts):
    python3 tools/locked.py bench <split-or-dir> [--judge]   -> prints the bench path, or exits 2
"""
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV = ROOT / "bench" / "dev"
SPLITS = ROOT / "bench" / "splits"
SEED = 20261128
FREE = ("tune", "val")


def _main_checkout() -> Path:
    """The main checkout, also when running from a git worktree (worktrees share its .git)."""
    try:
        common = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
        if common:
            return Path(common).parent
    except (OSError, subprocess.CalledProcessError):
        pass
    return ROOT


LOCKED = Path(os.environ.get("ELWIND_LOCKED_TEST") or _main_checkout().parent / "locked-test")


def splits() -> dict:
    """Fixed-seed split of bench/dev into tune (60%) / val (20%) / test (20%)."""
    repos = sorted(p.name.removesuffix(".labels.json") for p in DEV.glob("*.labels.json"))
    random.Random(SEED).shuffle(repos)
    n = len(repos)
    cut1, cut2 = int(n * 0.6), int(n * 0.8)
    return {"tune": repos[:cut1], "val": repos[cut1:cut2], "test": repos[cut2:]}


def judge_ok(flag: bool) -> bool:
    return bool(flag) and os.environ.get("ELWIND_JUDGE") == "1"


def refuse(what: str):
    sys.exit(f"REFUSED: {what} is the locked test split (judge only). Tune on `tune`, validate on `val`, "
             "holdout_synth, heldout_dev or reworded docs. Only the judge, after Orhun's yes for that run, "
             "passes --judge with ELWIND_JUDGE=1. See docs/TEAM.md.")


def _is_full_dev(p: Path) -> bool:
    try:
        return p.resolve() == DEV.resolve()
    except OSError:
        return False


def _holds_test_repo(p: Path, test_ids: set) -> bool:
    if not p.is_dir():
        return False
    if p.name in test_ids:  # a single repo dir
        return True
    return any(c.name.removesuffix(".labels.json") in test_ids for c in p.iterdir())


def guard(bench, judge: bool = False) -> Path:
    """Return the bench dir for a split name ('tune', 'val', 'dev', 'test') or a path, refusing the locked split."""
    s = str(bench)
    if s == "dev":
        return DEV
    if s in FREE:
        return SPLITS / s
    if s == "test":
        if not judge_ok(judge):
            refuse("`test`")
        return LOCKED / "test"
    p = Path(s)
    parts = p.absolute().parts
    named = "locked-test" in parts or parts[-2:] == ("splits", "test")
    if not judge_ok(judge):
        if named:
            refuse(s)
        try:
            inside = p.absolute().resolve().is_relative_to(LOCKED.resolve())
        except OSError:
            inside = False
        if inside:
            refuse(s)
        # Content check: catches copies, reworded copies and hand-made subsets of the test repos.
        # bench/dev itself holds all of them and stays allowed (integrity checks, sampled Mellum runs).
        if not _is_full_dev(p) and _holds_test_repo(p, set(splits()["test"])):
            refuse(f"{s} (it holds test-split repos)")
    return p


def guard_all(paths, judge: bool = False):
    for p in paths:
        guard(p, judge)


if __name__ == "__main__":
    args = sys.argv[1:]
    judge = "--judge" in args
    args = [a for a in args if a != "--judge"]
    if len(args) != 2 or args[0] != "bench":
        sys.exit(__doc__.split("CLI (used by the shell scripts):")[1].strip())
    name = args[1]
    if "/" not in name and name not in ("tune", "val", "dev", "test"):
        name = str(SPLITS / name)  # e.g. a split another tool made in bench/splits/
    try:
        print(guard(name, judge))
    except SystemExit as e:
        print(e, file=sys.stderr)
        sys.exit(2)
