"""Elwind pitch panel: live masking of pasted text/code plus the score table, fully offline.

    python3 demo/pitch_panel.py              # http://127.0.0.1:8790
    python3 demo/pitch_panel.py --port 8791 --no-browser

Complements demo/elwind_view.py (the agent flow, X-ray, Touch ID reveal); this page does not replace it.

Offline by construction: Mellum2 is never called and no token is spent. The panel drops MELLUM_KEY,
MELLUM_URL and VG_MELLUM from its own environment at start, never reads .env, and runs the gateway the way the
submitted image runs without a key or network (`gateway/gateway.py --route sanitize`: router + propagation, rules
decide). The masked output on the right is therefore what the image produces offline. The gray zone (candidates the
router would send to Mellum2 online) is only *shown*, with a token estimate; their offline verdict is the
rules' decision, the same fallback the gateway uses when Mellum2 gives no answer.

Scores come from demo/pitch_scores.json (measured numbers, each with its source); edit that file, not the page.
Standard library only.
"""
from __future__ import annotations

import argparse
import re
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GW_DIR = ROOT / "gateway"
GW = GW_DIR / "gateway.py"
PAGE = Path(__file__).with_name("pitch_panel.html")
SCORES = Path(__file__).with_name("pitch_scores.json")
SAMPLE = ROOT / "demo" / "sample_app" / "app" / "config.py"
SCRUB = ("MELLUM_KEY", "MELLUM_URL", "VG_MELLUM", "CONTEXT_MELLUM")
TOKENS_PER_ITEM = 260  # measured completion tokens per asked value (real run, sample 5 seed 1)
MAX_INPUT = 200_000

for k in SCRUB:  # no key in this process or any child: the gateway cannot reach Mellum2 from here
    os.environ.pop(k, None)

sys.path.insert(0, str(GW_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402  gateway/rules.py
import router  # noqa: E402  gateway/router.py
from elwind_view import category  # noqa: E402  same category labels as the live view

_lock = threading.Lock()


def child_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in SCRUB}
    env["NO_PROXY"] = env["no_proxy"] = "*"
    return env


def safe_name(name: str) -> str:
    name = (name or "").replace("\\", "/").strip("/ ")
    parts = [p for p in name.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)[:120] or "snippet.py"


def mask(text: str, filename: str) -> dict:
    """run the real gateway sanitize on a one-file repo; annotate with the router's view of each candidate"""
    rel = safe_name(filename)
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="elwind-panel-") as tmp:
        src, dst, mp = Path(tmp) / "in", Path(tmp) / "out", Path(tmp) / "mapping.json"
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_bytes(text.encode("utf-8", "surrogateescape"))
        r = subprocess.run([sys.executable, str(GW), "--route", "sanitize", "--in", str(src), "--out", str(dst),
                            "--map", str(mp)], env=child_env(), capture_output=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[-400:])
        masked = (dst / rel).read_bytes().decode("utf-8", "surrogateescape")
        mapping = json.loads(mp.read_text(encoding="utf-8"))
    t_gw = time.monotonic() - t0

    with _lock:  # rules keep module-level caches; one detection at a time
        cands, _ = rules.detect({rel: text})
    routed = {"mask": 0, "ask": 0, "drop": 0}
    gray = []
    for c in cands.get(rel, []):
        route = router.route(c, rules.MASK)
        routed[route] += 1
        if route == "ask":
            gray.append({"start": c.start, "end": c.end, "kind": c.kind, "masked": c.score >= rules.MASK})

    # spans of the original that became placeholders, by walking both texts in step
    spans, i, j = [], 0, 0
    ph_re = re.compile(r"<SECRET_\d+>")
    for m in ph_re.finditer(masked):
        ph = m.group(0)
        if ph not in mapping:
            continue
        lit = masked[j:m.start()]
        i += len(lit)
        val = mapping[ph]
        line = text[text.rfind("\n", 0, i) + 1: text.find("\n", i) if text.find("\n", i) >= 0 else len(text)]
        spans.append({"start": i, "end": i + len(val), "ph": ph, "cat": category(val, line)})
        i += len(val)
        j = m.end()
    leaked = sorted({v for v in mapping.values() if len(v) >= 4 and v in masked})
    by_cat: dict = {}
    for s in spans:
        by_cat[s["cat"]] = by_cat.get(s["cat"], 0) + 1
    return {"file": rel, "original": text, "masked": masked, "spans": spans, "gray": gray, "routed": routed,
            "placeholders": len(mapping), "by_cat": by_cat, "leaked": len(leaked),
            "mellum_items": len(gray), "mellum_tokens_est": len(gray) * TOKENS_PER_ITEM,
            "roundtrip_ok": restore_ok(masked, mapping, text), "ms": round(t_gw * 1000)}


def restore_ok(masked: str, mapping: dict, original: str) -> bool:
    out = masked
    for ph in sorted(mapping, key=lambda p: -len(p)):
        out = out.replace(ph, mapping[ph])
    return out == original


def serve(port: int, open_browser: bool):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _local(self) -> bool:
            p = self.server.server_address[1]
            host = self.headers.get("Host", "")
            if host not in (f"127.0.0.1:{p}", f"localhost:{p}"):
                return False
            origin = self.headers.get("Origin")
            return origin is None or origin == f"http://{host}"

        def do_GET(self):
            if not self._local():
                return self._send(403, b"forbidden", "text/plain")
            if self.path in ("/", "/index.html"):
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/scores":
                return self._send(200, SCORES.read_bytes())
            if self.path == "/api/sample":
                return self._send(200, json.dumps({"file": "app/config.py", "text": SAMPLE.read_text()}).encode())
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if not self._local():
                return self._send(403, b'{"error": "forbidden"}')
            if self.path != "/api/mask":
                return self._send(404, b"not found", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_INPUT * 4:
                return self._send(413, b'{"error": "input too large"}')
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
                text = str(body.get("text", ""))[:MAX_INPUT]
                out = mask(text, str(body.get("file", "snippet.py")))
                self._send(200, json.dumps(out).encode())
            except Exception as e:  # noqa: BLE001  shown on the page
                self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode())

    srv = None
    for p in range(port, port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), H)
            break
        except OSError:
            print(f"port {p} is busy, trying {p + 1}", flush=True)
    if srv is None:
        sys.exit(f"no free port in {port}-{port + 19}")
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    print(f"Elwind pitch panel on {url}  (offline: rules decide, Mellum2 is never called)", flush=True)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    serve(a.port, not a.no_browser)


if __name__ == "__main__":
    main()
