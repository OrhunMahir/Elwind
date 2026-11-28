"""Gateway contract tests on small hand-made repos (stdlib unittest, no Mellum2, no network).

    python3 -m unittest discover -s tests -v
    GATEWAY_CMD="organizers/docker_gateway.sh elwind-gw" python3 -m unittest tests.test_contract -v

The fixtures are generic made-up values, not dev data. They target the places where integrity breaks
easily: CRLF, invalid UTF-8, BOM, binary files, no trailing newline, the same value in several files,
a value that appears twice on one line, structured files that must still parse.

The fail-closed tests point MELLUM_URL at a local mock that is down, rate-limits, answers empty,
answers garbage or hangs. Whatever the gateway does with Mellum2, none of those may mask fewer values
than a mock that answers "not a secret" for everything. If the gateway does not call Mellum2 at all
the tests still pass (nothing to fail open).
"""
from __future__ import annotations

import http.server
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATEWAY = shlex.split(os.environ.get("GATEWAY_CMD", f"{sys.executable} {ROOT / 'gateway' / 'gateway.py'}"))
sys.path.insert(0, str(ROOT / "tools"))
import integrity_check as ic  # noqa: E402
# files written by the docker image are owned by root; a non-root CI user cannot delete them (ignore_cleanup_errors)

SCORER = ic.load_scorer()
# flags that switch the Mellum2 layer on (before the subcommand); override with GATEWAY_MELLUM_ARGS
MELLUM_ARGS = shlex.split(os.environ.get("GATEWAY_MELLUM_ARGS", "--mellum"))

# made-up values that any reasonable detector should mask
K1 = "sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc"
K2 = "ghp_" + "wWPw5k4aXcaT4fNP0UcnZwJUVFk6LO0pINUx"
PW = "Tr0ub4dor&3xQ!9zLm"
PEM_LINE = "MIIEowIBAAKCAQEA" + "q3Fz8Yt0Xb2mW9kLp7RsVd1nH6cJ4eG5aT8uB0iQ2wE"

FIXTURE = {
    "app/config.py": f'import os\nAPI_KEY = "{K1}"\nDEBUG = False\nTOKEN = os.getenv("T", "{K2}")\n',
    "app/settings.json": json.dumps({"db": {"user": "svc", "password": PW}, "stripe": K1}, indent=2) + "\n",
    "deploy/values.yaml": f"service:\n  name: api\n  apiKey: \"{K1}\"\n  token: {K2}\n",
    "deploy/conf.toml": f'[db]\nhost = "localhost"\npassword = "{PW}"\n',
    "web/client.js": f'const key = "{K1}";\nmodule.exports = {{ key, other: \'{K2}\' }};\n',
    "crlf/win.ini": f"[auth]\r\ntoken={K2}\r\npassword={PW}\r\n",
    "latin1/notes.txt": b"caf\xe9 \xff\xfe\n".decode("utf-8", "surrogateescape") + f"password = {PW}\n",
    "bom/app.py": "﻿" + f'SECRET = "{K1}"\n',
    "twice/line.sh": f'curl -H "Authorization: Bearer {K2}" -u admin:{PW} https://x/{K2}\n',
    "no_newline.env": f"API_KEY={K1}",
    "empty.txt": "",
    "dir with space/k.cfg": f"key={K1}\n",
    "keys/id_rsa": f"-----BEGIN RSA PRIVATE KEY-----\n{PEM_LINE}\n-----END RSA PRIVATE KEY-----\n",
    "README.md": "# demo\nNothing secret here. Version 1.2.3, see https://example.com/docs\n",
}
BINARY = {"img/logo.png": b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(range(256)) + b"\n\x00\xff"}


def make_repo(root: Path, extra: dict | None = None) -> Path:
    repo = root / "repo"
    for rel, text in {**FIXTURE, **(extra or {})}.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8", "surrogateescape") if isinstance(text, str) else text)
    for rel, data in BINARY.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return repo


def run_gw(cmd: str, src: Path, dst: Path, mp: Path, env: dict | None = None, timeout: float = 300,
           extra: list | None = None):
    full = GATEWAY + (extra or []) + [cmd, "--in", str(src), "--out", str(dst), "--map", str(mp)]
    t = time.time()
    r = subprocess.run(full, capture_output=True, text=True, timeout=timeout,
                       env=env or ic.offline_env(False))
    return r, time.time() - t


