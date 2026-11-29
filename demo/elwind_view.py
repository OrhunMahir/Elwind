"""Elwind presenter page: one window, two tabs (Live demo and Proof), one server.

    python3 demo/elwind_view.py                 # http://127.0.0.1:8765, demo/sample_app, LLM = Mellum2 (MELLUM_KEY)
    python3 demo/elwind_view.py --fake          # rehearsal: a local stand-in LLM, no key, no tokens
    python3 demo/elwind_view.py --fake --scenario firebase   # start on the real-life example (Firebase keys)
    python3 demo/elwind_view.py --project DIR --edit path/in/project

Live demo: seven steps, from the task to the re-read, in an IDE layout (editor, vault, agent), then a closing card
("But Elwind remembers.", key 3 or Next after the re-read). The counter is
measured, not claimed: every real value from the mapping is searched in the request text that left the machine.
The real project is never modified; the agent works on a temporary copy.
Proof: who decided each value of the last run, and the measured scores (backend in demo/pitch_panel.py). The Proof
path never calls Mellum2 and starts its gateway children without the key.
Standard library only. Settings come from the environment (MELLUM_KEY; Mellum2 is the only model) or the repo .env.
"""
from __future__ import annotations

import argparse
import atexit
import signal
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import firebase_example as fb  # real-life scenario: Flutter app with Firebase keys (invented values, shown masked)

ROOT = Path(__file__).resolve().parent.parent
GW = ROOT / "gateway" / "gateway.py"
PH = re.compile(r"<SECRET_\d+>")
SKIP = {".git", ".idea", ".venv", "venv", "node_modules", "__pycache__"}
PROMPT_FILE = ".elwind-prompt.md"
DEFAULT_TASK = 'Set the db password to "Zt8kq2Lmv0pQ" and raise TIMEOUT in app/config.py to 30'
SYS_MSG = ("You are a coding assistant. Placeholders like <SECRET_1> stand for values you are not allowed to see; "
           "keep them exactly as written.")


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            m = re.match(r"\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)", line)
            if m and m.group(1) not in os.environ:
                os.environ[m.group(1)] = m.group(2).strip().strip("'\"")
    if not os.environ.get("SSL_CERT_FILE") and Path("/etc/ssl/cert.pem").exists():
        os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"


def category(value: str, line: str) -> str:
    v = value
    if re.search(r"://[^\s:/@]*:" + re.escape(v) + "@", line) or re.search(r"(?i)pass|pwd", line.split(v)[0][-30:]):
        return "password"
    if re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", v):
        return "internal IP"
    if re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.-]+", v):
        return "personal data"
    if re.fullmatch(r"\+?[\d ()/-]{8,}", v) or re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+)+", v):
        return "personal data"
    if re.search(r"(?i)^(sk|pk|rk|ghp|gho|xox[abp]|AKIA|AIza|glpat)[_-]?", v) or re.search(
            r"(?i)(key|token|secret|auth)\w*\s*[:=]", line.split(v)[0][-40:]):
        return "API key / token"
    if re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d+)?", v, re.I):
        return "internal host"
    return "secret"


def segments(orig_line: str, san_line: str, mapping: dict, cats: dict) -> tuple[list, list]:
    """split a line pair into plain text and secret spans for both columns"""
    left, right = [], []
    pos = 0
    for m in PH.finditer(san_line):
        if m.group(0) not in mapping:
            continue  # placeholder-shaped text the user typed: plain text, not a protected value
        before = san_line[pos:m.start()]
        val = mapping[m.group(0)]
        cat = cats.setdefault(m.group(0), category(val, orig_line))
        left += [{"t": before}, {"t": val, "ph": m.group(0), "cat": cat}]
        right += [{"t": before}, {"t": m.group(0), "ph": m.group(0), "cat": cat}]
        pos = m.end()
    left.append({"t": san_line[pos:]})
    right.append({"t": san_line[pos:]})
    return left, right


