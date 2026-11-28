#!/usr/bin/env python3
"""Check the gateway contract (README "Rules the scorer enforces") on real repos, without labels.

    python3 tools/integrity_check.py --bench bench/dev --sample 10 --seed 1
    python3 tools/integrity_check.py --gateway "organizers/docker_gateway.sh elwind-gw" --sample 3 --jobs 1
    python3 tools/integrity_check.py --repo bench/dev/00408ef6 --repo some/other/dir

Per repo it runs `sanitize` and `restore` exactly like organizers/score.py and asserts:

  files      every input file is in the output under the same path, and nothing extra
  lines      every output file has the same number of "\\n" as its input
  mapping    mapping.json is a flat {placeholder: value} object, no value contains "\\n",
             every placeholder in the output is in the mapping, every mapping entry is used
  consistent one value -> one placeholder (and one placeholder -> one value)
  roundtrip  restore(sanitize(repo)) is byte-identical for every file
  parse      a file that parsed before still parses with placeholders replaced by a neutral literal
             (same parsers as organizers/score.py, imported read-only)
  time       sanitize and restore each finish within --limit seconds (container start included
             when the gateway is organizers/docker_gateway.sh)
  offline    restore runs with no network: under `unshare -n` when available, and always with
             proxies and MELLUM_URL pointing at a closed local port and a dummy MELLUM_KEY

Never calls Mellum2: sanitize also runs with a dummy MELLUM_KEY and MELLUM_URL on a closed port
unless --pass-env is given. Exit code 0 only if every check passed on every repo.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import locked  # noqa: E402
DEFAULT_GATEWAY = f"{sys.executable} {ROOT / 'gateway' / 'gateway.py'}"
PH_ANY = re.compile(r"<SECRET_\d+>")


def load_scorer():
    """organizers/score.py as a module, for its parsers (we never modify it)."""
    spec = importlib.util.spec_from_file_location("org_score", ROOT / "organizers" / "score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def closed_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # nothing listens here afterwards: connections are refused at once
    return port


def offline_env(pass_env: bool) -> dict:
    env = dict(os.environ)
    if pass_env:
        return env
    dead = f"http://127.0.0.1:{closed_port()}"
    env["MELLUM_KEY"] = "integrity-check-no-key"
    env["MELLUM_URL"] = dead
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy", "ALL_PROXY", "all_proxy"):
        env[k] = dead
    env["NO_PROXY"] = env["no_proxy"] = ""
    return env


def unshare_prefix() -> list:
    """`unshare -n` as root, `unshare -rn` (user namespace) otherwise; [] if neither works."""
    if not shutil.which("unshare"):
        return []
    for pre in (["unshare", "-n"], ["unshare", "-rn"]):
        try:
            if subprocess.run(pre + ["true"], capture_output=True, timeout=10).returncode == 0:
                return pre
        except (OSError, subprocess.TimeoutExpired):
            pass
    return []


def can_unshare() -> bool:
    return bool(unshare_prefix())


def run(cmd: list, env: dict, timeout: float):
    t = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
        return r.returncode == 0, time.time() - t, (r.stderr or "")[-400:]
    except subprocess.TimeoutExpired:
        return False, time.time() - t, "timeout"


def files_of(d: Path) -> set:
    return {str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()} if d.exists() else set()


def check_repo(repo: Path, gateway: list, args, scorer, use_unshare: bool) -> dict:
    res = {"repo": repo.name, "fail": []}
    fail = res["fail"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        out, back, mp = tmp / "out", tmp / "restored", tmp / "map" / "mapping.json"
        mp.parent.mkdir()
        env = offline_env(args.pass_env)
        ok, dt, err = run(gateway + ["sanitize", "--in", str(repo), "--out", str(out), "--map", str(mp)],
                          env, args.limit + 30)
        res["sanitize_s"] = round(dt, 2)
        if not ok:
            fail.append(f"sanitize failed: {err.strip()[-200:]}")
            return res
        if dt > args.limit:
            fail.append(f"time: sanitize {dt:.1f}s > {args.limit:.0f}s")

        src_files, out_files = files_of(repo), files_of(out)
        if src_files - out_files:
            fail.append(f"files: {len(src_files - out_files)} missing, e.g. {sorted(src_files - out_files)[:3]}")
        if out_files - src_files:
            fail.append(f"files: {len(out_files - src_files)} extra, e.g. {sorted(out_files - src_files)[:3]}")

        try:
            mapping = json.loads(mp.read_text(encoding="utf-8"))
            assert isinstance(mapping, dict) and all(isinstance(k, str) and isinstance(v, str)
                                                     for k, v in mapping.items())
        except Exception as e:  # noqa: BLE001
            fail.append(f"mapping: unreadable or not a flat str->str object ({e})")
            mapping = {}
        res["placeholders"] = len(mapping)
        if any("\n" in v for v in mapping.values()):
            fail.append("mapping: a masked value contains a newline")
        if any(v == "" for v in mapping.values()):
            fail.append("mapping: empty value masked")
        by_value = {}
        for ph, v in mapping.items():
            by_value.setdefault(v, []).append(ph)
        dup = {v: phs for v, phs in by_value.items() if len(phs) > 1}
        if dup:
            fail.append(f"consistent: {len(dup)} values have more than one placeholder")

        used, line_bad, parse_bad, parse_n = set(), [], [], 0
        ph_re = re.compile("|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))) if mapping else None
        for rel in sorted(src_files & out_files):
            a, b = (repo / rel).read_bytes(), (out / rel).read_bytes()
            if a.count(b"\n") != b.count(b"\n"):
                line_bad.append(rel)
            if a == b:
                continue
            bt = b.decode("utf-8", errors="surrogateescape")
            at = a.decode("utf-8", errors="surrogateescape")
            # placeholders the gateway introduced (text that was already in the input does not count)
            new = [m for m in PH_ANY.findall(bt)]
            for m in PH_ANY.findall(at):
                if m in new:
                    new.remove(m)
            used.update(new)
            p = repo / rel
            if p.suffix.lower() in scorer.PARSED_EXT:
                ra, rb = a.decode("utf-8", errors="replace"), b.decode("utf-8", errors="replace")
                if scorer.parses(p, ra):
                    parse_n += 1
                    if not scorer.parses(p, ph_re.sub("0", rb) if ph_re else rb):
                        parse_bad.append(rel)
        if line_bad:
            fail.append(f"lines: {len(line_bad)} files changed line count, e.g. {line_bad[:3]}")
        unknown = used - set(mapping)
        if unknown:
            fail.append(f"mapping: {len(unknown)} placeholders in output but not in mapping, e.g. {sorted(unknown)[:3]}")
        unused = set(mapping) - used
        if unused:
            fail.append(f"mapping: {len(unused)} mapping entries never used in output")
        if parse_bad:
            fail.append(f"parse: {len(parse_bad)}/{parse_n} parsable files broke, e.g. {parse_bad[:3]}")
        res["parse_checked"] = parse_n

        # restore: no network. unshare -n removes every interface but loopback; the dead proxies
        # catch gateways that would otherwise try. docker_gateway.sh adds --network none itself.
        renv = offline_env(False)
        rcmd = gateway + ["restore", "--in", str(out), "--out", str(back), "--map", str(mp)]
        if use_unshare:
            rcmd = unshare_prefix() + rcmd
        ok, dt, err = run(rcmd, renv, args.limit + 30)
        res["restore_s"] = round(dt, 2)
        if not ok:
            fail.append(f"restore failed (offline): {err.strip()[-200:]}")
            return res
        if dt > args.limit:
            fail.append(f"time: restore {dt:.1f}s > {args.limit:.0f}s")
        bad = [f for f in sorted(src_files)
               if not (back / f).is_file() or (back / f).read_bytes() != (repo / f).read_bytes()]
        if bad:
            fail.append(f"roundtrip: {len(bad)}/{len(src_files)} files differ, e.g. {bad[:3]}")
        extra = files_of(back) - src_files
        if extra:
            fail.append(f"roundtrip: {len(extra)} extra files after restore")
    return res


def pick_repos(args) -> list:
    locked.guard_all(args.repo or [args.bench], args.judge)
    if args.repo:
        return [Path(r) for r in args.repo]
    labels = sorted(Path(args.bench).glob("*.labels.json"))
    if 0 < args.sample < len(labels):  # same picking as organizers/score.py --sample/--seed
        labels = sorted(random.Random(args.seed).sample(labels, args.sample))
    repos = [Path(args.bench) / p.name.removesuffix(".labels.json") for p in labels]
    if not labels:  # a plain folder of repos
        repos = sorted(p for p in Path(args.bench).iterdir() if p.is_dir())
    return repos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gateway", default=DEFAULT_GATEWAY, help="gateway command (default: gateway/gateway.py)")
    ap.add_argument("--bench", default=str(ROOT / "bench" / "dev"))
    ap.add_argument("--repo", action="append", help="check this repo dir (repeatable); overrides --bench")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=float, default=300.0, help="seconds per repo per command")
    ap.add_argument("--pass-env", action="store_true",
                    help="give sanitize the real environment (MELLUM_KEY etc). Off by default: no Mellum2 calls")
    ap.add_argument("--no-unshare", action="store_true", help="do not wrap restore in `unshare -n`")
    ap.add_argument("--soft", default="", help="comma-separated check names that are reported but do not fail "
                    "the run, e.g. --soft parse (parse breaks cost score, they do not void the repo)")
    ap.add_argument("--report", type=Path, help="write per-repo results as json")
    ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
    args = ap.parse_args()

    scorer = load_scorer()
    gateway = shlex.split(args.gateway)
    use_unshare = not args.no_unshare and "docker" not in args.gateway and can_unshare()
    repos = pick_repos(args)
    print(f"integrity: {len(repos)} repos, gateway: {args.gateway}, parsers: {scorer.PARSERS}, "
          f"restore offline via {'unshare -n + ' if use_unshare else ''}dead proxies", file=sys.stderr)

    def one(r):
        res = check_repo(r, gateway, args, scorer, use_unshare)
        state = "ok" if not res["fail"] else "FAIL"
        print(f"  {res['repo']}: {state} sanitize {res.get('sanitize_s', '-')}s restore {res.get('restore_s', '-')}s"
              + "".join(f"\n      {f}" for f in res["fail"]), file=sys.stderr)
        return res

    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(one, repos))
    soft = {c for c in args.soft.split(",") if c}
    failed = [r for r in results if any(f.split(":")[0] not in soft for f in r["fail"])]
    soft_hits = sum(1 for r in results for f in r["fail"] if f.split(":")[0] in soft)
    times = [r.get("sanitize_s", 0) for r in results] + [r.get("restore_s", 0) for r in results]
    slow_s = max(results, key=lambda r: r.get("sanitize_s", 0)) if results else {}
    slow_r = max(results, key=lambda r: r.get("restore_s", 0)) if results else {}
    summary = {"repos": len(results), "failed": len(failed), "soft_failures": soft_hits,
               "max_sanitize_s": slow_s.get("sanitize_s"), "max_sanitize_repo": slow_s.get("repo"),
               "max_restore_s": slow_r.get("restore_s"), "max_restore_repo": slow_r.get("repo"),
               "max_s": max(times) if times else None, "limit_s": args.limit}
    print(json.dumps(summary, indent=1))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"summary": summary, "repos": results}, indent=1))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