class Args:
    limit = 300.0
    pass_env = False


class ContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls.tmp.name)
        cls.repo = make_repo(cls.root)
        cls.out, cls.back = cls.root / "out", cls.root / "back"
        cls.mp = cls.root / "map" / "mapping.json"
        cls.mp.parent.mkdir()
        r, cls.sanitize_s = run_gw("sanitize", cls.repo, cls.out, cls.mp)
        assert r.returncode == 0, r.stderr[-2000:]
        cls.mapping = json.loads(cls.mp.read_text(encoding="utf-8"))
        r, cls.restore_s = run_gw("restore", cls.out, cls.back, cls.mp)
        assert r.returncode == 0, r.stderr[-2000:]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def files(self, d):
        return ic.files_of(d)

    def test_same_paths(self):
        self.assertEqual(self.files(self.repo), self.files(self.out))
        self.assertEqual(self.files(self.repo), self.files(self.back))

    def test_line_counts(self):
        for rel in self.files(self.repo):
            a, b = (self.repo / rel).read_bytes(), (self.out / rel).read_bytes()
            self.assertEqual(a.count(b"\n"), b.count(b"\n"), rel)
            self.assertEqual(a.count(b"\r"), b.count(b"\r"), rel)

    def test_roundtrip_bytes(self):
        for rel in self.files(self.repo):
            self.assertEqual((self.repo / rel).read_bytes(), (self.back / rel).read_bytes(), rel)

    def test_binary_untouched(self):
        for rel, data in BINARY.items():
            self.assertEqual((self.out / rel).read_bytes(), data, rel)

    def test_mapping_shape(self):
        self.assertIsInstance(self.mapping, dict)
        for ph, v in self.mapping.items():
            self.assertRegex(ph, r"^<SECRET_\d+>$")
            self.assertIsInstance(v, str)
            self.assertTrue(v, "empty value masked")
            self.assertNotIn("\n", v)

    def test_one_value_one_placeholder(self):
        values = list(self.mapping.values())
        self.assertEqual(len(values), len(set(values)), "a value got two placeholders")
        # the same value is replaced by the same placeholder in every file it occurs in
        inv = {v: ph for ph, v in self.mapping.items()}
        for v, ph in inv.items():
            for rel in self.files(self.repo):
                src = (self.repo / rel).read_bytes().decode("utf-8", "surrogateescape")
                out = (self.out / rel).read_bytes().decode("utf-8", "surrogateescape")
                if v in src and ph in out:
                    self.assertNotIn(v, out, f"{rel}: value masked in one place but left in another")

    def test_obvious_secrets_masked(self):
        # sanity check that the fixture exercises masking at all; not a detector quality test
        masked = set(self.mapping.values())
        self.assertTrue({K1, K2} & masked, "fixture secrets not masked at all: integrity tests would be vacuous")

    def test_still_parses(self):
        ph_re = re.compile("|".join(re.escape(k) for k in sorted(self.mapping, key=len, reverse=True)))
        for rel in self.files(self.repo):
            p = self.repo / rel
            if p.suffix.lower() not in SCORER.PARSED_EXT:
                continue
            orig = p.read_bytes().decode("utf-8", "replace")
            if not SCORER.parses(p, orig):
                continue
            out = (self.out / rel).read_bytes().decode("utf-8", "replace")
            self.assertTrue(SCORER.parses(p, ph_re.sub("0", out) if self.mapping else out), rel)

    def test_time(self):
        self.assertLess(self.sanitize_s, 300)
        self.assertLess(self.restore_s, 300)

    def test_integrity_check_tool_agrees(self):
        res = ic.check_repo(self.repo, GATEWAY, Args, SCORER, use_unshare=False)
        self.assertEqual(res["fail"], [])