def chat(messages, fake: bool) -> tuple[str, int]:
    """the answer and the tokens it cost (0 in rehearsal)"""
    if fake:
        return fake_llm(messages[-1]["content"]), 0
    # Mellum2 only (challenge rule): no switch to another model or endpoint, MELLUM_URL is the proxy/test hook
    url = os.environ.get("MELLUM_URL", "https://tum-hackathon-api.labs.jb.gg")
    key = os.environ.get("MELLUM_KEY", "")
    model = "JetBrains/Mellum2.1-12B-A2.5B-Thinking"
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 8000}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    data = json.loads(urllib.request.urlopen(req, timeout=240).read())
    tokens = int((data.get("usage") or {}).get("total_tokens") or 0)
    return data["choices"][0]["message"].get("content") or "", tokens


def fake_llm(user: str) -> str:
    """rehearsal stand-in: does what the task asks on the masked file, using only what it was sent"""
    m = re.search(r"```[\w+-]*\n(.*?)```", user, re.S)
    code = m.group(1) if m else ""
    task = user.rsplit("Task:", 1)[-1]
    if re.search(r"(?i)timeout", task):
        n = re.search(r"(?i)timeout\D{0,20}(\d+)", task)
        code = re.sub(r"(?m)^(TIMEOUT\s*=\s*)\d+", lambda x: x.group(1) + (n.group(1) if n else "30"), code)
    new_pw = PH.search(task)
    if new_pw and re.search(r"(?i)password", task):
        code = re.sub(r"(://[^:\s/]+:)(<SECRET_\d+>)(@)", lambda x: x.group(1) + new_pw.group(0) + x.group(3), code,
                      count=1)
    if re.search(r"(?i)\bweb\b", task) and "FirebaseOptions android" in code:
        code = add_web(code)
        return f"Done. Placeholders kept as they are.\n```dart\n{code}```"
    return f"Done. Placeholders kept as they are.\n```python\n{code}```"


def add_web(code: str) -> str:
    """rehearsal edit for the Firebase scenario: a web block that reuses the Android key as its placeholder"""
    m = re.search(r"(?ms)^  static const FirebaseOptions android = FirebaseOptions\((.*?)^  \);\n", code)
    if not m:
        return code
    key = re.search(r"apiKey: '([^']*)'", m.group(1))
    proj = re.search(r"projectId: '([^']*)'", m.group(1))
    sender = re.search(r"messagingSenderId: '([^']*)'", m.group(1))
    p = proj.group(1) if proj else "app"
    web = ("\n  static const FirebaseOptions web = FirebaseOptions(\n"
           f"    apiKey: '{key.group(1) if key else ''}',\n"
           f"    appId: '1:{sender.group(1) if sender else '0'}:web:0d4e7a91c3f2b85e5d1a27',\n"
           f"    messagingSenderId: '{sender.group(1) if sender else '0'}',\n"
           f"    projectId: '{p}',\n"
           f"    authDomain: '{p}.firebaseapp.com',\n"
           f"    storageBucket: '{p}.firebasestorage.app',\n"
           "  );\n")
    code = code[:m.end()] + web + code[m.end():]
    return re.sub(r"(?s)(if \(kIsWeb\) \{\n)\s*throw UnsupportedError\(.*?\);\n", r"\1      return web;\n", code, count=1)


SCENARIOS = {  # name -> (label on the page, task); the project and file are set in Demo.switch
    "sample": ("Sample: billing service", DEFAULT_TASK),
    "firebase": ("Real life: Firebase keys", fb.TASK),
}
FB_ROOT: Path | None = None  # the generated Firebase project (temp dir, removed at exit)


def firebase_root() -> Path:
    global FB_ROOT
    if FB_ROOT is None:
        FB_ROOT = fb.build()
        atexit.register(fb.cleanup, FB_ROOT)
    return FB_ROOT


