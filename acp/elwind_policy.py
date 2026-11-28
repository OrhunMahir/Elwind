"""Per-repo policy for the Elwind ACP agent: `.elwind.toml` in the workspace root (optional).

    [prompt]
    guard = "notify"        # off | notify (default) | confirm
                            # notify: secrets in your message are masked and you are told so, nothing to click
                            # confirm: Air asks "Send masked / Don't send" before anything leaves (fail closed)
    [send]
    never = ["secrets/**"]  # files that never leave the laptop, not even masked (added to the defaults below)

    [audit]
    enabled = true          # .elwind/audit.jsonl in the workspace: counts only, never values or secret paths

The vault (placeholder -> real value) lives in memory for the session. Temporary copies and the mapping file are
deleted after every turn and at exit.
"""
from __future__ import annotations

import fnmatch
import re
import json
import time
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None

POLICY_FILE = ".elwind.toml"
AUDIT_DIR = ".elwind"
GUARDS = ("off", "notify", "confirm")
# key material and env files are never sent, masked or not: there is nothing an agent needs from them
RESTORE_GUARDS = ("confirm", "keep", "off")
DEFAULT_NEVER = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore", "*.jks",
                 "id_rsa*", "id_ecdsa*", "id_ed25519*", ".npmrc", ".pypirc", ".netrc", f"{AUDIT_DIR}/**"]


def load(cwd: Path, log=lambda *a: None) -> dict:
    pol = {"guard": "notify", "never": list(DEFAULT_NEVER), "audit": False, "restore": "confirm", "source": "defaults"}
    f = cwd / POLICY_FILE
    if not f.is_file():
        return pol
    try:  # Python < 3.11 has no tomllib (macOS command line tools ship 3.9): the small parser below reads the keys
        d = tomllib.loads(f.read_text()) if tomllib else mini_toml(f.read_text())
    except Exception as e:  # noqa: BLE001  a team rule we cannot read: fail closed, ask before sending a secret
        log(f"{POLICY_FILE} unreadable ({e}); strictest settings used: prompt.guard=confirm")
        pol.update(guard="confirm", restore="confirm", source=f"{POLICY_FILE} (unreadable: strict)")
        return pol
    g = (d.get("prompt") or {}).get("guard")
    if g in GUARDS:
        pol["guard"] = g
    elif g is not None:
        log(f"{POLICY_FILE}: prompt.guard must be one of {GUARDS}, got {g!r}; 'notify' used")
    pol["never"] += [str(x) for x in (d.get("send") or {}).get("never", []) if str(x).strip()]
    rg = (d.get("restore") or {}).get("guard")
    if rg in RESTORE_GUARDS:
        pol["restore"] = rg
    elif rg is not None:
        log(f"{POLICY_FILE}: restore.guard must be one of {RESTORE_GUARDS}, got {rg!r}; 'confirm' used")
    pol["audit"] = bool((d.get("audit") or {}).get("enabled", False))
    pol["source"] = POLICY_FILE
    return pol


def _strip_comment(line: str) -> str:
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#":
            return line[:i].strip()
    return line.strip()


def mini_toml(text: str) -> dict:
    """the TOML this policy uses: [table] headers, key = "str" | 'str' | true | false | number | [array of
    strings, may span lines], # comments. Anything else raises (and load() then fails closed)."""
    import ast
    out: dict = {}
    cur = out
    lines = iter(text.splitlines())
    for raw in lines:
        line = _strip_comment(raw)
        if not line:
            continue
        m = re.fullmatch(r"\[\s*([A-Za-z0-9_.-]+)\s*\]", line)
        if m:
            cur = out
            for part in m.group(1).split("."):
                cur = cur.setdefault(part, {})
            continue
        m = re.fullmatch(r"([A-Za-z0-9_-]+)\s*=\s*(.+)", line)
        if not m:
            raise ValueError(f"cannot read line: {raw!r}")
        key, val = m.group(1), m.group(2).strip()
        while val.startswith("[") and not val.endswith("]"):  # multi-line array
            val += " " + _strip_comment(next(lines))
        if val in ("true", "false"):
            cur[key] = val == "true"
            continue
        v = ast.literal_eval(val)
        if not isinstance(v, (str, int, float, list)) or (isinstance(v, list) and
                                                           not all(isinstance(x, str) for x in v)):
            raise ValueError(f"unsupported value for {key}")
        cur[key] = v
    return out


def never_sent(rel: str, patterns: list[str]) -> bool:
    """rel: posix path relative to the workspace. `dir/**` matches everything under dir."""
    name = rel.rsplit("/", 1)[-1]
    for p in patterns:
        if p.endswith("/**") and (rel == p[:-3] or rel.startswith(p[:-3] + "/")):
            return True
        if fnmatch.fnmatch(rel, p) or ("/" not in p and fnmatch.fnmatch(name, p)):
            return True
    return False


def audit(cwd: Path, pol: dict, entry: dict):
    """one JSON line per turn; callers pass counts and decisions only"""
    if not pol.get("audit"):
        return
    d = cwd / AUDIT_DIR
    d.mkdir(exist_ok=True)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **entry}
    with open(d / "audit.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")
