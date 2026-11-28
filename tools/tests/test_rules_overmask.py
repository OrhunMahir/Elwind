"""Forms that look like credential carriers but are not: they must stay unmasked, their real twins stay masked.

    python3 tools/tests/test_rules_overmask.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402


def masked(rel: str, text: str) -> list[str]:
    cands, _ = rules.detect({rel: text})
    return sorted({text[c.start:c.end] for c in cands.get(rel, []) if c.score >= rules.MASK})


RAND = "v5OxcEgxPUfa701NpxnScCmlRkbwSGBiTWobHkIWZEB+AlRTHaVoZg/D8l6YzR7VdQ"
TOKEN = "q7Lw2ZrX9bN4tVc8YpHs3KdF6mJg1RaE"
cases = [
    # XML elements, setters and put(k, v) under a key that names no credential
    ("xml element, neutral key", "conf/key.xml", f"<Modulus>{RAND}</Modulus>\n", [], [RAND]),
    ("setter, neutral key", "src/App.java", f'builder.setFrame("{RAND}");\n', [], [RAND]),
    ("xml element, credential key", "conf/app.xml", f"<apiToken>{TOKEN}</apiToken>\n", [TOKEN], []),
    # -u / --user
    ("-u with a URL", "run.sh", "bench -t test-id -u http://localhost:3001 -n benchmarks\n", [], ["//localhost:3001"]),
    ("--user with an RBAC principal", "kube/scheduler.yml", "    --user=system:kube-scheduler \\\n", [], ["kube-scheduler"]),
    ("-u with a test password", "test/data1", "http://host/path -u testuser:testpass --ntlm\n", [], ["testpass"]),
    ("-u with a real pair", "deploy.sh", f"curl -u deploy:{TOKEN} https://artifacts.example.org/upload\n", [TOKEN], []),
    # escaped literals
    ("escaped URL without credentials", "data/items.json",
     '{"address": "magnet:?xt=urn:btih:4a6be139e640db770dbe266471e5cc81357c205e\\u0026tr=http://tr.example.org:8070/announce'
     '\\u0026tr=udp://p4p.example.org:1337\\u0026tr=udp://tracker.example.org:1337/announce\\u0026tr=udp://x.example.org:80"}\n',
     [], None),
    ("escaped text in another script", "res/app.rrc",
     'APP_DESCRIPTION="Google\\u30a2\\u30ab\\u30a6\\u30f3\\u30c8\\u306e2\\u6bb5\\u968e\\u8a8d\\u8a3c\\u30d7\\u30ed\\u30bb\\u30b9"\n', [], None),
    ("escaped secret under a credential key", "conf/app.json", '{"password": "Zk4\\u0021mQ9\\u0040wT2\\u0023xL7"}\n',
     ["Zk4\\u0021mQ9\\u0040wT2\\u0023xL7"], []),
]
bad = 0
for name, rel, text, want, never in cases:
    got = masked(rel, text)
    ok = all(w in got for w in want) and (got == [] if never is None else not any(n in g for n in never for g in got))
    bad += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"masked {got}")
sys.exit(1 if bad else 0)