class Demo:
    def __init__(self, project: Path, edit: str, fake: bool):
        self.project, self.edit, self.fake = project, edit, fake
        self.scenario, self.task = "custom", DEFAULT_TASK
        self.home = (project, edit)  # what --project/--edit gave: the "sample" scenario
        self.lock = threading.Lock()
        self.plock = threading.Lock()  # Proof tab: its own lock, so it answers while a run waits on the LLM
        self.vault: dict = {}  # placeholder -> value of the last run, in memory only (hold-to-reveal)
        self.vault2: dict = {}  # the same for turn 2 (re-read): a fresh mapping, other numbers
        self.last = None  # (work dir, restored project, sanitizer flag, real values) of the last run, for re-read
        self.proof_src = None  # inputs of the last run for the Proof tab (computed when the tab asks)
        self.proof_cache = None

    def child_env(self) -> dict:
        """rehearsal: the gateway children get no key either, so nothing can reach Mellum2 (VG_MELLUM=1 included)"""
        if not self.fake:
            return dict(os.environ)
        return {k: v for k, v in os.environ.items() if k not in ("MELLUM_KEY", "MELLUM_URL", "VG_MELLUM",
                                                                  "CONTEXT_MELLUM")}

    def original(self) -> str:
        return (self.project / self.edit).read_text(errors="replace")

    def mode(self):
        if self.fake:
            return "rehearsal (local stand-in LLM, nothing leaves the laptop)"
        return "live: Mellum2" + ("" if os.environ.get("MELLUM_KEY") else " (no key set!)")

    def switch(self, name: str) -> bool:
        """pick the project the Live demo shows; refused while a run holds the lock"""
        if name not in SCENARIOS or not self.lock.acquire(blocking=False):
            return False
        try:
            if name == "firebase":
                self.project, self.edit = firebase_root(), fb.EDIT
            else:
                self.project, self.edit = self.home
            self.scenario, self.task = name, SCENARIOS[name][1]
            if self.last:
                shutil.rmtree(self.last[0], ignore_errors=True)
            self.last, self.vault, self.vault2 = None, {}, {}
            with self.plock:
                self.proof_src, self.proof_cache = None, None
            return True
        finally:
            self.lock.release()

    def run(self, task: str, code: str | None = None, name: str | None = None) -> dict:
        with self.lock:
            return self._run(task, code, name)

    def _run(self, task: str, code: str | None = None, name: str | None = None) -> dict:
        work = Path(tempfile.mkdtemp(prefix="elwind-view-"))
        try:
            return self._turn(task, work, code, name)
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)  # a failed gateway/restore leaves no copy with real values
            raise

    def _turn(self, task: str, work: Path, typed: str | None = None, name: str | None = None) -> dict:
        t0 = time.monotonic()
        rel = name or self.edit  # the file the agent may rewrite in this run: the scenario's, or one the page named
        raw, shadow, mp, rest = work / "raw", work / "shadow", work / "mapping.json", work / "restored"
        shutil.copytree(self.project, raw, ignore=shutil.ignore_patterns(*SKIP))
        if typed is not None:  # the editor on the page: exactly what is typed there is scanned, sent and restored
            (raw / rel).parent.mkdir(parents=True, exist_ok=True)
            (raw / rel).write_bytes(typed.encode("utf-8", "surrogateescape"))
        (raw / PROMPT_FILE).write_text(task + "\n")  # the typed message shares placeholders with the code
        flag = "--route" if self.fake or os.environ.get("VG_OFFLINE") == "1" else "--mellum"
        env, vfile = self.child_env(), work / "verdicts.json"
        if flag == "--mellum":
            env["MELLUM_VERDICTS_OUT"] = str(vfile)  # who decided what, offsets only: for the Proof tab
        r = subprocess.run([sys.executable, str(GW), flag, "sanitize", "--in", str(raw), "--out", str(shadow),
                            "--map", str(mp)], check=True, capture_output=True, env=env)
        t_san = time.monotonic() - t0
        m_tok = re.search(r"\[elwind\] mellum: .*?(\d+) tokens", r.stderr.decode(errors="replace"))
        mellum_tokens = int(m_tok.group(1)) if m_tok else 0
        mapping = json.loads(mp.read_text())
        self.vault, self.vault2 = dict(mapping), {}
        cats: dict = {}
        files = []
        for rel in [rel]:  # exactly the file(s) that go into the request
            p = raw / rel
            o_lines = p.read_text(errors="replace").split("\n")
            s_lines = (shadow / rel).read_text(errors="replace").split("\n")
            rows = [segments(o, s, mapping, cats) for o, s in zip(o_lines, s_lines)]
            files.append({"path": rel, "rows": rows, "hits": sum(1 for s in s_lines if PH.search(s))})
        masked_task = (shadow / PROMPT_FILE).read_text().strip()
        _, task_right = segments(task, masked_task, mapping, cats)
        task_left, _ = segments(task, masked_task, mapping, cats)

        # the request that leaves the machine: masked task + masked file
        code = (shadow / rel).read_text(errors="replace")
        user = (f"### {rel}\n```\n{code.rstrip(chr(10))}\n```\n\nTask: {masked_task}\n"
                f"Return the complete new content of {rel} in one fenced code block.")
        request = SYS_MSG + "\n\n" + user
        leaked = sorted({v for v in mapping.values() if len(v) >= 4 and v in request})
        sent_ph = set(PH.findall(user)) & set(mapping)  # what this request protects (not the system prompt's example)
        cats = {k: v for k, v in cats.items() if k in sent_ph}
        verdicts = None  # rehearsal or VG_OFFLINE: router offline, the rules decide the gray zone
        if flag == "--mellum":
            verdicts = {}
            if vfile.exists():
                for v in json.loads(vfile.read_text()).get("rows", []):
                    if v.get("file") == rel:
                        verdicts[(v["start"], v["end"])] = v
        files_in = {}
        for p in sorted(raw.rglob("*")):
            if p.is_file() and p.name != PROMPT_FILE:
                files_in[str(p.relative_to(raw))] = p.read_bytes().decode("utf-8", "surrogateescape")
        with self.plock:
            self.proof_src = {"rel": rel, "text": (raw / rel).read_bytes().decode("utf-8", "surrogateescape"),
                              "masked": (shadow / rel).read_bytes().decode("utf-8", "surrogateescape"),
                              "mapping": mapping, "files": files_in, "ms": round(t_san * 1000), "verdicts": verdicts,
                              "tokens": mellum_tokens}
            self.proof_cache = None
        t1 = time.monotonic()
        llm_tokens = 0
        try:
            answer, llm_tokens = chat([{"role": "system", "content": SYS_MSG}, {"role": "user", "content": user}],
                                      self.fake)
            err = ""
        except Exception as e:  # noqa: BLE001  shown on the page
            answer, err = "", f"{type(e).__name__}: {e}"
        t_llm = time.monotonic() - t1
        m = re.search(r"```[\w+-]*\n(.*?)```", answer, re.S)
        diff, restored_ok, after, changed = [], False, [], []
        if m:
            new = m.group(1).rstrip("\n") + ("\n" if code.endswith("\n") else "")
            (shadow / rel).write_text(new)
            subprocess.run([sys.executable, str(GW), "restore", "--in", str(shadow), "--out", str(rest), "--map",
                            str(mp)], check=True, capture_output=True, env=self.child_env())
            before = (raw / rel).read_text(errors="replace").splitlines()
            after = (rest / rel).read_text(errors="replace").splitlines()
            for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
                if tag in ("replace", "insert"):
                    changed += list(range(j1, j2))
            for line in difflib.unified_diff(before, after, lineterm="", n=2):
                if line.startswith(("---", "+++")):
                    continue
                diff.append({"k": line[:1] if line[:1] in "+-@" else " ", "t": line[1:] if line[:1] in "+- " else line})
            restored_ok = not PH.search("\n".join(after))
            (rest / PROMPT_FILE).unlink(missing_ok=True)
        by_cat: dict = {}
        for c in cats.values():
            by_cat[c] = by_cat.get(c, 0) + 1
        if self.last:
            shutil.rmtree(self.last[0], ignore_errors=True)
        real = set(mapping.values())
        self.last = (work, rest, flag, real, rel) if restored_ok else None
        if not restored_ok:
            shutil.rmtree(work, ignore_errors=True)
        return {"mode": self.mode(), "project": self.project.name, "edit": rel, "files": files,
                "task_left": task_left, "task_right": task_right, "protected": len(sent_ph), "repo_total": len(mapping), "by_cat": by_cat,
                "leaked": leaked, "request_chars": len(request), "answer": answer, "error": err, "diff": diff,
                "restored_ok": restored_ok, "t_sanitize": round(t_san, 1), "t_llm": round(t_llm, 1),
                "after": after, "changed": changed, "live": flag == "--mellum",
                "mellum_tokens": mellum_tokens, "llm_tokens": llm_tokens}

    def proof(self) -> dict | None:
        """the Proof tab for the run the Live demo just did: same file, same placeholders"""
        with self.plock:
            src = self.proof_src
            if not src:
                return None
            if self.proof_cache is None:
                import pitch_panel  # noqa: PLC0415  the Proof backend; it never reads the key
                out = pitch_panel.summary(src["rel"], src["text"], src["masked"], src["mapping"], src["files"],
                                          src["ms"], src["verdicts"], "live" if src["verdicts"] is not None else
                                          "rehearsal")
                out["project"] = self.project.name
                out["mellum_tokens"] = src["tokens"]
                self.proof_cache = out
            return self.proof_cache


    def reread(self) -> dict:
        """turn 2: the agent opens the edited file again. It reads a fresh sanitized copy of the real project,
        so it gets placeholders again, also for the password it was given as a placeholder in turn 1."""
        with self.lock:
            if not self.last:
                return {"error": "run the demo first"}
            work, rest, flag, real, rel = self.last
            shadow, mp = work / "shadow2", work / "mapping2.json"
            shutil.rmtree(shadow, ignore_errors=True)
            subprocess.run([sys.executable, str(GW), flag, "sanitize", "--in", str(rest), "--out", str(shadow),
                            "--map", str(mp)], check=True, capture_output=True, env=self.child_env())
            mapping = json.loads(mp.read_text())
            self.vault2 = dict(mapping)
            o_lines = (rest / rel).read_text(errors="replace").split("\n")
            s_text = (shadow / rel).read_text(errors="replace")
            cats: dict = {}
            rows = [segments(o, s2, mapping, cats) for o, s2 in zip(o_lines, s_text.split("\n"))]
            values = {v for v in real | set(mapping.values()) if len(v) >= 4}
            leaked = sorted(v for v in values if v in s_text)
            mp.unlink(missing_ok=True)
            return {"path": rel, "rows": rows, "hits": len(set(PH.findall(s_text))),
                    "checked": len(values), "leaked": leaked}