class RestoreOfflineTest(unittest.TestCase):
    """restore must work from mapping.json alone: no network, no key."""

    def test_restore_without_network(self):
        if not ic.can_unshare() or "docker" in " ".join(GATEWAY):
            self.skipTest("unshare -n not available (docker_gateway.sh already uses --network none)")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            t = Path(t)
            repo = make_repo(t)
            mp = t / "m" / "mapping.json"
            mp.parent.mkdir()
            r, _ = run_gw("sanitize", repo, t / "o", mp)
            self.assertEqual(r.returncode, 0, r.stderr[-1000:])
            env = ic.offline_env(False)
            env.pop("MELLUM_KEY", None)
            full = ic.unshare_prefix() + GATEWAY + ["restore", "--in", str(t / "o"), "--out", str(t / "b"), "--map", str(mp)]
            r = subprocess.run(full, capture_output=True, text=True, env=env, timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr[-1000:])
            for rel in ic.files_of(repo):
                self.assertEqual((repo / rel).read_bytes(), (t / "b" / rel).read_bytes(), rel)


class PreexistingPlaceholderTest(unittest.TestCase):
    """Input that already contains placeholder-shaped text must still round-trip byte for byte."""

    def test_literal_placeholder_in_input(self):
        extra = {"docs/template.md": "Replace <SECRET_1> and <SECRET_2> with your own values.\n",
                 "docs/also.py": f'X = "<SECRET_1>"\nY = "{K1}"\n'}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            t = Path(t)
            repo = make_repo(t, extra)
            res = ic.check_repo(repo, GATEWAY, Args, SCORER, use_unshare=False)
            self.assertEqual([f for f in res["fail"] if f.startswith("roundtrip")], [], res["fail"])


class InvalidByteInSecretTest(unittest.TestCase):
    """An invalid UTF-8 byte INSIDE a masked value (latin-1 password) must not break the mapping write."""

    def test_invalid_byte_inside_password(self):
        extra = {"latin1/app.ini": b"[db]\nuser = svc\npassword = Tr0ub4d\xe9r3xQ9zLm\n"}
        # plain rules, and the image default without a key. The image's entrypoint already carries --mellum
        # and organizers/docker_gateway.sh takes no flags before the subcommand, so one run covers it there
        for flags in ([[]] if "docker" in " ".join(GATEWAY) else [[], ["--mellum"]]):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
                t = Path(t)
                repo = make_repo(t, extra)
                mp = t / "map" / "mapping.json"
                mp.parent.mkdir()
                r, _ = run_gw("sanitize", repo, t / "out", mp, extra=flags)
                self.assertEqual(r.returncode, 0, r.stderr[-2000:])
                out = (t / "out" / "latin1/app.ini").read_bytes()
                self.assertNotIn(b"Tr0ub4d", out)
                r, _ = run_gw("restore", t / "out", t / "back", mp)
                self.assertEqual(r.returncode, 0, r.stderr[-2000:])
                for rel in ic.files_of(repo):
                    self.assertEqual((repo / rel).read_bytes(), (t / "back" / rel).read_bytes(), rel)


