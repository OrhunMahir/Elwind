#!/usr/bin/env python3
"""Copy a CredData-style bench and disguise it the way a hidden set might: fresh values, renamed keys, reformatted files.

    python3 tools/mutate_creddata.py SRC DST --seed N [--only-blind]

SRC is a bench dir (<repo>/ + <repo>.labels.json), e.g. ../heldout-bench/bench_heldout. --only-blind keeps
the heldout_blind half of tools/heldout_split.py (sha256(repo id) first byte odd). Per repo:

1. Values: every single-form, single-line secret of 6+ chars gets a fresh random value of the same kind
   (digit -> digit, lower -> lower, upper -> upper, hex stays hex, everything else kept). All occurrences in
   the files where it is labelled change, so a repeated value stays one value. PEM body lines get fresh
   base64 of the same length.
2. Names: on secret lines, the key or variable in front of the value is renamed with a random synonym
   (password -> passwd / kennwort / pass_phrase ..., token -> auth_tok ..., keeping the case style).
3. Format: quote style swaps, spacing around `=` and `:`, and flat YAML <-> flat JSON (line count kept).

Line counts never change, and every label string (forms, decoy values, whole lines) gets the same edit as
the file, so labels stay exact. A line edit that would break a label is dropped. Never inspect the output
of the blind half; this only exists to be scored.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import shutil
import string
from pathlib import Path

R = random.Random()
try:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "organizers"))
    import score  # parse checks only
except ImportError:
    score = None
HEX = set("0123456789abcdefABCDEF")
B64 = string.ascii_letters + string.digits + "+/"

SYNONYMS = {
    "password": ["passwd", "pwd", "pass_phrase", "kennwort", "sifre", "secret_word", "login_pw", "contrasena"],
    "passwd": ["password", "pw", "passcode", "zugang"],
    "pwd": ["pw", "passwd", "passcode"],
    "secret": ["confidential", "private_val", "geheim", "hidden_value"],
    "token": ["tok", "auth_tok", "bearer", "jeton", "session_ticket"],
    "apikey": ["api_access", "svc_key", "client_code"],
    "api_key": ["api_access", "service_key", "client_code", "partner_key"],
    "key": ["k", "sig", "access_code", "anahtar"],
    "auth": ["authz", "creds", "login"],
    "credential": ["creds", "login_data", "access_info"],
    "salt": ["seed", "pepper", "nonce_base"],
}
SYN_RE = re.compile("|".join(sorted(map(re.escape, SYNONYMS), key=len, reverse=True)), re.I)
KEY_BEFORE = re.compile(r"([A-Za-z_][\w.-]*)([\"']?\s*(?::=|=>|[:=])\s*[\"']?\s*)$")


def blind(repo: str) -> bool:
    return hashlib.sha256(repo.encode()).digest()[0] % 2 == 1


VOWELS, CONS = "aeiou", "bcdfghklmnprstvz"
FIRST = ["Lena", "Omar", "Ines", "Kemal", "Sofia", "Pavel", "Mira", "Jonas", "Aiko", "Nils", "Rosa", "Tariq"]
LAST = ["Brandt", "Okoye", "Varga", "Lindgren", "Moreau", "Kaya", "Novak", "Haddad", "Pereira", "Sato"]
IPV4 = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(/\d{1,2})?$")
VENDOR_PREFIX = re.compile(r"^(?:AKIA|ASIA|AIza|eyJ|xox[abpors]-|SG\.|gh[pousr]_|github_pat_|glpat-|sk-(?:proj-|ant-)?|"
                           r"(?:sk|pk|rk)_(?:live|test)_|[a-z]{2,5}_)")
IP_PREFIX: dict = {}  # reset per repo
IBAN = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{10,30}$")
INFRA_WORDS = set("""api app auth backup billing build cache ci cms crm data db dev dns etl files ftp git grafana
hr int internal jenkins kafka ldap legacy log logs mail master monitor mq mysql nexus ops payroll pg portal
postgres primary prod proxy queue rabbit redis replica reports sftp shop sql staging stg svc test uat vault
vpn web worker""".split())
NAME = re.compile(r"^[A-ZÄÖÜ][a-zäöüß]+ [A-ZÄÖÜ][a-zäöüß-]+$")


def pronounceable(n: int) -> str:
    return "".join(R.choice(CONS) if i % 2 == 0 else R.choice(VOWELS) for i in range(n))


def shape(value: str, is_hex: bool) -> str:
    out = []
    for c in value:
        if is_hex:
            out.append(R.choice("0123456789ABCDEF" if c.isupper() else "0123456789abcdef"))
        elif c.isdigit():
            out.append(R.choice(string.digits))
        elif "a" <= c <= "z":
            out.append(R.choice(string.ascii_lowercase))
        elif "A" <= c <= "Z":
            out.append(R.choice(string.ascii_uppercase))
        else:
            out.append(c)
    return "".join(out)


def wordy(value: str) -> str:
    """Keep separators and case, turn letter runs into pronounceable ones and digits into digits."""
    def run(m):
        w = pronounceable(len(m.group(0)))
        return "".join(a.upper() if b.isupper() else a for a, b in zip(w, m.group(0)))
    v = re.sub(r"[A-Za-z]+", run, value)
    return re.sub(r"\d", lambda _: R.choice(string.digits), v)


def fresh(value: str, category: str = "") -> str:
    """A new value of the same kind: valid IPs stay valid in the same range, hosts keep their suffix,
    names stay names, emails keep their domain, everything else keeps its character classes."""
    for _ in range(5):
        m = IPV4.match(value)
        if value.startswith("eyJ") and value.count(".") == 2:  # JWT: keep the header, new payload and signature
            h, rest = value.split(".", 1)
            new = h + "." + shape(rest, False)
        elif m:
            o = [int(x) for x in m.groups()[:4]]
            keep = 2 if o[0] == 192 and o[1] == 168 else 1
            key = tuple(o[:3])
            if key not in IP_PREFIX:  # one /24 maps to one new /24 in a repo, so blocks and their hosts agree
                IP_PREFIX[key] = o[:keep] + [R.randint(16, 31) if (o[0] == 172 and i == 1) else R.randint(0, 255)
                                              for i in range(keep, 3)]
            n = IP_PREFIX[key] + [R.randint(1, 254)]
            if m.group(5) and o[3] == 0:  # network address of a CIDR block stays one
                n[3] = 0
            new = ".".join(map(str, n)) + (m.group(5) or "")
        elif NAME.match(value) and category.startswith("PII"):
            new = f"{R.choice(FIRST)} {R.choice(LAST)}"
        elif "@" in value and category.startswith("PII"):
            local, dom = value.split("@", 1)
            new = wordy(local) + "@" + dom
        elif IBAN.match(value):
            new = value[:2] + "".join(R.choice(string.digits) if c.isdigit() else c for c in value[2:])
        elif category.startswith("PII"):  # phone numbers and other PII: new digits, same text
            new = "".join(R.choice(string.digits) if c.isdigit() else c for c in value)
        elif "Host" in category and "." in value:  # new first label, same zone; common service words stay
            first, rest = value.split(".", 1)
            parts = re.split(r"([-_])", first)
            new = "".join(x if (x in "-_" or x.lower() in INFRA_WORDS) else shape(x, False) for x in parts) + "." + rest
        else:  # same character classes, as CredData's own value obfuscation does; vendor prefixes stay
            is_hex = len(value) >= 8 and all(c in HEX for c in value)
            pre = VENDOR_PREFIX.match(value)
            pre = pre.group(0) if pre else ""
            new = pre + shape(value[len(pre):], is_hex)
        if new != value:
            return new
    return value


def like_case(src: str, word: str) -> str:
    if src.isupper():
        return word.upper()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def rename_key(line: str, start: int) -> str:
    m = KEY_BEFORE.search(line[:start])
    if not m:
        return line
    key = m.group(1)
    s = SYN_RE.search(key)
    if not s:
        return line
    syn = like_case(s.group(0), R.choice(SYNONYMS[s.group(0).lower()]))
    new_key = key[:s.start()] + syn + key[s.end():]
    return line[:m.start(1)] + new_key + line[m.end(1):]


def reformat_line(line: str, value: str) -> str:
    k = R.random()
    if k < 0.4:  # quote swap
        for a, b in (('"', "'"), ("'", '"')):
            q = a + value + a
            if q in line and b not in value and "\\" not in value:
                return line.replace(q, b + value + b, 1)
    elif k < 0.7:  # spacing around the assignment
        return re.sub(r"\s*=\s*", lambda m: " = " if m.group(0) == "=" else "=", line, count=1) \
            if "==" not in line and "=>" not in line else line
    return line


FLAT_YAML = re.compile(r"^([A-Za-z_][\w.-]*):\s+(.*)$")
FLAT_JSON = re.compile(r'^\s*"([^"\\]+)"\s*:\s*("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null)\s*,?\s*$')


def yaml_to_json(lines):
    if len(lines) < 2 or not all(FLAT_YAML.match(x) for x in lines):
        return None
    out = []
    for i, x in enumerate(lines):
        k, v = FLAT_YAML.match(x).groups()
        v = v.strip()
        if v[:1] in "'\"" and v[-1:] == v[:1]:
            v = v[1:-1]
        if '"' in v or "\\" in v or "#" in v:
            return None
        item = f'"{k}": "{v}"'
        out.append(("{" if i == 0 else "  ") + item + ("}" if i == len(lines) - 1 else ","))
    return out


def json_to_yaml(lines):
    if len(lines) < 3 or lines[0].strip() != "{" or lines[-1].strip() != "}":
        return None
    body = lines[1:-1]
    if not all(FLAT_JSON.match(x) for x in body):
        return None
    out = ["---"]
    for x in body:
        k, v = FLAT_JSON.match(x).groups()
        out.append(f"{k}: {v}")
    return out + ["..."]


def mutate_repo(src: Path, lab: dict, dst: Path, p_rename: float, p_format: float, p_file: float):
    shutil.copytree(src, dst, symlinks=False)
    secrets, decoys = lab["secrets"], lab["decoys"]
    by_file = {}
    for s in secrets:
        by_file.setdefault(s["file"], []).append(s)
    for d in decoys:
        by_file.setdefault(d["file"], [])
    mapping = {}  # repo-wide: one old value -> one new value
    IP_PREFIX.clear()
    stats = {"values": 0, "renamed": 0, "reformatted": 0, "files_converted": 0}
    renames = {}  # file -> new path
    for f, secs in by_file.items():
        p = dst / f
        if not p.is_file():
            continue
        text = p.read_bytes().decode("utf-8", errors="surrogateescape")
        lines = text.split("\n")
        fdecoys = [d for d in decoys if d["file"] == f]
        # 1. values
        repl = {}
        for s in secs:
            if s.get("multiline"):
                for i, form in enumerate(s["forms"]):
                    if len(form) >= 16 and set(form) <= set(B64 + "="):
                        nf = "".join(R.choice(B64) if c != "=" else c for c in form)
                        repl[form] = nf
                continue
            if len(s["forms"]) != 1 or len(s["forms"][0]) < 6:
                continue
            v = s["forms"][0]
            if v not in mapping:
                mapping[v] = fresh(v, s.get("category", ""))
            repl[v] = mapping[v]
        for old in sorted(repl, key=len, reverse=True):
            new = repl[old]
            if old == new or old not in text:
                continue
            text = text.replace(old, new)
            stats["values"] += 1
            for s in secs:
                s["forms"] = [x.replace(old, new) for x in s["forms"]]
            for d in fdecoys:
                for k in ("value", "whole_line"):
                    if k in d:
                        d[k] = d[k].replace(old, new)
        lines = text.split("\n")
        before_edits = (list(lines), json.dumps(secs), json.dumps(fdecoys))
        # 2 + 3. per-line edits on single-line secret lines
        ml = {ln for s in secs if s.get("multiline") for ln in range(s["line"], s.get("line_end", s["line"]) + 1)}
        on_line = {}
        for s in secs:
            if not s.get("multiline"):
                on_line.setdefault(s["line"], []).append(s)
        for ln, ss in on_line.items():
            if ln in ml or ln > len(lines):
                continue
            old_line = lines[ln - 1]
            new_line = old_line
            first = ss[0]["forms"][0]
            renamed = False
            if R.random() < p_rename and first in new_line:
                new_line = rename_key(new_line, new_line.find(first))
                renamed = new_line != old_line
            if R.random() < p_format and first in new_line:
                new_line = reformat_line(new_line, first)
            if new_line == old_line:
                continue
            line_decoys = [d for d in fdecoys if d["line"] == ln]
            if not all(s["forms"][0] in new_line for s in ss) or \
                    not all(d["value"] in new_line for d in line_decoys if "value" in d):
                continue
            lines[ln - 1] = new_line
            for d in line_decoys:
                if "whole_line" in d:
                    d["whole_line"] = new_line
            stats["renamed" if renamed else "reformatted"] += 1
        # 3b. whole-file flat yaml <-> json (line count kept, labels' strings checked)
        conv, new_suffix = None, None
        body = lines[:-1] if lines and lines[-1] == "" else lines
        if R.random() < p_file and not ml:
            if p.suffix in (".yml", ".yaml"):
                conv, new_suffix = yaml_to_json(body), ".json"
            elif p.suffix == ".json":
                conv, new_suffix = json_to_yaml(body), ".yaml"
        if conv and len(conv) == len(body):
            ok = all(s["forms"][0] in conv[s["line"] - 1] for s in secs if s["line"] <= len(conv)) and \
                 all(d["value"] in conv[d["line"] - 1] for d in fdecoys if "value" in d and d["line"] <= len(conv))
            if ok:
                lines = conv + ([""] if len(lines) > len(body) else [])
                for d in fdecoys:
                    if "whole_line" in d and d["line"] <= len(conv):
                        d["whole_line"] = conv[d["line"] - 1]
                renames[f] = str(Path(f).with_suffix(new_suffix))
                stats["files_converted"] += 1
        # an edit must not stop a file from parsing (the scorer then skips its parse check)
        if score is not None and renames.get(f) is None and p.suffix.lower() in score.PARSED_EXT:
            t_before = "\n".join(before_edits[0])
            if score.parses(p, t_before) and not score.parses(p, "\n".join(lines)):
                lines = before_edits[0]
                for x, y in zip(secs, json.loads(before_edits[1])):
                    x.update(y)
                for x, y in zip(fdecoys, json.loads(before_edits[2])):
                    x.update(y)
                stats["reverted_files"] = stats.get("reverted_files", 0) + 1
        for s in secs:
            if not s.get("multiline") and s["line"] <= len(lines):
                st = lines[s["line"] - 1].find(s["forms"][0])
                if st >= 0:
                    s["start"], s["end"] = st, st + len(s["forms"][0])
        p.write_bytes("\n".join(lines).encode("utf-8", errors="surrogateescape"))
    for f, nf in renames.items():
        if (dst / nf).exists():
            continue
        (dst / f).rename(dst / nf)
        for x in secrets + decoys:
            if x["file"] == f:
                x["file"] = nf
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--only-blind", action="store_true", help="keep the heldout_blind half (tools/heldout_split.py)")
    ap.add_argument("--p-rename", type=float, default=0.6)
    ap.add_argument("--p-format", type=float, default=0.5)
    ap.add_argument("--p-file", type=float, default=0.5)
    a = ap.parse_args()
    R.seed(a.seed)
    if a.dst.exists():
        shutil.rmtree(a.dst)
    a.dst.mkdir(parents=True)
    tot = {}
    n = 0
    for labp in sorted(a.src.glob("*.labels.json")):
        repo = labp.name.removesuffix(".labels.json")
        if a.only_blind and not blind(repo):
            continue
        lab = json.loads(labp.read_text(encoding="utf-8"))
        st = mutate_repo((a.src / repo).resolve(), lab, a.dst / repo, a.p_rename, a.p_format, a.p_file)
        (a.dst / labp.name).write_text(json.dumps(lab, ensure_ascii=False), encoding="utf-8")
        for k, v in st.items():
            tot[k] = tot.get(k, 0) + v
        n += 1
    print(f"{n} repos mutated -> {a.dst}: {tot}")


if __name__ == "__main__":
    main()
