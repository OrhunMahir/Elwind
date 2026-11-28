"""Elwind Proof tab backend: live masking of pasted code, who decided each value, the measured scores. Offline.

    python3 demo/elwind_view.py --fake       # the presenter page: Live demo + Proof tabs, one server (use this)
    python3 demo/pitch_panel.py              # the Proof tab alone, http://127.0.0.1:8790
    python3 demo/pitch_panel.py --port 8791 --no-browser

Offline by construction: the Proof path never calls Mellum2 and never spends a token. Every gateway child it starts
gets an environment without MELLUM_KEY, MELLUM_URL, VG_MELLUM and CONTEXT_MELLUM (`child_env()`), and runs the
gateway the way the submitted image runs without a key or network (`gateway/gateway.py --route sanitize`: router +
propagation, rules decide). Run on its own (`main()`), this process also drops those variables from its own
environment. Imported by `elwind_view.py`, it leaves the environment alone: the live demo in the same process needs
the key, and the Proof path does not read it.

The gray zone (candidates the router would send to Mellum2 online) is shown, with a token estimate; offline their
verdict is the rules' decision, the same fallback the gateway uses when Mellum2 gives no answer.
Scores come from demo/pitch_scores.json (measured numbers, each with its source); edit that file, not the page.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
PAGE = Path(__file__).with_name("elwind_view.html")  # one page for both tabs; served here with the Proof tab only
SCORES = Path(__file__).with_name("pitch_scores.json")
SAMPLE = ROOT / "demo" / "sample_app" / "app" / "config.py"
SCRUB = ("MELLUM_KEY", "MELLUM_URL", "VG_MELLUM", "CONTEXT_MELLUM")
TOKENS_PER_ITEM = 260  # measured completion tokens per asked value (real run, sample 5 seed 1)
MAX_INPUT = 200_000
PH_RE = re.compile(r"<SECRET_\d+>")

sys.path.insert(0, str(GW_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules  # noqa: E402  gateway/rules.py
import router  # noqa: E402  gateway/router.py
from elwind_view import category  # noqa: E402  same category labels as the live view (one direction only)

_lock = threading.Lock()


def scrub_own_env():
    for k in SCRUB:  # standalone: no key in this process or any child, the gateway cannot reach Mellum2 from here
        os.environ.pop(k, None)


def child_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in SCRUB}
    env["NO_PROXY"] = env["no_proxy"] = "*"
    return env


def safe_name(name: str) -> str:
    name = (name or "").replace("\\", "/").strip("/ ")
    parts = [p for p in name.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)[:120] or "snippet.py"


def peek(v: str) -> str:
    """a projector is a leak too: only the first characters, the same rule as the vault"""
    return v[:1] + "•••" if len(v) <= 6 else v[:4] + "••••"


def line_of(text: str, i: int) -> int:
    return text.count("\n", 0, i) + 1


def walk_spans(text: str, masked: str, mapping: dict) -> list:
    """spans of the original that became placeholders, by walking both texts in step"""
    spans, i, j = [], 0, 0
    for m in PH_RE.finditer(masked):
        ph = m.group(0)
        if ph not in mapping:
            continue
        i += m.start() - j
        val = mapping[ph]
        if text[i:i + len(val)] != val:  # a placeholder-shaped text that was in the input already
            i += len(ph) - len(val)
            j = m.end()
            continue
        ls = text.rfind("\n", 0, i) + 1
        le = text.find("\n", i)
        line = text[ls: le if le >= 0 else len(text)]
        spans.append({"start": i, "end": i + len(val), "ph": ph, "cat": category(val, line), "line": line_of(text, i)})
        i += len(val)
        j = m.end()
    return spans


def decisions(files: dict, rel: str, spans: list, verdicts: dict | None = None) -> list:
    """one row per value the rules looked at in `rel`, plus values masked only because they occur elsewhere.

    verdicts: {(start, end): {"answer": SECRET|SAFE|UNSURE|none|not_asked, "masked": bool|None}} from a live
    Mellum2 run (MELLUM_VERDICTS_OUT); None = offline, the rules' decision stands for the gray zone."""
    text = files[rel]
    with _lock:  # rules keep module-level caches; one detection at a time
        cands, _ = rules.detect(files)
    by_span: dict = {}
    for c in cands.get(rel, []):
        route = router.route(c, rules.MASK)
        r = by_span.setdefault((c.start, c.end), {"kinds": [], "score": -1.0, "route": "drop", "rule_masks": False})
        if c.kind not in r["kinds"]:
            r["kinds"].append(c.kind)
        r["score"] = max(r["score"], round(c.score, 2))
        r["rule_masks"] |= c.score >= rules.MASK
        # one span, several rules: the strongest route wins (mask > ask > drop), like the gateway's merged spans
        if ("mask", "ask", "drop").index(route) < ("mask", "ask", "drop").index(r["route"]):
            r["route"] = route
    ph_at = {(s["start"], s["end"]): s for s in spans}
    rows = []
    for (s, e), r in by_span.items():
        sp = ph_at.get((s, e)) or next((x for x in spans if x["start"] <= s and e <= x["end"]), None)
        # a row that only overlaps a masked value would show other characters of it: show no characters
        inside = (s, e) not in ph_at and any(x["start"] < e and s < x["end"] for x in spans)
        row = {"line": line_of(text, s), "start": s, "end": e, "kinds": r["kinds"], "score": r["score"],
               "route": r["route"], "ph": sp["ph"] if sp else None, "cat": sp["cat"] if sp else None,
               "preview": "••••" if inside else peek(text[s:e])}
        if r["route"] == "ask":
            v = (verdicts or {}).get((s, e))
            if verdicts is None:
                row["decided"] = "offline"  # router offline: the rules' decision stands
            elif v is None:
                row["decided"] = "not_asked"
            else:
                row["decided"] = v.get("answer") or "none"
            row["rule_masks"] = r["rule_masks"]
        rows.append(row)
    covered = [(r["start"], r["end"]) for r in rows]
    first_line: dict = {}
    for r in sorted(rows, key=lambda x: x["start"]):
        if r["ph"]:
            first_line.setdefault(r["ph"], r["line"])
    for sp in spans:  # masked, but no rule hit here: the same value was found elsewhere (propagation)
        if not any(s <= sp["start"] and sp["end"] <= e for s, e in covered):
            rows.append({"line": sp["line"], "start": sp["start"], "end": sp["end"], "kinds": [], "score": None,
                         "route": "same", "ph": sp["ph"], "cat": sp["cat"], "same_as": first_line.get(sp["ph"]),
                         "preview": peek(text[sp["start"]:sp["end"]])})
    return sorted(rows, key=lambda x: x["start"])