AUTH_SRC = Path(__file__).with_name("touchid") / "elwind_auth.swift"
AUTH_BIN = Path.home() / ".elwind" / "bin" / "elwind-auth"
CLIP_SRC = Path(__file__).with_name("touchid") / "elwind_clip.swift"
CLIP_BIN = Path.home() / ".elwind" / "bin" / "elwind-clip"
SAFE_NAME = re.compile(r"(?!\.\.?$)[\w.-]{1,80}")  # a file at the project root, never a path
LEDGER = ROOT / "mellum_usage.tsv"  # the team's Mellum2 ledger: one row per measured run, cumulative tokens
DEMO_USAGE = Path.home() / ".elwind" / "demo_tokens.jsonl"  # live runs of this page: one line per run, tokens only
BUDGET_TOTAL = 2_000_000


def ledger_used() -> int | None:
    """cumulative tokens of the last ledger row; None if the ledger cannot be read (then the page shows nothing)"""
    try:
        rows = [r.split("\t") for r in LEDGER.read_text().splitlines() if r.strip()]
        col = rows[0].index("cumulative_tokens")
        vals = [int(r[col]) for r in rows[1:] if len(r) > col and r[col].strip().isdigit()]
        return vals[-1] if vals else None
    except (OSError, ValueError, IndexError):
        return None