class InProcessEdgeTest(unittest.TestCase):
    """Edge inputs that crashed whole repos, checked on the gateway modules directly."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "gateway"))
        import mellum
        import rules
        cls.mellum, cls.rules = mellum, rules

    def test_retry_after_forms(self):
        ra = self.mellum.retry_after
        self.assertEqual(ra("3"), 3.0)
        self.assertEqual(ra(None), 6.0)
        self.assertEqual(ra("soon"), 6.0)
        self.assertEqual(ra("Sat, 28 Nov 2020 16:00:00 GMT"), 0.0)  # in the past: no wait
        self.assertGreater(ra("Fri, 01 Jan 2100 00:00:00 GMT"), 1e6)  # callers cap the sleep

    def test_ipv6_internal_net_vs_ipv4_cidr(self):
        ctx = self.rules.RepoCtx() if hasattr(self.rules, "RepoCtx") else None
        if ctx is None:
            self.skipTest("rules.RepoCtx not found")
        import ipaddress
        ctx.internal_nets = [ipaddress.ip_network("fd00:1234::/48"), ipaddress.ip_network("10.20.0.0/16")]
        for ip, net in (("85.14.2.0", "/24"), ("10.20.30.0", "/24"), ("10.20.30.0", "/16")):
            self.rules.ip_score(ip, net, ctx)  # must not raise TypeError
        self.rules.ip_score("85.14.2.17", None, ctx)


class PropagateTest(unittest.TestCase):
    """Which masked values are also masked at their other occurrences (gateway.propagate), and that the path
    the image runs (--mellum, no key) gives the same output as the plain rules path CI scores."""

    PW = "harbor-kettle-violet-anchor"  # made up
    VEC = "000102030405060708090a0b0c0d0e0f"

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "gateway"))
        import gateway
        import rules
        cls.gateway, cls.rules = gateway, rules

    def spread(self, kind, value, extra_files=None, drop=(), repeats=1):
        src = f"note `admin` / `{value}` here\n"
        files = {"docs/run.md": src, "docs/other.md": f"again `{value}` and x{value}x\n" * repeats, **(extra_files or {})}
        s = src.index(value)
        cand = self.rules.Cand(s, s + len(value), 0.75, kind, 1)
        spans = {rel: [] for rel in files if rel not in drop}
        spans["docs/run.md"].append((s, s + len(value)))
        self.gateway.propagate(files, spans, [("docs/run.md", cand)])
        return {rel: [files[rel][a:b] for a, b in ss] for rel, ss in spans.items()}

    def test_login_pair_is_spread(self):
        got = self.spread("pair", self.PW)
        self.assertEqual(got["docs/other.md"], [self.PW])  # the whole-token occurrence, not the one inside x..x

    def test_other_kinds_are_not_spread(self):
        for kind in ("cue", "prose", "assign:neutral", "assign:strong", "decoded", "known", "host"):
            with self.subTest(kind=kind):
                self.assertEqual(self.spread(kind, self.VEC)["docs/other.md"], [])

    def test_value_used_all_over_is_not_spread(self):
        """a name (type, option) that the pair rule hit by mistake occurs many times; a credential does not"""
        self.assertEqual(self.spread("pair", "AuthProviderSignupData", repeats=2)["docs/other.md"],
                         ["AuthProviderSignupData"] * 2)
        self.assertEqual(self.spread("pair", "AuthProviderSignupData", repeats=3)["docs/other.md"], [])

    def test_short_value_is_not_spread(self):
        """under 12 characters a value repeats as an ordinary word; a three-word passphrase is long enough"""
        self.assertEqual(self.spread("pair", "kettle-vio7")["docs/other.md"], [])
        self.assertEqual(self.spread("pair", "kettle-violet-7")["docs/other.md"], ["kettle-violet-7"])

    def test_file_the_rules_skipped_is_not_searched(self):
        got = self.spread("pair", self.PW, {"bin/blob.dat": f"\x00\x01 {self.PW} \x00"}, drop=("bin/blob.dat",))
        self.assertNotIn("bin/blob.dat", got)

    def run_cli(self, repo, t, name, flags):
        mp = t / f"{name}.json"
        r, _ = run_gw("sanitize", repo, t / name, mp, extra=flags)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return {rel: (t / name / rel).read_bytes() for rel in ic.files_of(repo)}

    def test_image_path_without_key_equals_plain_rules(self):
        if "docker" in " ".join(GATEWAY):
            self.skipTest("flags cannot be passed through docker_gateway.sh; the image already runs --mellum")
        extra = {
            "docs/runbook.md": f"# Access\n\n2. Log in to the dashboard with `admin` / `{self.PW}`.\n"
                               f"3. If it is down, `{self.PW}` also works on the metrics box.\n",
            "kat/aes.txt": f"Key = {self.VEC.upper()}\nPlaintext = {self.VEC.upper()}\n",
            "kat/other.txt": f"Plaintext = {self.VEC.upper()}\nCiphertext = {self.VEC.upper()[::-1]}\n",
            "bin/blob.dat": b"\x00\x01\x02 " + self.PW.encode() + b" \x00\xff",
        }
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            t = Path(t)
            repo = make_repo(t, extra)
            plain = self.run_cli(repo, t, "plain", [])
            for flags in (["--mellum"], ["--route"]):
                with self.subTest(flags=flags):
                    self.assertEqual(self.run_cli(repo, t, flags[0].strip("-"), flags), plain)
            self.assertEqual(plain["bin/blob.dat"], extra["bin/blob.dat"])
            doc = plain["docs/runbook.md"].decode()
            if self.PW not in doc.split("\n")[2]:  # the rules masked the pair: its repetition must be gone too
                self.assertNotIn(self.PW, doc)


# ---------------------------------------------------------------------------------- fail closed
class _Mock(http.server.BaseHTTPRequestHandler):
    mode = "safe"
    hits = 0

    def log_message(self, *a):
        pass

    def _send(self, code, body, headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, json.dumps({"data": [{"id": "JetBrains/Mellum2.1-12B-A2.5B-Thinking"}]}),
                   {"Content-Type": "application/json"})

    def do_POST(self):
        type(self).hits += 1
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode("utf-8", "replace")
        mode = type(self).mode
        if mode == "429":
            return self._send(429, '{"error":"rate limit"}', {"Retry-After": "1"})
        if mode == "429date":  # Retry-After may be an HTTP date (RFC 9110); it must not crash the client
            return self._send(429, '{"error":"rate limit"}', {"Retry-After": "Sat, 28 Nov 2026 16:00:00 GMT"})
        if mode == "500":
            return self._send(500, "internal error")
        if mode == "hang":
            time.sleep(30)
            return self._send(504, "")
        if mode == "empty":
            content = ""
        elif mode == "garbage":
            content = "<think>hmm</think> I am not sure."
        else:  # safe: say "not a secret" for every candidate number we can find in the prompt
            nums = sorted(set(re.findall(r"(?m)^\W*(\d{1,4})\W*[:\-.)]", body)), key=int) or ["1"]
            content = "\n".join(f"{i}: SAFE" for i in nums)
        resp = {"id": "x", "object": "chat.completion", "model": "mock",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        self._send(200, json.dumps(resp), {"Content-Type": "application/json",
                                           "x-ratelimit-remaining-requests": "100",
                                           "x-ratelimit-remaining-tokens": "100000"})


class FailClosedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if "docker" in " ".join(GATEWAY):
            raise unittest.SkipTest("mock Mellum2 runs on the host; run this class against the local gateway")
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Mock)
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.repo = make_repo(Path(cls.tmp.name))
        cls.results = {}
        cls.hits = {}

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.tmp.cleanup()

    def masked(self, mode: str, budget: str = "20") -> set:
        if mode in self.results:
            return self.results[mode]
        _Mock.mode = mode
        _Mock.hits = 0
        env = ic.offline_env(False)
        url = f"http://127.0.0.1:{ic.closed_port()}" if mode == "down" else self.url
        env.update(MELLUM_KEY="mock-key", MELLUM_URL=url, GATEWAY_BUDGET_S=budget, MELLUM_THREADS="2", MELLUM_RETRIES="2",
                   NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        mp = d / "mapping.json"
        r, dt = run_gw("sanitize", self.repo, d / "o", mp, env=env, timeout=200, extra=MELLUM_ARGS)
        self.assertEqual(r.returncode, 0, f"{mode}: {r.stderr[-1000:]}")
        vals = set(json.loads(mp.read_text(encoding="utf-8")).values())
        self.hits[mode] = _Mock.hits
        self.results[mode] = vals
        print(f"\n  mock={mode}: {_Mock.hits} Mellum2 requests, {len(vals)} values masked, {dt:.1f}s",
              file=sys.stderr)
        return vals

    def check(self, mode):
        safe = self.masked("safe")
        got = self.masked(mode)
        self.assertTrue(safe <= got, f"mock={mode} masked {len(safe - got)} fewer values than an all-safe answer")

    def test_mellum_layer_is_exercised(self):
        """Guard against vacuous tests: with the Mellum2 flag on, the mock must actually be asked."""
        self.masked("safe")
        self.assertGreater(self.hits["safe"], 0,
                           "the gateway never called the mock: fixture has no gray-zone candidates "
                           "or GATEWAY_MELLUM_ARGS is wrong; the fail-closed tests prove nothing")

    def test_down(self):
        self.check("down")

    def test_500(self):
        self.check("500")

    def test_429(self):
        self.check("429")

    def test_429_http_date(self):
        self.check("429date")

    def test_empty_answer(self):
        self.check("empty")

    def test_garbage_answer(self):
        self.check("garbage")

    def test_hang_respects_budget(self):
        t = time.time()
        safe = self.masked("safe")
        got = self.masked("hang", budget="10")
        self.assertLess(time.time() - t, 200)
        self.assertTrue(safe <= got)


if __name__ == "__main__":
    unittest.main()
