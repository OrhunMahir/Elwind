#!/bin/sh
# Tests for check-banned, the commit-msg hook, the agent Bash guard and the Mellum cache/budget tools.
# Fully offline: the "Mellum2" here is a fake server on 127.0.0.1.
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
fail=0
unset ELWIND_JUDGE # the locked-test checks below assume a non-judge session
bad() { echo "FAIL: $1" >&2; fail=1; }

# --- guard-bash.sh
guard() { # <command> -> exit status of the hook
  python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$1" |
    sh "$root/tools/hooks/guard-bash.sh" 2>/dev/null
}
blocked() { guard "$1"; [ $? = 2 ] || bad "guard should block: $1"; }
allowed() { guard "$1" || bad "guard should allow: $1"; }

blocked 'cat .env'
blocked 'set -a; . ./.env; set +a'
blocked 'source Elwind/.env && make'
blocked 'grep KEY .env | head'
blocked 'cp .env /tmp/x'
blocked 'cat .en*'
blocked 'cat .env.example .env'
blocked 'echo $MELLUM_KEY'
blocked 'printenv'
blocked 'env | grep KEY'
blocked 'python3 gateway/gateway.py --mellum sanitize --in a --out b --map m'
blocked 'python organizers/score.py --gateway "python starter/gateway.py --detector mellum"'
blocked 'python3 starter/gateway.py --detector=mellum sanitize'
blocked 'tools/mellum_score.sh orhun test 5 1'
blocked 'sh tools/mellum_score.sh orhun test'
blocked 'cd x && ./tools/mellum_score.sh a b'
blocked 'curl -s https://tum-hackathon-api.labs.jb.gg/v1/models'
blocked 'git push origin main'
blocked 'git push -f origin feature'
blocked 'git commit --no-verify -m x'
blocked 'git commit --author="x <y@z>" -m x'
blocked 'git config core.hooksPath /dev/null'
blocked 'tools/run.sh test v50'
blocked 'sh tools/run.sh "test" v50'
blocked 'python3 tools/calib.py --split test'
blocked 'python3 tools/mellum_sim.py --split=test --accuracy 1.0'
blocked 'python3 organizers/score.py --bench bench/splits/test --gateway "python3 gateway/gateway.py"'
blocked 'python3 organizers/score.py --bench ../locked-test/test --gateway x'
blocked 'ls ../locked-test'
blocked 'ELWIND_JUDGE=1 tools/run.sh --judge test v50'
blocked 'export ELWIND_LOCKED_TEST=/tmp/x'
blocked 'python3 tools/split.py --judge'

allowed 'cat .env.example'
allowed 'ls results'
allowed 'set -e; python3 tools/split.py'
allowed 'python3 tools/calib.py --split tune --write'
allowed 'python3 tools/mellum_sim.py --split val'
allowed 'tools/run.sh val v50 && tools/run.sh tune v50'
allowed 'python3 tools/diag.py bench/splits/tune --what fp'
allowed 'python3 tools/heldout_split.py ../heldout-bench/bench_heldout'
allowed 'tools/run.sh val v7'
allowed 'sh tools/mellum_score.sh --budget'
allowed 'cat tools/mellum_score.sh'
allowed 'git diff tools/mellum_score.sh'
allowed 'git add tools/mellum_score.sh tools/mellum_cache.py'
allowed 'git push -u origin orhun/guards-ci'
allowed 'git push --force-with-lease origin orhun/x'
allowed 'git config core.hooksPath .githooks'
allowed 'grep -rn tum-hackathon-api gateway'
allowed 'node -e "console.log(process.env.HOME)"'

judge_allowed() { # <command>: allowed when the session itself was started with ELWIND_JUDGE=1
  python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$1" |
    ELWIND_JUDGE=1 sh "$root/tools/hooks/guard-bash.sh" 2>/dev/null || bad "guard should allow for the judge: $1"
}
judge_allowed 'ELWIND_JUDGE=1 tools/run.sh --judge test judge-v50'
judge_allowed 'ELWIND_JUDGE=1 python3 tools/split.py --judge'

# --- commit-msg
printf '%s\n' 'Fix detector' '' 'Body line' '' 'Co-Authored-By: Claude <noreply@anthropic.com>' \
  'Co-authored-by: Batu <batu@example.com>' 'Claude-Session: https://claude.ai/code/abc' \
  '🤖 Generated with [Claude Code](https://claude.com/claude-code)' > "$tmp/msg"
sh "$root/.githooks/commit-msg" "$tmp/msg" || bad "commit-msg failed"
grep -qi 'claude' "$tmp/msg" && bad "commit-msg left an AI line"
grep -q 'Co-authored-by: Batu' "$tmp/msg" || bad "commit-msg removed a human co-author"
grep -q 'Body line' "$tmp/msg" || bad "commit-msg removed the body"