def demo_used() -> int:
    try:
        return sum(int(json.loads(x).get("tokens", 0)) for x in DEMO_USAGE.read_text().splitlines() if x.strip())
    except (OSError, ValueError):
        return 0


def log_demo_tokens(n: int) -> None:
    if n <= 0:
        return
    try:
        DEMO_USAGE.parent.mkdir(parents=True, exist_ok=True)
        with DEMO_USAGE.open("a") as f:
            f.write(json.dumps({"t": time.strftime("%m-%d %H:%M"), "tokens": n}) + "\n")
    except OSError:
        pass


def budget() -> dict | None:
    used = ledger_used()
    if used is None:
        return None
    demo = demo_used()
    return {"used": used + demo, "total": BUDGET_TOTAL, "left": max(0, BUDGET_TOTAL - used - demo),
            "source": f"mellum_usage.tsv (last row) + {demo:,} tokens of live demo runs on this laptop"}


MAX_CODE = 200_000  # editor size the page may send for one run
REVEALED: dict = {}  # placeholder -> time of the last confirmed reveal; copy is allowed only inside that window
CLEAR_AFTER = 30


def build(src: Path, dst: Path) -> bool:
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return True
    if sys.platform != "darwin" or not shutil.which("swiftc"):
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["swiftc", "-O", str(src), "-o", str(dst)], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"{dst.name} did not build:", r.stderr[-300:], flush=True)
    return r.returncode == 0


