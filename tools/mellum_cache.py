"""Dev-only caching proxy in front of Mellum2, started by tools/mellum_score.sh. Never part of the image.

    python3 tools/mellum_cache.py --cache results/mellum_cache --usage LOG --port-file FILE [--upstream URL]
        [--token-cap N]

The gateway is pointed at it with MELLUM_URL. An identical chat request (same body) is answered from
disk and costs no tokens. Only complete answers are cached: HTTP 200, non-empty content, not cut off.
Every request answered by Mellum2 appends its token usage to --usage; cache hits append {"cached": true}.
The Authorization header is forwarded and never stored or logged.

--token-cap N is a hard limit for the whole run (all parallel jobs go through this one proxy). Before a
request is forwarded, its worst case (prompt estimate + its max_tokens) is reserved; a request that could
push spent + reserved past N is not forwarded. The proxy then drops the connection without an answer, the
gateway counts that as "Mellum2 unreachable", opens its circuit and keeps the rules' decision for the
rest. Each refusal appends {"capped": true} to --usage. So the run never spends more than N, and stops a
little earlier (by up to one request's worst case).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEFAULT_UPSTREAM = "https://tum-hackathon-api.labs.jb.gg"
PASS_REQUEST = ("authorization", "content-type", "accept", "user-agent")


def cache_key(path: str, body: bytes) -> str:
    try:
        body = json.dumps(json.loads(body), sort_keys=True).encode()
    except ValueError:
        pass
    return hashlib.sha256(path.encode() + b"\0" + body).hexdigest()


def cacheable(payload: bytes) -> bool:
    try:
        choices = json.loads(payload)["choices"]
        return bool(choices) and all(
            c.get("finish_reason") != "length" and (c["message"].get("content") or "").strip() for c in choices)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


class Proxy(BaseHTTPRequestHandler):
    upstream: str
    cache: Path
    usage: Path
    lock = threading.Lock()
    cap = 0            # --token-cap; 0 = no cap
    spent = 0          # tokens Mellum2 reported for this run
    reserved = 0       # worst case of the requests in flight

    def log_message(self, *args):  # no request logging
        pass

    def record(self, entry: dict):
        with self.lock, open(self.usage, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def reply(self, status: int, headers, payload: bytes):
        try:
            self.send_response(status)
            for k, v in headers:
                if "x-ratelimit" in k.lower() or k.lower() in ("content-type", "retry-after"):
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the gateway gave up; the answer is already cached and counted

    def do_GET(self):
        self.forward(None)

    def do_POST(self):
        self.forward(self.rfile.read(int(self.headers.get("Content-Length") or 0)))

    def forward(self, body: bytes | None):
        entry = None
        if body is not None and self.path.endswith("/chat/completions"):
            try:
                streaming = bool(json.loads(body).get("stream"))
            except (ValueError, AttributeError):
                streaming = False
            if not streaming:
                entry = self.cache / (cache_key(self.path, body) + ".json")
                if entry.exists():
                    self.record({"cached": True})
                    return self.reply(200, [("Content-Type", "application/json")], entry.read_bytes())
        reserve = 0
        if Proxy.cap and body is not None:
            try:
                max_t = int(json.loads(body).get("max_tokens") or 8000)
            except (ValueError, AttributeError, TypeError):
                max_t = 8000
            reserve = len(body) + max_t  # a token is at least one byte, so this never under-counts the prompt
            with Proxy.lock:
                if Proxy.spent + Proxy.reserved + reserve > Proxy.cap:
                    with open(self.usage, "a") as f:
                        f.write(json.dumps({"capped": True}) + "\n")
                    self.close_connection = True  # no answer at all: the gateway's circuit opens, rules decide
                    return
                Proxy.reserved += reserve
        try:
            return self.forward_upstream(body, entry)
        finally:
            if reserve:
                with Proxy.lock:
                    Proxy.reserved -= reserve

    def forward_upstream(self, body: bytes | None, entry):
        headers = {k: v for k, v in self.headers.items() if k.lower() in PASS_REQUEST}
        req = urllib.request.Request(self.upstream + self.path, data=body, headers=headers, method=self.command)
        try:
            # Longer than the gateway's own budget: tokens are spent even if the gateway stops waiting.
            with urllib.request.urlopen(req, timeout=280) as r:
                status, rheaders, payload = r.status, r.headers.items(), r.read()
        except urllib.error.HTTPError as e:
            return self.reply(e.code, e.headers.items(), e.read())
        except (urllib.error.URLError, OSError):
            return self.reply(502, [], b'{"error": "cache proxy: upstream unreachable"}')
        if body is not None:
            try:
                u = json.loads(payload).get("usage") or {}
                self.record({"prompt_tokens": u.get("prompt_tokens", 0),
                             "completion_tokens": u.get("completion_tokens", 0)})
                used = int(u.get("prompt_tokens", 0) or 0) + int(u.get("completion_tokens", 0) or 0)
            except (ValueError, AttributeError, TypeError):
                self.record({"prompt_tokens": 0, "completion_tokens": 0, "unknown_usage": True})
                used = len(body) + 8000 if status == 200 else 0  # unknown: count the worst case
            with Proxy.lock:
                Proxy.spent += used
        if entry is not None and status == 200 and cacheable(payload):
            tmp = entry.with_suffix(f".{threading.get_ident()}.tmp")
            tmp.write_bytes(payload)
            os.replace(tmp, entry)
        self.reply(status, rheaders, payload)


class Server(ThreadingHTTPServer):
    daemon_threads = False  # on shutdown, wait for requests in flight so their tokens are counted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--usage", required=True, type=Path)
    ap.add_argument("--port-file", required=True, type=Path)
    ap.add_argument("--upstream", default=DEFAULT_UPSTREAM)
    ap.add_argument("--token-cap", type=int, default=0, help="hard token limit for this run (0 = none)")
    a = ap.parse_args()
    Proxy.cap = max(0, a.token_cap)
    a.cache.mkdir(parents=True, exist_ok=True)
    Proxy.upstream, Proxy.cache, Proxy.usage = a.upstream.rstrip("/"), a.cache, a.usage
    server = Server(("127.0.0.1", 0), Proxy)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    a.port_file.write_text(str(server.server_address[1]))
    server.serve_forever()
    server.server_close()


if __name__ == "__main__":
    main()