# --- check-banned
repo=$tmp/repo
git init -q "$repo"
banned() { sh "$root/scripts/check-banned.sh" "$repo" >/dev/null 2>&1; }
plant() { # <path> <line>: must be reported
  mkdir -p "$repo/$(dirname "$1")"; printf '%s\n' "$2" > "$repo/$1"
  banned && bad "check-banned missed $1: $2"
  rm "$repo/$1"
}
printf 'import json, re\nPATTERNS = ["torch"]  # gitleaks is not allowed\n' > "$repo/ok.py"
mkdir -p "$repo/bench/dev" && echo 'import torch' > "$repo/bench/dev/data.py"
banned || bad "check-banned rejects a clean repo"
plant gateway/Dockerfile 'RUN pip install detect-secrets'
plant requirements.txt 'scikit-learn==1.5'
plant gateway/x.py 'import spacy'
plant tools/x.py '    from sklearn.linear_model import LogisticRegression'
plant x.py 'import os, torch'
plant x.py 'm = __import__("transformers")'
plant demo/x.js 'const t = require("@xenova/transformers")'
plant x.sh 'brew install gitleaks'
plant gateway/llm.py 'from openai import OpenAI'
plant gateway/model.onnx 'weights'
plant .gitleaks.toml 'title = "rules"'
plant x.py "$(printf 'MELLUM_KEY = "%s"' "sk-0123456789abcdef")"

# --- cache proxy, ledger and budget (fake upstream)
(cd "$root" && python3 - "$tmp" <<'PY') || bad "mellum cache / budget"
import json, os, subprocess, sys, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

tmp = Path(sys.argv[1])
calls = []

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        calls.append(body)
        q = body["messages"][0]["content"]
        status = 429 if q == "limit" else 200
        out = json.dumps({"choices": [{"finish_reason": "length" if q == "cut" else "stop",
                                       "message": {"content": "" if q == "empty" else "1 SECRET"}}],
                          "usage": {"prompt_tokens": 100, "completion_tokens": 20}}).encode()
        self.send_response(status)
        self.send_header("x-ratelimit-remaining-tokens", "42")
        self.send_header("Retry-After", "7")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=fake.serve_forever, daemon=True).start()
usage, port_file, cache = tmp / "usage.jsonl", tmp / "port", tmp / "cache"
proxy = subprocess.Popen([sys.executable, "tools/mellum_cache.py", "--cache", str(cache), "--usage", str(usage),
                          "--port-file", str(port_file), "--upstream", f"http://127.0.0.1:{fake.server_port}"])
try:
    for _ in range(100):
        if port_file.exists() and port_file.read_text():
            break
        time.sleep(0.05)
    url = f"http://127.0.0.1:{port_file.read_text()}/v1/chat/completions"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(q):
        req = urllib.request.Request(url, json.dumps({"messages": [{"role": "user", "content": q}]}).encode(),
                                     {"Authorization": "Bearer fake-test-token", "Content-Type": "application/json"})
        try:
            with opener.open(req, timeout=10) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    first, second = ask("a"), ask("a")
    assert first[2] == second[2] and len(calls) == 1, "second identical request must come from the cache"
    assert first[1]["x-ratelimit-remaining-tokens"] == "42"
    for q in ("empty", "cut", "limit"):
        ask(q); status, headers, _ = ask(q)
    assert status == 429 and headers["Retry-After"] == "7"
    assert len(calls) == 7, "empty, cut-off and 429 answers must not be cached"
    lines = [json.loads(l) for l in usage.read_text().splitlines()]
    assert sum(l.get("prompt_tokens", 0) for l in lines) == 500, "5 answered requests are counted"
    assert sum(1 for l in lines if l.get("cached")) == 1
    assert not any("fake-test-token" in p.read_text() for p in [usage, *cache.iterdir()])
finally:
    proxy.terminate()
    proxy.wait(10)
    fake.shutdown()

ledger = tmp / "ledger.tsv"
header = Path("mellum_usage.tsv").read_text().splitlines()[0]
ledger.write_text(header + "\n" + "\t".join(["t", "w", "x", "5", "1", "5", "1", "1", "1", "2", "1500", "0"]) + "\n")
out = subprocess.run(["sh", "tools/mellum_score.sh", "--budget"], capture_output=True, text=True,
                     env={**os.environ, "MELLUM_LEDGER": str(ledger)}, check=True).stdout
assert "remaining 1998500 of 2000000" in out, out
PY

[ "$fail" = 0 ] && echo "guard tests: ok"
exit "$fail"