def local_copy(value: str) -> bool:
    """macOS: concealed clipboard entry, cleared after CLEAR_AFTER s if unchanged; value via stdin only"""
    if not build(CLIP_SRC, CLIP_BIN):
        return False
    p = subprocess.Popen([str(CLIP_BIN), str(CLEAR_AFTER)], stdin=subprocess.PIPE, start_new_session=True)
    p.stdin.write(value.encode())
    p.stdin.close()
    return True


def owner_auth(reason: str) -> str:
    """'touchid' if the Mac owner confirmed (Touch ID or login password), 'denied' if not,
    'unavailable' if this machine cannot ask (not a Mac, no swiftc): the page then accepts its own hold gesture."""
    if sys.platform != "darwin":
        return "unavailable"
    if not AUTH_BIN.exists() or AUTH_BIN.stat().st_mtime < AUTH_SRC.stat().st_mtime:
        if not shutil.which("swiftc"):
            return "unavailable"
        AUTH_BIN.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["swiftc", "-O", str(AUTH_SRC), "-o", str(AUTH_BIN)], capture_output=True, text=True)
        if r.returncode != 0:
            print("touch id helper did not build:", r.stderr[-300:], flush=True)
            return "unavailable"
    try:
        code = subprocess.run([str(AUTH_BIN), reason], timeout=90).returncode
    except subprocess.TimeoutExpired:
        return "denied"
    return {0: "touchid", 2: "unavailable"}.get(code, "denied")


PAGE = (Path(__file__).with_name("elwind_view.html"))
SCORES = Path(__file__).with_name("pitch_scores.json")


def REVEAL_OK(demo: Demo) -> bool:
    """reveal only for the bundled projects, whose values are fake by design (Firebase keys stay masked anyway)"""
    return demo.project == (ROOT / "demo" / "sample_app").resolve() or (FB_ROOT is not None and demo.project == FB_ROOT)