def summary(rel: str, text: str, masked: str, mapping: dict, files: dict, ms: int, verdicts=None,
            source: str = "offline") -> dict:
    """everything the Proof tab draws for one file, from one gateway run"""
    spans = walk_spans(text, masked, mapping)
    rows = decisions(files, rel, spans, verdicts)
    gray = [{"start": r["start"], "end": r["end"], "kind": r["kinds"][0], "masked": bool(r["ph"])}
            for r in rows if r["route"] == "ask"]
    routed = {k: sum(1 for r in rows if r["route"] == k) for k in ("mask", "ask", "drop", "same")}
    used = {s["ph"] for s in spans}
    file_map = {ph: mapping[ph] for ph in used}
    leaked = sorted({v for v in file_map.values() if len(v) >= 4 and v in masked})
    by_cat: dict = {}
    for s in spans:
        by_cat[s["cat"]] = by_cat.get(s["cat"], 0) + 1
    return {"file": rel, "original": text, "masked": masked, "spans": spans, "gray": gray, "routed": routed,
            "decisions": rows, "placeholders": len(used), "by_cat": by_cat, "leaked": len(leaked),
            "mellum_items": len(gray), "mellum_tokens_est": len(gray) * TOKENS_PER_ITEM,
            "roundtrip_ok": restore_ok(masked, file_map, text), "ms": ms, "source": source,
            "mask_threshold": rules.MASK}


def mask(text: str, filename: str) -> dict:
    """run the real gateway sanitize (offline) on a one-file repo; annotate with who decided each value"""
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
    ms = round((time.monotonic() - t0) * 1000)
    return summary(rel, text, masked, mapping, {rel: text}, ms)


def restore_ok(masked: str, mapping: dict, original: str) -> bool:
    out = PH_RE.sub(lambda m: mapping.get(m.group(0), m.group(0)), masked)
    return out == original


_sample_cache: dict = {}


def sample_proof() -> dict:
    """the Proof tab before any live run: the sample file, masked offline (cached while the file is unchanged)"""
    key = SAMPLE.stat().st_mtime
    if _sample_cache.get("key") != key:
        out = mask(SAMPLE.read_text(), "app/config.py")
        out["project"] = "billing-service"
        _sample_cache.update(key=key, out=out)
    return _sample_cache["out"]


def get_route(path: str):
    """GET routes of the Proof tab: (status, body, content type) or None"""
    if path == "/api/scores":
        return 200, SCORES.read_bytes(), "application/json"
    if path == "/api/sample":
        return 200, json.dumps({"file": "app/config.py", "text": SAMPLE.read_text()}).encode(), "application/json"
    if path == "/api/proof":
        return 200, json.dumps(sample_proof()).encode(), "application/json"
    return None


def post_mask(raw: bytes, length: int):
    if length > MAX_INPUT * 4:
        return 413, b'{"error": "input too large"}', "application/json"
    try:
        body = json.loads(raw or b"{}")
        text = str(body.get("text", ""))
        if len(text) > MAX_INPUT:  # cutting it would drop secrets silently and still say "0 real values"
            return 413, json.dumps({"error": f"input too large: {len(text):,} characters, the limit is "
                                             f"{MAX_INPUT:,}"}).encode(), "application/json"
        return 200, json.dumps(mask(text, str(body.get("file", "snippet.py")))).encode(), "application/json"
    except Exception as e:  # noqa: BLE001  shown on the page
        return 500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), "application/json"


def page(proof_only: bool, default_task: str = "") -> bytes:
    html = PAGE.read_text().replace("__DEFAULT_TASK__", json.dumps(default_task))
    return html.replace("__PROOF_ONLY__", "true" if proof_only else "false").encode()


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
                return self._send(200, page(True), "text/html; charset=utf-8")
            if self.path == "/api/info":
                scores = json.loads(SCORES.read_text())
                return self._send(200, json.dumps({"mode": "offline (Proof tab only)", "live": False,
                                                   "proof_only": True, "rules": scores.get("version", ""),
                                                   "project": "billing-service", "reveal": False}).encode())
            r = get_route(self.path)
            if r:
                return self._send(*r)
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if not self._local():
                return self._send(403, b'{"error": "forbidden"}')
            if self.path != "/api/mask":
                return self._send(404, b"not found", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            self._send(*post_mask(self.rfile.read(min(n, MAX_INPUT * 4 + 1)) if n <= MAX_INPUT * 4 else b"", n))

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
    print(f"Elwind Proof tab on {url}  (offline: rules decide, Mellum2 is never called)", flush=True)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    scrub_own_env()
    serve(a.port, not a.no_browser)


if __name__ == "__main__":
    main()
