"""Crash/timeout/integrity guards from the final review: a stalled answer body is cut at the time budget, and a
UTF-16 file whose masked text no longer passes the printable test still restores to the original bytes."""
import http.server, json, subprocess, sys, tempfile, threading, time, unittest, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
import mellum  # noqa: E402

BODY = json.dumps({"choices": [{"message": {"content": "1: SAFE"}}], "usage": {}}).encode()


class Stall(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY[:10])
        self.wfile.flush()
        time.sleep(6)
        try:
            self.wfile.write(BODY[10:])
        except OSError:
            pass

    def log_message(self, *a):
        pass


class BodyDeadline(unittest.TestCase):
    def test_stalled_body_is_cut_at_deadline(self):
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stall)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/", b"{}", {"Content-Type": "application/json"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        t0 = time.monotonic()
        with opener.open(req, timeout=180) as resp:
            with self.assertRaises(TimeoutError):
                mellum.read_body(resp, t0 + 1.0)
        self.assertLess(time.monotonic() - t0, 3.0)
        srv.shutdown()


class Utf16Restore(unittest.TestCase):
    def test_masking_that_flips_the_printable_test_still_restores(self):
        text = 'password = "' + "Wt3eu8Han7zp" * 8 + '"\n#\x0c\n'
        for bom, enc in ((b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                (d / "in").mkdir()
                orig = bom + text.encode(enc)
                (d / "in" / "app.config").write_bytes(orig)
                gw = str(ROOT / "gateway" / "gateway.py")
                subprocess.run([sys.executable, gw, "sanitize", "--in", d / "in", "--out", d / "san", "--map", d / "m.json"], check=True)
                self.assertNotEqual((d / "san" / "app.config").read_bytes(), orig, enc)
                subprocess.run([sys.executable, gw, "restore", "--in", d / "san", "--out", d / "back", "--map", d / "m.json"], check=True)
                self.assertEqual((d / "back" / "app.config").read_bytes(), orig, enc)

    def test_binary_with_ff_fe_keeps_byte_view(self):
        # a binary file starting with FF FE that sanitize kept as bytes: an ASCII placeholder in it is restored
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "san").mkdir()
            (d / "san" / "blob.bin").write_bytes(b"\xff\xfe" + b"\x00" * 8 + b"<SECRET_1>" + b"\x00" * 4)
            (d / "m.json").write_text(json.dumps({"<SECRET_1>": "hunter22"}))
            gw = str(ROOT / "gateway" / "gateway.py")
            subprocess.run([sys.executable, gw, "restore", "--in", d / "san", "--out", d / "back", "--map", d / "m.json"], check=True)
            self.assertEqual((d / "back" / "blob.bin").read_bytes(), b"\xff\xfe" + b"\x00" * 8 + b"hunter22" + b"\x00" * 4)


if __name__ == "__main__":
    unittest.main()