def serve(demo: Demo, port: int, open_browser: bool):
    # offline fallback (key g on the page): the same task, rules only and the local stand-in LLM, on its own lock so
    # it answers while a live run still waits on Mellum2. The run the page asked for last is the one every later
    # call (vault, re-read, Proof) talks to; a slow live run that finishes afterwards does not take over.
    ghost = demo if demo.fake else Demo(*demo.home, True)
    if ghost is not demo:
        ghost.switch(demo.scenario)
    atexit.register(lambda: ghost.last and shutil.rmtree(ghost.last[0], ignore_errors=True))
    act = {"d": demo, "seq": 0}
    seq_lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype):
            if ctype == "application/json":  # a projector is a leak too: API keys only ever as AIzaSy…XXXX
                body = fb.display_mask(body.decode()).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _local(self) -> bool:
            """only this page may talk to this server: blocks DNS rebinding (Host) and other sites' posts (Origin)"""
            port = self.server.server_address[1]
            host = self.headers.get("Host", "")
            if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return False
            origin = self.headers.get("Origin")
            return origin is None or origin == f"http://{host}"

        def do_GET(self):
            if not self._local():
                return self._send(403, b"forbidden", "text/plain")
            import pitch_panel  # noqa: PLC0415  Proof routes; imported here so this module stays importable by it
            if self.path.split("?")[0] in ("/", "/index.html"):  # ?view=basic|complex is read by the page
                self._send(200, pitch_panel.page(False, DEFAULT_TASK), "text/html; charset=utf-8")
            elif self.path == "/api/info":
                reveal = REVEAL_OK(demo)
                try:
                    rules_v = json.loads(SCORES.read_text()).get("version", "")
                except (OSError, ValueError):
                    rules_v = ""
                live = not demo.fake and os.environ.get("VG_OFFLINE") != "1"
                self._send(200, json.dumps({"mode": demo.mode(), "project": demo.project.name, "reveal": reveal,
                                            "edit": demo.edit, "live": live, "fake": demo.fake, "key": bool(os.environ.get("MELLUM_KEY")),
                                            "rules": rules_v, "proof_only": False, "scenario": demo.scenario,
                                            "task": demo.task, "scenarios": {k: v[0] for k, v in SCENARIOS.items()}}
                                           ).encode(), "application/json")
            elif self.path == "/api/original":
                self._send(200, json.dumps({"path": demo.edit, "text": demo.original()}).encode(), "application/json")
            elif self.path == "/api/scores":
                try:
                    sc = json.loads(SCORES.read_text())
                except (OSError, ValueError):
                    return self._send(*pitch_panel.get_route("/api/scores"))
                b = budget()
                if b:
                    sc["mellum_budget"] = b
                else:
                    sc.pop("mellum_budget", None)  # no ledger: no number rather than a stale one
                self._send(200, json.dumps(sc).encode(), "application/json")
            elif self.path == "/api/proof":
                out = act["d"].proof()
                if out is None:
                    return self._send(*pitch_panel.get_route("/api/proof"))
                self._send(200, json.dumps(out).encode(), "application/json")
            elif pitch_panel.get_route(self.path):
                self._send(*pitch_panel.get_route(self.path))
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if not self._local():
                return self._send(403, b'{"error": "forbidden"}', "application/json")
            if self.path == "/api/reveal":
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                ph = str(body.get("ph", ""))
                vault = act["d"].vault2 if body.get("turn") == 2 else act["d"].vault
                if not REVEAL_OK(demo) or ph not in vault:
                    return self._send(403, b'{"error": "not revealable"}', "application/json")
                how = owner_auth(f"reveal {ph} from the Elwind vault")
                if how == "denied":
                    print(f"reveal {ph}: denied", flush=True)
                    return self._send(403, b'{"error": "denied"}', "application/json")
                print(f"reveal {ph}: confirmed by {'Touch ID / password' if how == 'touchid' else 'a click on the page'}"
                      " (value not logged)", flush=True)
                REVEALED[(body.get("turn") == 2, ph)] = time.monotonic()
                return self._send(200, json.dumps({"value": vault[ph], "via": how}).encode(), "application/json")
            if self.path == "/api/copy":
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                ph = str(body.get("ph", ""))
                turn2 = body.get("turn") == 2
                vault = act["d"].vault2 if turn2 else act["d"].vault
                if ph not in vault or time.monotonic() - REVEALED.get((turn2, ph), -99) > 10.5:
                    return self._send(403, b'{"error": "reveal it first"}', "application/json")
                if local_copy(vault[ph]):
                    print(f"copy {ph}: on the clipboard (concealed), cleared in {CLEAR_AFTER}s (value not logged)", flush=True)
                    return self._send(200, json.dumps({"via": "server", "clear": CLEAR_AFTER}).encode(), "application/json")
                return self._send(200, json.dumps({"via": "browser", "clear": CLEAR_AFTER}).encode(), "application/json")
            if self.path == "/api/mask":  # Proof tab, paste your own code: offline, never the key
                import pitch_panel  # noqa: PLC0415
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n <= pitch_panel.MAX_INPUT * 4 else b""
                return self._send(*pitch_panel.post_mask(raw, n))
            if self.path == "/api/scenario":  # start screen: sample project or the real-life Firebase example
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                name = str(body.get("name", ""))
                ok = all(d.switch(name) for d in {id(demo): demo, id(ghost): ghost}.values())
                if ok:
                    act["d"] = demo
                return self._send(200 if ok else 409, json.dumps({"ok": ok, "task": demo.task}).encode(),
                                  "application/json")
            if self.path == "/api/reread":
                try:
                    return self._send(200, json.dumps(act["d"].reread()).encode(), "application/json")
                except Exception as e:  # noqa: BLE001
                    return self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), "application/json")
            if self.path != "/api/run":
                return self._send(404, b"not found", "text/plain")
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            target = ghost if body.get("ghost") else demo
            with seq_lock:
                act["seq"] += 1
                seq = act["seq"]
            try:
                code = body.get("code")
                if code is not None and (not isinstance(code, str) or len(code) > MAX_CODE):
                    return self._send(413, json.dumps({"error": f"the editor holds at most {MAX_CODE:,} characters"}).encode(),
                                      "application/json")
                name = body.get("name")
                if name is not None and not (isinstance(name, str) and SAFE_NAME.fullmatch(name) and name != PROMPT_FILE
                                             and code is not None):
                    return self._send(400, b'{"error": "file name: letters, digits, . _ - only"}', "application/json")
                out = target.run((body.get("task") or target.task).strip(), code, name or None)
                if out.get("live") or (not target.fake and out.get("llm_tokens")):  # real Mellum2 tokens only
                    log_demo_tokens(int(out.get("mellum_tokens") or 0) + int(out.get("llm_tokens") or 0))
                out["ghost"] = target is ghost and not demo.fake
                with seq_lock:
                    if seq == act["seq"]:
                        act["d"] = target
                self._send(200, json.dumps(out).encode(), "application/json")
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), "application/json")

    srv = None
    for p in range(port, port + 20):  # an old instance still holding the port is common: take the next free one
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), H)
            break
        except OSError:
            print(f"port {p} is busy, trying {p + 1}", flush=True)
    if srv is None:
        sys.exit(f"no free port in {port}-{port + 19}; stop the old one: lsof -ti tcp:{port} | xargs kill")
    port = srv.server_address[1]
    url = f"http://127.0.0.1:{port}"
    print(f"Elwind live view on {url}  ({demo.mode()})", flush=True)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, default=ROOT / "demo" / "sample_app")
    ap.add_argument("--edit", default="app/config.py", help="file in the project the agent may rewrite")
    ap.add_argument("--fake", action="store_true", help="local stand-in LLM (rehearsal, no key, no tokens)")
    ap.add_argument("--scenario", choices=sorted(SCENARIOS), default="sample",
                    help="project the Live demo starts on (switchable on the start screen)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    load_env()
    demo = Demo(a.project.resolve(), a.edit, a.fake)
    demo.switch(a.scenario)
    atexit.register(lambda: demo.last and shutil.rmtree(demo.last[0], ignore_errors=True))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # atexit runs on SIGTERM too: the work copy goes
    serve(demo, a.port, not a.no_browser)


if __name__ == "__main__":
    main()
