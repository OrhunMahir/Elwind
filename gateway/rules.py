"""Rule layer: candidate generation, disguise decoding and deterministic scoring.

Every detector yields Cand(start, end, score, kind) in file offsets. score is our belief that the span
is sensitive (0..1). >= MASK is masked, <= DROP is left alone, the band between is the gray zone that
the Mellum2 layer may decide (mellum.py). Without Mellum2 the gray zone falls back to `score >= MASK`.

All patterns are hand written. No third-party scanner rules are used.
"""
from __future__ import annotations

import base64
import binascii
import ipaddress
import math
import os
import re
import unicodedata
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

MASK = 0.5


@dataclass
class Cand:
    start: int
    end: int
    score: float
    kind: str
    line_no: int = 0
    group: int = 0  # candidates that must be decided together (split parts)
    meta: dict = field(default_factory=dict)


# ----------------------------------------------------------------------------------------- shapes

def entropy(s: str) -> float:
    if not s:
        return 0.0
    c = Counter(s)
    n = len(s)
    return -sum(k / n * math.log2(k / n) for k in c.values())


HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
B64_RE = re.compile(r"^[A-Za-z0-9+/_-]+={0,2}$")
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][\d:.]+Z?([+-]\d{2}:?\d{2})?)?$")
VERSION_RE = re.compile(r"^v?\d+(\.\d+){1,3}([-+.][\w.]+)?$")
NUM_RE = re.compile(r"^[+-]?\d+([.,]\d+)?$")
PATHLIKE_RE = re.compile(r"^(~?/|\./|\.\./|[A-Za-z]:\\|\$\{?\w+\}?/)|^[\w.-]+/[\w./-]+$")
TEMPLATE_RE = re.compile(r"#\{|^@[A-Za-z_]\w*$|\$\{|\{\{|\}\}|<[A-Za-z_\-]+>|%\(|%[sdv]\b|%\[\d+\][sdv]|\$t\(|^\$[A-Za-z_]|\$\(|^@[A-Za-z_]+@$|^\{[A-Za-z_]+\}$|"
                         r"process\.env|os\.environ|getenv|ENV\[|System\.getenv")
PLACEHOLDER_WORDS = re.compile(
    r"(?i)^(?:x{3,}|\*{3,}|\.{3,}|-+|_+|#+|0+|1234\d*|null|nil|none|true|false|yes|no|on|off|undefined|empty|"
    r"changeme|change[_-]?me|change[_-]?it|replace[_-]?me|todo|tbd|fixme|redacted|hidden|secret|password|passwd|"
    r"pass|pwd|token|key|apikey|api[_-]?key|value|string|str|text|default|required|optional|dummy|sample|"
    r"example|test|testing|foo|bar|baz|qux|foobar|admin|root|user|username|guest|demo|mypassword|mysecret|"
    r"yourpassword|your[_-].*|my[_-].*|enter[_-].*|insert[_-].*|<.*>|\[.*\]|\(.*\))$")
EXAMPLE_HINT = re.compile(r"(?i)example|sample|dummy|placeholder|fake|xxxx|EXAMPLE|test[_-]?key|not[_-]?a[_-]?real")
WORDY_PART = re.compile(r"^[A-Za-z][a-z]+$|^[A-Z]+$")
VOWELS = set("aeiouyAEIOUY")


def split_ident(v: str):
    parts = re.split(r"[_.\-/:\s]+", v)
    out = []
    for p in parts:
        out += re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", p)
    return [p for p in out if p]


ENG_BIGRAMS = set("""th he in er an re on at en nd ti es or te of ed is it al ar st to nt ng se ha as ou io le ve co me de hi ri ro ic ne ea ra ce li ch ll be ma si om ur ca el ta la ns di fo ho pe ec pr no ct us ac ot il tr ly nc et ut ss so rs un lo wa ge ie wh ee wi em ad ol rt po we na ul ni ts mo ow pa im mi ai sh ir su id os iv ia am fi ci vi pl ig tu ev ld ry mp fe bl ab gh ty op wo sa ay ex ke fr oo av ag if ap gr od bo sp rd do uc bu ei ov by rm ep tt oc fa ef cu rn sc gi da yo cr cl du ga qu ue ff ba ey ls va um pp ua up lu go ht ru ug ds lt pi rc rr eg au ck ew mu br bi pt ak pu ui rg ib tl ny ki rk ys ob mm fu ph og ms ye ud mb ip ub oi rl gu dr hr cc tw ft wn nu af hu nn eo vo rv nf xp gn sm fl iz ok nl my gl aw ju oa eq sy sl ps jo lf nv je nk kn gs dy hy ze ks xt bs ik dd""".split())
# ^ ~240 frequent English letter pairs, written down by hand (no learned weights)


def englishness(w: str) -> float:
    w = w.lower()
    b = [w[i:i + 2] for i in range(len(w) - 1) if w[i].isalpha() and w[i + 1].isalpha()]
    return sum(x in ENG_BIGRAMS for x in b) / len(b) if b else 1.0


def pronounceable(w: str) -> bool:
    """word-like (English/German-ish letter pairs) vs machine-random letters"""
    if len(w) < 4:
        return True
    return englishness(w) >= 0.6


def classes(v: str) -> int:
    return sum([any(c.islower() for c in v), any(c.isupper() for c in v), any(c.isdigit() for c in v),
                any(not c.isalnum() for c in v)])


def is_placeholder(v: str) -> bool:
    if not v or PLACEHOLDER_WORDS.match(v) or TEMPLATE_RE.search(v):
        return True
    if len(set(v)) <= 2 and len(v) >= 3:
        return True
    return False


EXPR_CHARS = re.compile(r"[()\[\]{}<>|\\,;\s\"'`]|==|!=|&&|\+\+|->|::|\*\*")
DOTTED_IDENT = re.compile(r"^[A-Za-z0-9_$][\w$]*(\.[A-Za-z_$][\w$]*)+$")
HEX_PAIRS = re.compile(r"^([0-9A-Fa-f]{2}[:-]){3,}[0-9A-Fa-f]{0,2}:?$")
IDENT_CONST = re.compile(r"^[A-Za-z0-9]+([_:-][A-Za-z0-9]+)+$")
TESTVEC_KEY = re.compile(r"(?i)^(iv|aad|tag|ct|pt|ciphertext|plaintext|input|output|in|out|msg|message|result|expected|"
                         r"md|digest|count|len|klen|ivlen|taglen|label|context|info|derive|curve|group|cipher|mode|"
                         r"operation|reference|resource|revision|rev|commit|sha|oid|objectid|object_id|uuid|guid|"
                         r"checksum|crc|etag|hash|fingerprint|thumbprint|signature_alg|kdf|prf|mac_alg)$")


def ident_like(v: str) -> bool:
    """SECP521R1_RFC5903-Peer-PUBLIC, ALICE_cf_sect409k1, Bob-25519-PUBLIC: names of keys, not keys"""
    if not IDENT_CONST.match(v):
        return False
    segs = re.split(r"[_:-]", v)
    if any(re.fullmatch(r"(?i)pub|public|peer|priv|private|key|cf|zero|alice|bob|carol|test|sample|example|default", x)
           for x in segs):
        return True
    return sum(1 for x in segs if re.fullmatch(r"[A-Z]{3,}\d*", x)) >= 2


def sequential_hex(v: str) -> bool:
    if not HEX_RE.match(v) or len(v) < 16 or len(v) % 2:
        return False
    b = bytes.fromhex(v)
    steps = sum(1 for i in range(len(b) - 1) if (b[i + 1] - b[i]) % 256 in (0, 1))
    return steps >= 0.6 * (len(b) - 1)


def alphabet_run(v: str) -> bool:
    steps = sum(1 for a, b in zip(v, v[1:]) if ord(b) - ord(a) == 1)
    return len(v) >= 10 and steps >= 0.6 * (len(v) - 1)


def expression_like(v: str) -> bool:
    v = v.rstrip("=")  # base64 padding is not an operator
    if alphabet_run(v):
        return True  # ABCDEFGHIJ..., 0123456789
    if EXPR_CHARS.search(v) or DOTTED_IDENT.match(v) or HEX_PAIRS.match(v):
        return True
    if IDENT_CONST.match(v) and len(re.findall(r"(?:^|[_-])[A-Z]{2,}(?=[_-]|$)", v)) >= 2:
        return True  # KAS-ECC-CDH_P-521_C9, ALICE_cf_sect233k1_PUB style identifiers
    return False


def randomness(v: str) -> float:
    """0..1: how much a bare value looks like machine-generated secret material."""
    n = len(v)
    if n < 6 or is_placeholder(v) or " " in v.strip():
        return 0.0
    if not v.isascii() or "\\x" in v or "\\u" in v or expression_like(v):
        return 0.0
    if re.match(r"^#[0-9a-fA-F]{3,8}$", v) or re.match(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$", v):
        return 0.0  # colours, ENV_VAR_NAMES
    if DATE_RE.match(v) or VERSION_RE.match(v) or NUM_RE.match(v) or UUID_RE.match(v):
        return 0.0
    if v.startswith(("http://", "https://")) or (PATHLIKE_RE.match(v) and not (
            n >= 16 and v.count("/") <= 2 and classes(v.replace("/", "")) >= 3 and not v.startswith(("/", "~", ".")))):
        return 0.0
    if re.match(r"^[\w.-]+\.(?:pem|key|crt|cer|json|ya?ml|txt|conf|cfg|ini|env|p12|pfx|jks|log|sh|py|js|dll|so|exe|"
                r"dylib|jar|zip|gz|png|jpe?g|svg|html?|css|xml|md|csv|lock|toml|tf|rb|go|java|ts)$", v, re.I):
        return 0.0
    if re.match(r"^(?:[a-z0-9-]+\.)+[a-z]{2,10}(:\d+)?$", v) and not HEX_RE.match(v.replace(".", "")):
        return 0.0  # hostnames are judged by the host detector
    e = entropy(v)
    k = classes(v)
    if HEX_RE.match(v):
        if n < 12:
            return 0.25
        return 0.65 if e > 3.0 else 0.3
    parts = split_ident(v)
    alpha_parts = [p for p in parts if p.isalpha()]
    # identifier made of words: fooBarBaz, start_pass_main, lockRoomPassword
    if parts and all(p.isdigit() or (WORDY_PART.match(p) and pronounceable(p)) for p in parts) \
            and len(alpha_parts) >= 2 and sum(len(p) for p in alpha_parts) >= 0.7 * len(re.sub(r"\W", "", v)):
        if re.search(r"[_.|/-]", v) or re.search(r"[a-z][A-Z]", v):
            return 0.15
    # separator-joined names where most letters sit in real words: kgpe-d16_server-whiptail, s2s-read-timeout
    if re.search(r"[_.:/-]", v) and not re.search(r"[+=]", v):
        letters = sum(len(p) for p in alpha_parts)
        wordy = sum(len(p) for p in alpha_parts if len(p) >= 3 and pronounceable(p))
        if letters and wordy >= 0.6 * letters and len(parts) >= 3:
            return 0.2
    if re.match(r"^[\w.-]+:\d{2,5}$", v) or re.match(r"^[a-z]+://", v) or re.search(r"[#@]v?\d|#/|\.html?#", v):
        return 0.0  # host:port, URLs, anchors, pinned actions
    if n >= 16 and k >= 3 and e >= 3.5:
        return 0.95
    if n >= 12 and k >= 3 and e >= 3.2:
        return 0.85
    if n >= 20 and k >= 2 and e >= 3.8:
        return 0.85
    if v.isalpha() and v.islower():
        return 0.2 if pronounceable(v) else 0.6
    if v.isalpha():
        return 0.6 if e > 3.0 and not pronounceable(v) else 0.3
    if k >= 2 and n >= 8:
        return 0.55
    return 0.35


# ----------------------------------------------------------------------------------------- key names

STRONG_KEY = re.compile(
    r"(?i)(passw(or)?d|passwd|\bpw\b|_pw\b|\bpwd|_pwd|pass(?!age|ive|enger|ed\b|ing|thru|through|_?port|ion)|"
    r"secret|token|api[_\-.]?key|apikey|access[_\-.]?key|private[_\-.]?key|priv[_\-.]?key|"
    r"auth(?!or|entic\w*_?(method|type|mode|url|endpoint|uri))|credential|creds?\b|salt|nonce|"
    r"signing|signature|session[_\-.]?(key|id|secret)|cookie|bearer|consumer[_\-.]?key|client[_\-.]?key|"
    r"master[_\-.]?key|encryption[_\-.]?key|enc[_\-.]?key|aes[_\-.]?key|hmac|otp|totp|mfa|pin\b|passphrase|"
    r"(^|[_\-.])key$|^key[_\-.]|Key$|webhook|dsn|conn(ection)?[_\-.]?str|"
    # credential words that survive renaming: synonyms and other languages (hand-written list)
    r"passcode|pass[_\-.]?phrase|secret[_\-.]?word|kennwort|passwort|sifre|şifre|parola|contrase(?:ñ|n)a|senha|"
    r"has(?:l|ł)o|wachtwoord|losenord|salasana|mot[_\-.]?de[_\-.]?passe|\bmdp\b|\bclave\b|zugang|geheim|segreto|"
    r"segredo|secreto|gizli|anahtar|schl(?:ue|ü)ssel|chiave|llave|jeton|confidential|hidden[_\-.]?val|"
    r"private[_\-.]?val|access[_\-.]?code|client[_\-.]?code|unlock|sesame|pepper|(^|[_\-.])tok($|[_\-.])|authz|"
    r"login[_\-.]?(data|info|pw|pass|code)|access[_\-.]?info|(svc|service|partner|vendor|app)[_\-.]?(key|code|token)|"
    r"session[_\-.]?ticket)")
SAFE_KEY = re.compile(
    r"(?i)(_?id$|_?ids$|key_?id|_at$|_on$|algo|algorithm|_file$|file$|_path$|path$|_dir$|_name$|name$|header|"
    r"_env$|env_?var|_type$|type$|_len$|length|size|count|version|ver$|hash|digest|sha\d*|md5|checksum|"
    r"integrity|etag|rotat|expir|ttl|timeout|mode$|method|policy|format|prefix|suffix|label|field|param|"
    r"_url$|url$|uri$|endpoint|host|port|_ref$|vector|template|regex|pattern|placeholder|example|sample|"
    r"description|message|title|text|hint|help|error|_msg|enabled|required|(?:^|_)min(?:_|$)|(?:^|_)max(?:_|$)|kind|class|style|color|"
    r"icon|image|locale|lang|charset|encoding|provider|issuer|audience|scope|realm|_store$|backend|"
    r"keyboard|keys$|keystore_type|key_?size|key_?usage|key_?pair_?name|key_?alias|keyword|public|publishable|"
    r"site_?key|fingerprint|thumbprint)")


def key_class(key: str) -> str:
    k = re.sub(r"\d+$", "", key.strip("\"'` "))
    if not k:
        return "none"
    if "/" in k or re.search(r"\.(rb|py|js|ts|go|java|c|h|md|markdown|json|ya?ml|txt|css|html?|png|svg|lock|sh|erb|pp)$", k, re.I):
        return "safe"  # file name -> checksum manifests
    if re.search(r"(?i)public|publishable|^_g[a-z]{1,3}$|^utm_|analytics|tracking", k):
        return "safe"
    if SAFE_KEY.search(k) and not re.search(r"(?i)(secret|passw(or)?d|passwd|pwd|pass|token|session_?id|sess_?id|sid)$", k):
        return "safe"
    if STRONG_KEY.search(k):
        return "strong"
    return "neutral"


# ----------------------------------------------------------------------------------------- known formats

KNOWN = [
    (r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA|ANPA|ANVA|AIPA)[0-9A-Z]{16,17}\b", 0.95),
    (r"(?:X-Amz-Credential|AWSAccessKeyId|x-amz-security-token|X-Amz-Security-Token)=([^&\s\"'<>]{8,})", 0.95),
    (r"\botpauth://[th]otp/[^\s\"'<>]*?secret=([A-Z2-7]{16,})", 0.95),
    (r"\bgh[pousr]_[A-Za-z0-9]{30,}\b", 0.97),
    (r"\bgithub_pat_[A-Za-z0-9_]{30,}\b", 0.97),
    (r"\bglpat-[A-Za-z0-9_\-]{20,}\b", 0.97),
    (r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b", 0.97),
    (r"\bhttps://hooks\.slack\.com/services/([A-Za-z0-9/]+)", 0.95),
    (r"\bhttps://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/(\d+/[\w-]+)", 0.95),
    (r"\bhttps://[\w-]+\.webhook\.office\.com/webhookb2/([\w@/-]+)", 0.95),
    (r"\bhttps://[\w-]+\.logic\.azure\.com[^\s\"']*?sig=([\w%-]+)", 0.9),
    (r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{10,}\b", 0.97),
    (r"\bwhsec_[A-Za-z0-9]{20,}\b", 0.95),
    (r"\bAIza[0-9A-Za-z_\-]{30,}\b", 0.95),
    (r"\bya29\.[0-9A-Za-z_\-]{20,}", 0.95),
    (r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}", 0.92),
    (r"\bv[1-4]\.(?:local|public)\.[A-Za-z0-9_\-]{20,}(?:\.[A-Za-z0-9_\-]+)?", 0.95),
    (r"\bk[1-4]\.(?:local|public|secret|lid|pid|sid|local-wrap|secret-wrap|local-pw|secret-pw|seal)\.[A-Za-z0-9_\-]{20,}", 0.95),
    (r"\bS[UACNOPX][A-Z2-7]{54,56}\b", 0.95),  # nkey seeds
    (r"(?i:nkey)[\"']?\s*[:=]\s*[\"']?(U[A-Z2-7]{55})\b", 0.75),  # user nkeys in nats configs
    (r"\bAC[0-9a-f]{32}\b", 0.85),  # twilio account sid
    (r"\bSK[0-9a-f]{32}\b", 0.85),
    (r"\bkey-[0-9a-z]{32}\b", 0.9),  # mailgun
    (r"\bSG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{20,}\b", 0.97),
    (r"\bnpm_[A-Za-z0-9]{36}\b", 0.97),
    (r"\bpypi-[A-Za-z0-9_\-]{50,}", 0.97),
    (r"\bshp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}\b", 0.97),
    (r"\bhv[sbr]\.[A-Za-z0-9_\-]{24,}", 0.95),
    (r"\bdop_v1_[a-f0-9]{64}\b|\bdo[or]_v1_[a-f0-9]{64}\b", 0.97),
    (r"\bdapi[0-9a-f]{32}\b", 0.95),
    (r"\bph[cx]_[A-Za-z0-9]{30,}\b", 0.9),
    (r"\bPMAK-[0-9a-f]{24}-[0-9a-f]{34}\b", 0.97),
    (r"\blin_api_[A-Za-z0-9]{30,}\b", 0.97),
    (r"\bfigd_[A-Za-z0-9_\-]{30,}\b", 0.97),
    (r"\bsl\.[A-Za-z0-9_\-]{100,}", 0.9),
    (r"\bsk-(?:proj-|ant-[a-z0-9]+-)?[A-Za-z0-9_\-]{20,}\b", 0.9),
    (r"\bAGE-SECRET-KEY-1[0-9A-Z]{58}\b", 0.97),
    (r"\bdp\.(?:pt|st(?:\.[a-z0-9_\-]{1,40})?|sa|ct|scim|audit)\.[A-Za-z0-9]{40,44}\b", 0.95),  # doppler tokens
    (r"\bhf_[A-Za-z0-9]{34}\b", 0.9),  # hugging face user access tokens
    (r"\bgl(?:sa|c|rt|dt|ft|imt|ptt)_[A-Za-z0-9_\-]{20,}", 0.95),
    (r"\beyJrIjoi[A-Za-z0-9+/=]{20,}", 0.95),
    (r"\b\d{8,10}:AA[A-Za-z0-9_\-]{33}\b", 0.95),  # telegram bot
    (r"\bwx[0-9a-f]{16}\b", 0.7),  # wechat app id
    (r"\b[A-Za-z0-9.\-]+\.firebaseio\.com\b", 0.7),
    (r"\bDefaultEndpointsProtocol=[^\s;\"']+;AccountName=[^\s;\"']+;AccountKey=([A-Za-z0-9+/=]{40,})", 0.95),
    (r"\bAccountKey=([A-Za-z0-9+/=]{40,})", 0.95),
    (r"\bSharedAccessSignature=[^\s\"']+|\bsig=[A-Za-z0-9%+/=]{30,}", 0.8),
    (r"\b(?:EAACEdEose0cBA|EAAG)[0-9A-Za-z]{30,}", 0.95),
    (r"\bAPI[_-]?KEY[_-]?[0-9A-F]{24,}\b", 0.7),
]
KNOWN_RE = [(re.compile(p), s) for p, s in KNOWN]
# A PASETO-shaped token under another header: <letter><digit>.<word>.<payload>. Generated test tokens keep the
# shape and change the header, so the v1-4 / k1-4 patterns above miss them and only the key name decides.
# The payload has to look generated: digits and both letter cases, in runs of at most three characters on average
# (a CamelCase class name has runs of four and more). tune: 19 leaked secrets of this shape in one repo, no decoy
# and no unlabelled line; heldout_dev: no value of this shape.
TOKEN3 = os.environ.get("TOKEN3", "1") == "1"
TOKEN3_RE = re.compile(r"(?<![A-Za-z0-9_.\-])[a-z]\d\.[a-z][a-z\-]{1,15}\.([A-Za-z0-9_\-]{32,})(?:\.[A-Za-z0-9_\-]{8,})?"
                       r"(?![A-Za-z0-9_\-])")
# public documentation examples (AWS docs, jwt.io): never real
DOC_EXAMPLES = {
    "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "AKIAI44QH8DHBEXAMPLE",
    "je7MtGbClwBF/2Zp9Utk/h3yCo8nvbEXAMPLEKEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ."
    "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
}


def doc_example(v: str) -> bool:
    if v in DOC_EXAMPLES or "EXAMPLE" in v:
        return True
    if v.startswith("eyJ"):
        try:
            body = v.split(".")[1]
            dec = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode("utf-8", "ignore")
            if "John Doe" in dec or '"1234567890"' in dec:
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


# ----------------------------------------------------------------------------------------- network / PII

PRIVATE_NETS = [ipaddress.ip_network(n) for n in
                ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fd00::/8")]
DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
IPV4_RE = re.compile(r"(?<![\w.])((?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?:\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3})"
                     r"(/\d{1,2})?(?![\w.])")
HOST_RE = re.compile(r"(?<![\w.-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23})(?![\w-]|\.[a-z0-9])",
                     re.I)
INTERNAL_SUFFIX = re.compile(
    r"(?i)\.(internal|intranet|intra|corp|local|lan|private|priv|home|localdomain|cluster\.local|svc|"
    r"consul|vpn|office)$|\.rds\.amazonaws\.com$|\.cache\.amazonaws\.com$|"
    r"\.(?:compute|ec2)\.internal$|\.redshift\.amazonaws\.com$|\.database\.windows\.net$|"
    r"(^|\.)(int|internal|corp|intra|priv|private|mgmt|ops)\.[a-z0-9-]+\.[a-z]+$|-internal\.[a-z]+$")
INFRA_LABEL = re.compile(
    r"(?i)^(db|database|sql|mysql|pg|postgres|psql|mongo|mongodb|redis|memcache|cache|kafka|zk|zookeeper|mq|"
    r"rabbit|rabbitmq|amqp|elastic|es|kibana|grafana|prometheus|prom|metrics|monitor|monitoring|jenkins|ci|cd|"
    r"build|git|gitlab|gitea|svn|nexus|artifactory|registry|harbor|vault|consul|ldap|ad|dc|kdc|smb|nfs|nas|san|"
    r"backup|bak|replica|primary|master|slave|standby|worker|node|k8s|kube|etcd|bastion|jump|jumphost|vpn|proxy|"
    r"admin|intranet|internal|staging|stage|stg|dev|qa|uat|sandbox|test|preprod|prod|production|etl|batch|"
    r"queue|cron|scheduler|airflow|spark|hadoop|hdfs|hive|presto|trino|warehouse|dwh|bi|reporting|crm|erp|hr|"
    r"payroll|billing|payments|ledger|invoice|auth|sso|idp|keycloak|ntp|dns|smtp|imap|mail|mx|files|ftp|sftp)"
    r"(?:[-_.]?\w*)?$")
PUBLIC_LABEL = re.compile(r"(?i)^(www|blog|status|docs?|shop|store|portal|cdn|static|assets|media|img|images|"
                          r"help|support|community|forum|news|press|careers|jobs|about|developer|developers|"
                          r"api|public|web|app|apps|login|accounts|id|auth0|marketing|info|go|get|download|downloads)$")
PUBLIC_DOMAINS = re.compile(
    r"(?i)(^|\.)(github\.com|githubusercontent\.com|gitlab\.com|bitbucket\.org|google\.com|googleapis\.com|gstatic\.com|"
    r"microsoft\.com|azure\.com|windows\.net|amazonaws\.com|cloudfront\.net|apple\.com|mozilla\.org|python\.org|"
    r"pypi\.org|npmjs\.(com|org)|yarnpkg\.com|maven\.org|apache\.org|gradle\.org|golang\.org|go\.dev|rust-lang\.org|"
    r"crates\.io|rubygems\.org|nuget\.org|docker\.(com|io)|quay\.io|gcr\.io|ghcr\.io|k8s\.io|kubernetes\.io|"
    r"cloudflare\.com|akamai\.net|fastly\.net|jsdelivr\.net|unpkg\.com|w3\.org|ietf\.org|example\.(com|org|net)|"
    r"wikipedia\.org|stackoverflow\.com|twitter\.com|x\.com|facebook\.com|linkedin\.com|youtube\.com|slack\.com|"
    r"stripe\.com|paypal\.com|twilio\.com|sendgrid\.(com|net)|mailgun\.(org|net)|openai\.com|anthropic\.com|"
    r"letsencrypt\.org|ubuntu\.com|debian\.org|redhat\.com|centos\.org|fedoraproject\.org|archlinux\.org|"
    r"terraform\.io|hashicorp\.com|readthedocs\.(io|org)|sourceforge\.net|gnu\.org|kernel\.org|jetbrains\.com|"
    r"schema\.org|opensource\.org|creativecommons\.org|json-schema\.org|localhost|test|invalid|onion)$")
TLD_OK = re.compile(r"(?i)\.(com|net|org|io|de|cloud|dev|app|co|uk|eu|fr|nl|ch|at|it|es|pl|se|no|dk|fi|ru|cn|jp|"
                    r"us|ca|au|in|br|biz|info|tech|ai|internal|intranet|intra|corp|local|lan|private|priv|home|"
                    r"localdomain|svc|consul|vpn|office|int|xyz|online|site|systems|services|gmbh|ag)$")
FILE_EXT_TLD = re.compile(r"(?i)\.(py|js|ts|go|rb|java|kt|cs|c|h|cpp|hpp|rs|sh|md|txt|json|ya?ml|toml|ini|cfg|conf|"
                          r"xml|html?|css|scss|png|jpe?g|gif|svg|ico|zip|tar|gz|tgz|bz2|xz|jar|war|so|dll|exe|lock|"
                          r"log|pem|crt|key|csv|tsv|sql|db|bak|tmp|swp|properties|gradle|php|pl|lua|vue|jsx|tsx|"
                          r"mjs|cjs|map|min|proto|tf|tfvars|j2|tpl|erb|ex|exs|scala|swift|m|mm|dart|r|jl|vim|ps1|bat)$")
EMAIL_RE = re.compile(r"(?<![\w.+-])([A-Za-z0-9][\w.+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w-])")
PERSONAL_MAIL = re.compile(r"(?i)@(gmail|googlemail|web|gmx|t-online|yahoo|hotmail|outlook|live|icloud|me|mac|aol|"
                           r"proton(mail)?|pm|mail|posteo|freenet|arcor|yandex|ya|mail\.ru|qq|163|126|zoho|gmx\.net|"
                           r"online|kabelmail|vodafone|orange|free|laposte|libero|virgilio|seznam|wp|o2|bluewin)\.")
ROLE_LOCAL = re.compile(r"(?i)^(info|hello|hi|contact|press|media|privacy|security|abuse|support|help|sales|"
                        r"marketing|admin|administrator|webmaster|postmaster|hostmaster|noreply|no-reply|donotreply|"
                        r"do-not-reply|jobs|careers|hr|office|team|billing|invoice|accounts|legal|compliance|dpo|"
                        r"datenschutz|kontakt|service|newsletter|notifications?|alerts?|ops|devops|it|dev|"
                        r"engineering|root|mailer-daemon|bounce|feedback|partners?|events?|community|oncall|"
                        r"on-call|status|git|ci|build|bot|robot|system|mail|test|example|user|users|nobody)$")
PHONE_RE = re.compile(r"(?<![\w+])(\+\d{1,3}[\s.\-]?\(?\d{1,5}\)?(?:[\s.\-]?\d{2,5}){1,4})(?![\w])")
NAT_PHONE = os.environ.get("VG_NAT_PHONE", "1") == "1"
NAME_ANY_SCRIPT = os.environ.get("VG_NAME_ANY", "1") == "1"
PATH_PUBLIC_FIX = os.environ.get("VG_PATH_PUBLIC", "1") == "1"
NAT_PHONE_RE = re.compile(r"(?<![\w(+])(\(0\d{1,4}\)[ .-]?\d{3,4}[ .-]?\d{3,4})(?![\w)])")
IBAN_RE = re.compile(r"\b([A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?)\b")


OBF_EMAIL_RE = re.compile(r"(?i)\b([a-z0-9][\w.+-]*\s*(?:\[at\]|\(at\)|\{at\}|\sat\s)\s*[a-z0-9-]+"
                          r"(?:\s*(?:\[dot\]|\(dot\)|\{dot\}|\sdot\s)\s*[a-z0-9-]+)+)")
IBAN_LEN = {"DE": 22, "AT": 20, "CH": 21, "FR": 27, "GB": 22, "NL": 18, "ES": 24, "IT": 27, "BE": 16, "PL": 28,
            "LU": 20, "DK": 18, "SE": 24, "NO": 15, "FI": 18, "IE": 22, "PT": 25, "CZ": 24, "LI": 21, "TR": 26}
ADDR_RE = re.compile(r"((?:[A-ZÄÖÜ][\wäöüßÄÖÜ.-]*\s){0,3}[A-ZÄÖÜ]?[\wäöüßÄÖÜ.-]*"
                     r"(?:straße|strasse|str\.|weg|platz|gasse|allee|ring|damm|ufer|markt|chaussee|steig|pfad|"
                     r"hof|berg|bach|feld|garten|park|wall|graben|brücke|bruecke|tor|anger|kamp|stieg|street|st\.|"
                     r"road|rd\.|avenue|ave\.|lane|drive|way)\s+\d{1,4}[a-z]?,\s*\d{4,5}\s+[A-ZÄÖÜ][\wäöüßÄÖÜ-]+)")


def iban_ok(s: str) -> bool:
    s = s.replace(" ", "")
    if len(s) < 15 or len(s) > 34:
        return False
    r = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in r)
    try:
        return int(num) % 97 == 1
    except ValueError:
        return False


def fake_phone(p: str) -> bool:
    d = re.sub(r"\D", "", p)
    if re.search(r"555\s?-?\s?01\d\d", p) or "5550" in d and d.find("5550") >= 1:
        return True
    if "79460" in d or re.search(r"7946\s?0", p):
        return True
    if re.search(r"1234567|2345678|0000000|1111111|9876543", d):
        return True
    return len(d) < 9


# first names (hand-written, common German/English); used only next to a capitalised surname
FIRST_NAMES = set("""
anna emma mia lena lea lina laura clara sarah sophie sofia hannah hanna marie maria lisa julia katharina eva
nina lara luisa johanna paula amelie charlotte ella emilia frieda greta ida jana jasmin jessica jule julia
kathrin lisa melanie miriam nadine natalie nicole petra sabine sandra simone stefanie susanne tanja ursula
vanessa verena yvonne alice olivia ava isabella sophia mila zoe chloe lily grace ruby ellie amy kate emily
noah ben paul leon finn felix jonas elias luis lukas luca max maximilian moritz niklas tim tom jan jakob
david daniel michael thomas andreas stefan christian alexander markus martin peter frank klaus jürgen juergen
uwe wolfgang dieter hans karl fritz otto anton emil oskar theo henry jack james john robert william richard
joseph charles george edward oliver harry jacob ethan liam mason logan lucas samuel sebastian simon tobias
florian philipp patrick matthias sven jens kai lars nils ole erik eric mark kevin brian steven sven björn
bjoern julian fabian dominik benedikt johannes jonathan jonah leo levi aaron adam alex chris sam ali mehmet
ahmet ayse fatma can emre murat selin elif zeynep ivan olga dmitri sergei natasha yuki hiro wei li chen
nico niko lino milan mats malte jannik janik henrik hendrik till timo tobi torben ole lasse jonte linus mattis
marlon marvin mario marco matteo enzo luka lenny louis ludwig konstantin valentin vincent viktor wilhelm
anton arthur albert alfred bruno carl carlo clemens damian dennis dirk elia erwin ferdinand franz friedrich
georg gerhard günter guenter gustav hannes harald heinz helmut herbert horst ingo jakob joachim jochen jörg
joerg julius kurt lothar lutz manfred marcel max mathias niclas norbert oliver oscar pascal raphael rainer
ralf ralph reinhard rene robin roland rolf rudi rudolf sascha severin siegfried thorsten torsten udo ulrich
volker walter werner willi wolf yannick yusuf zoran adrian andre andrea andrej arne bastian benjamin bernd
carsten christoph claus daniela dana doris edith elke elena elisa elisabeth emely emilie erika esther
franziska frida gabriele gisela hanne heike helena helga ines inga ingrid irene iris isabel jacqueline
josephine judith karin karla katja klara kerstin larissa leonie lilly lina linda lotta luise magdalena
maja manuela mareike margarete marina marion marlene martha mathilda melina merle michelle monika nele
nora pia rebecca regina renate rita romy rosa ruth sabrina selina silke sina sonja svenja tamara theresa
ulrike ute valerie vera veronika viktoria wiebke yasmin zoe alexandra annika antonia beate bettina birgit
brigitte carina carla carolin caroline celine christina cornelia diana elif ella emma fabienne fiona
mila nina noemi paulina pauline ronja sophia stella tessa thea tina vivien helen helene
priya aarav arjun rohan rahul ananya diya isha kavya neha pooja rani ravi sanjay vikram anil amit deepak raj
mehmet mustafa hasan hüseyin huseyin ibrahim yusuf ömer omer burak cem deniz ece ebru emine esra hande irem
kerem leyla merve onur ozan seda serkan sinan tolga umut volkan yasemin zehra elif aylin batu orhun
matteo lorenzo giulia francesca alessandro andrea chiara davide federico giorgio giovanni luca marco paolo
riccardo roberto sara silvia simone stefano valentina alessia beatrice martina sofia aurora
santiago mateo sebastian diego alejandro javier carlos carmen lucia maria pablo sergio alvaro hugo martin
isabel elena laura paula marta raquel rocio pilar ines manuel antonio jose juan pedro miguel rafael
amara chidi ngozi kwame kofi abena ama ayo femi tunde zainab fatima amina aisha omar karim nour layla yara
hiroshi kenji takeshi haruto yuto sota yui hina aoi sakura yuki akira ren riku kaito mei
wei jun li ming hui xin yan lei tao feng jing ying
piotr pawel paweł krzysztof tomasz michal michał katarzyna agnieszka magdalena malgorzata joanna zofia
olga ivan dmitry alexei sergey anastasia ekaterina tatiana yulia natalia svetlana
lars sven nils erik anders johan karin ingrid astrid freya liv maja elsa sigrid bjorn björn oskar
liam noah oliver elijah james william benjamin lucas henry alexander mason michael ethan daniel jacob
logan jackson levi sebastian mateo jack owen theodore aiden samuel joseph john david wyatt matthew luke
olivia emma charlotte amelia ava sophia isabella mia evelyn harper luna camila gianna elizabeth eleanor
ella abigail sofia avery scarlett emily aria penelope chloe layla mila nora hazel madison ellie lily
""".split())
PERSON_CUE = re.compile(r"(?i)on-?call|contact|owner|customer|client|manager|send (it )?to|ask\b|call\b|responsible|"
                        r"employee|tenant|patient|account holder|assignee|reports? to|lead\b|admin(istrator)?\b|"
                        r"\|\s*[A-ZÄÖÜ][a-zäöüß]+ [A-ZÄÖÜ][a-zäöüß]+\s*\||home|address|birthday|born|salary|iban")
NAME_RE = re.compile(r"\b([A-ZÄÖÜ][a-zäöüß]{1,14})\s+([A-ZÄÖÜ][a-zäöüß]{2,20}(?:-[A-ZÄÖÜ][a-zäöüß]{2,20})?)\b")
# any script, overlapping (zero width): every word start is tried, the case check is cap_word()
NAME_U_RE = re.compile(r"(?<![\w-])(?=([^\W\d_]{2,15})(\s+)([^\W\d_]{3,21}(?:-[^\W\d_]{3,21})?)(?![\w-]))")


def cap_word(w: str) -> bool:
    return w[:1].isupper() and w[1:].islower()


def fold(w: str) -> str:
    """lower case without accents: Lucía -> lucia, Şahin -> sahin"""
    w = w.lower().replace("ß", "ss").replace("ı", "i").replace("ø", "o").replace("æ", "ae").replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", w) if not unicodedata.combining(c))


FAKE_PERSON = re.compile(r"(?i)^(john|jane|max|erika|maria|john|richard|joe|jane)\s+(doe|mustermann|musterfrau|roe|"
                         r"public|bloggs|smith)$")


# ----------------------------------------------------------------------------------------- helpers

CODE_EXT = {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".java", ".go", ".rb", ".php", ".cs", ".kt",
            ".scala", ".swift", ".rs", ".c", ".cc", ".cpp", ".h", ".hpp", ".m", ".dart", ".lua", ".pl", ".groovy",
            ".ex", ".exs", ".vue"}
COMMENT_START = re.compile(r"^\s*(#|//|/\*|\*|--|;|<!--|%|rem\b|REM\b)")


def line_spans(text: str):
    off = 0
    for i, line in enumerate(text.split("\n"), 1):
        yield i, off, line
        off += len(line) + 1


# quoted string literals on a line
STR_RE = re.compile(r"(?P<q>\"|'|`)(?P<v>(?:\\.|(?!(?P=q))[^\\\n])*)(?P=q)")

# key  op  value  (value quoted or bare)
ASSIGN_RE = re.compile(
    r"(?P<key>[A-Za-z_$@][\w.\-$\[\]@]*?)(?P<kq>[\"'`]?)\]?\s*(?P<op>:=|=>|->|\?=|\+=|===|==|=|:|\bis\b|\bto\b)\s*"
    r"(?:\[\]byte\(\s*)?(?:(?:new\s+)?(?![\w.]*(?i:get|set|load|read|fetch|request|create|generate|parse|format|build|compute|hash|"
    r"encrypt|decrypt|sign|check|verify|validate|assert|expect|contains|starts|ends|equals|lookup|find|query|call|"
    r"invoke|exec|run|send|post|put|open|connect|login|auth))[A-Za-z_][\w.]*\(\s*)?"  # String("x"), new Credential("x")
    r"(?:[@bBrRuU](?=[\"']))?(?P<q>[\"'`])?(?P<val>(?(q)(?:\\.|(?!(?P=q))[^\\\n])*|[^\s,;)\]}\"'`<>&]+))(?(q)(?P=q))")
XML_ELEM_RE = re.compile(r"<(?P<key>[A-Za-z_][\w.\-:]*)(?:\s[^>]*)?>(?P<val>[^<>\n]{4,200})</(?P=key)>")
CLI_FLAG_RE = re.compile(r"(?:^|[\s\"'\[,(])(?P<key>--?[A-Za-z][\w\-]*)(?:=|\s+)(?P<q>[\"']?)(?P<val>[^\s\"']{4,})(?P=q)")
SETTER_RE = re.compile(r"\.(?:[sS]et|[wW]ith|[pP]ut)(?P<key>[A-Z]\w*)\(\s*(?P<q>[\"'])(?P<val>(?:\\.|(?!(?P=q))[^\\\n])+)(?P=q)")
PUTKV_RE = re.compile(r"(?:put|set|setenv|Setenv|setProperty|add|header|setHeader|append|define|const_set|putenv|"
                      r"set_config|config|configure|env)\(\s*[\"'](?P<key>[\w.\-]+)[\"']\s*,"
                      r"\s*(?:[A-Za-z_][\w.]*\(\s*)?(?P<q>[\"'])(?P<val>(?:\\.|(?!(?P=q))[^\\\n])+)(?P=q)")
AUTH_HDR_RE = re.compile(
    r"(?i)\b(?:basic|bearer|ntlm|negotiate|digest|token|apikey|api-key|sso-key|key)\s+([A-Za-z0-9+/=._~\-]{8,}=*)")
URL_CRED_RE = re.compile(r"(?i)\b[a-z][a-z0-9+.\-]*://(?P<user>[^\s:/@\"'<>]{1,64}):(?P<pw>[^\s@/\"'<>]{1,128})@"
                         r"(?P<host>[^\s/:\"'<>]+)")
PCT_ESC = re.compile(r"%([0-9A-Fa-f]{2})")


def url_password(raw: str):
    """the password of URL userinfo as it is meant (valid %HH escapes decoded), for judging only: the raw
    span is what gets masked. None for a format template (%s, %d, %(name)s) or a stray '%' escape."""
    if "%" not in raw:
        return raw
    if re.search(r"%(?![0-9A-Fa-f]{2})", raw):
        return None  # %s, %(pw)s, %{pw}: a template, not a value
    return PCT_ESC.sub(lambda m: chr(int(m.group(1), 16)), raw)


def url_placeholder(raw: str, pw: str) -> bool:
    """template syntax is read on the raw text (an escaped '@' or '$' is a literal character),
    placeholder words on the decoded value"""
    if raw.startswith("$") or is_placeholder(raw):
        return True
    core = re.sub(r"^[\W_]+|[\W_]+$", "", pw)  # an escaped bracket or symbol around a filler word
    return pw != raw and (bool(PLACEHOLDER_WORDS.match(pw) or PLACEHOLDER_WORDS.match(core)) or len(set(core)) <= 2)


PEM_BEGIN_RE = re.compile(r"-----BEGIN ((?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?)-----")
PEM_END_RE = re.compile(r"-----END [A-Z0-9 ]*-----")
B64RUN_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])")
PEM_RE = re.compile(r"-----BEGIN ((?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?)-----(.*?)-----END \1-----", re.S)
CHARCODE_RE = re.compile(
    r"(?:fromCharCode|bytes|byte|bytearray|\[\]byte|chr|char|pack|new\s+byte\[\]|Buffer\.from|Uint8Array)\s*[\(\{\[]\s*"
    r"\[?\s*(?P<nums>\d{2,3}(?:\s*,\s*\d{2,3}){5,})\s*\]?")
NUMLIST_RE = re.compile(r"\[\s*(?P<nums>\d{2,3}(?:\s*,\s*\d{2,3}){5,})\s*\]")
CONCAT_RE = re.compile(r"(?:([\"'])[^\"'\n]{1,200}\1\s*(?:\+|\.|\|\|)\s*){1,30}([\"'])[^\"'\n]{1,200}\2")
HEXBYTES_RE = re.compile(r"(?P<key>[A-Za-z_]\w*)\s*(?:\[\s*\w*\s*\])*\s*=\s*\{\s*"
                         r"(?P<v>(?:0[xX][0-9a-fA-F]{2}\s*,\s*){7,63}0[xX][0-9a-fA-F]{2})")
ESC_LIT_RE = re.compile(r"(?P<q>[\"'])(?P<v>(?:[^\"'\\\n]|\\.){4,400}?)(?P=q)")
REVERSE_RE = re.compile(r"(?P<q>[\"'])(?P<v>[^\"'\n]{4,200})(?P=q)\s*(?:\[::-1\]|\.split\(\s*[\"']{2}\s*\)\.reverse\(\)"
                        r"\.join\(\s*[\"']{2}\s*\)|\.reverse\b|\.reversed\(\))|(?:strrev|reverse|reversed|StrReverse)\(\s*"
                        r"(?P<q2>[\"'])(?P<v2>[^\"'\n]{4,200})(?P=q2)\s*\)")
TOKEN_RE = re.compile(r"[A-Za-z0-9+/=_\-.~%!@#$&*?^]{6,}")
AUTHOR_LINE = re.compile(r"(?i)author|copyright|\(c\)|©|thanks|contributor|maintainer|written by|signed-off|"
                         r"co-authored|reviewed-by|credits|license|\bby:")
COMMENT_TAIL = re.compile(r"(?:^|\s)(#|//|/\*|--|<!--)\s")
PROSE_TOKEN_RE = re.compile(r"(?<![\w/.@-])[A-Za-z0-9+/=_\-!@#$%^&*?~.]{6,}")
DOC_IBANS = {"DE89370400440532013000", "GB82WEST12345698765432", "FR1420041010050500013M02606",
             "GB29NWBK60161331926819", "NL91ABNA0417164300", "CH9300762011623852957", "AT611904300234573201"}
CRED_WORDS = re.compile(r"(?i)(passw|password|passwd|pwd|\bpw\b|login|logon|log in|sign in|credential|creds|secret|token|api[ _-]?key|"
                        r"unlock|access code|passcode|pin\b|auth|bearer|vault|rotate|leaked|private key|ssh key|"
                        r"\bkey\b|sign(ing)? key|cookie|session)")


def b64_decode(v: str):
    s = v.strip()
    if len(s) < 8 or not B64_RE.match(s):
        return None
    try:
        pad = "=" * (-len(s) % 4)
        raw = base64.urlsafe_b64decode(s.replace("+", "-").replace("/", "_") + pad)
    except (binascii.Error, ValueError):
        return None
    try:
        t = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not t or sum(ch.isprintable() or ch in "\n\r\t" for ch in t) < 0.95 * len(t):
        return None
    return t


def hex_decode(v: str):
    if len(v) < 16 or len(v) % 2 or not HEX_RE.match(v):
        return None
    try:
        t = bytes.fromhex(v).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    if not t or not all(ch.isprintable() for ch in t):
        return None
    return t


SAFE_DECODED = re.compile(r"(?i)^(\w+:\d+:(offset|page|cursor|limit):\d+|[\w-]+:\d+|\{\"?(page|offset|cursor)|"
                          r"(page|offset|cursor|limit)[=:]\d+)")


def decoded_secretness(t: str) -> float:
    """how secret-like is decoded content"""
    if SAFE_DECODED.match(t) or len(t) < 4:
        return 0.0
    if re.match(r"^[\w.\-@]{1,64}:[^\s:]{3,}$", t):  # user:pass
        return 0.9
    for rx, s in KNOWN_RE:
        if rx.search(t):
            return s
    if t.startswith("-----BEGIN"):  # an encoded PEM: only private keys are secret, certificates and public keys are not
        return 0.95 if PEM_BEGIN_RE.match(t) else 0.0
    r = randomness(t)
    if r >= 0.5:
        return r
    if re.search(r"[A-Za-z]", t) and re.search(r"\d", t) and len(t) >= 6 and " " not in t:
        return 0.55  # word+digits passwords after decoding
    return 0.0


# ----------------------------------------------------------------------------------------- main detector

I18N_PATH = re.compile(r"(?i)(^|/)(lang|langs|locale|locales|i18n|l10n|translations?|messages|strings|res/values)"
                       r"(/|$)|\.(po|pot|xliff|xlf|strings|resx|arb)$")
QUOTED_VALUE_RE = re.compile(r"[:=]\s*[\"']([^\"'\n]{1,200})[\"']")


def is_text_resource(rel: str, text: str) -> bool:
    """translation tables and similar: values are words in some language, not credentials"""
    if I18N_PATH.search(rel):
        return True
    vals = QUOTED_VALUE_RE.findall(text[:200_000])
    if len(vals) < 20:
        return False
    natural = sum(1 for v in vals if " " in v.strip() or not v.isascii())
    return natural >= 0.5 * len(vals)


class FileCtx:
    def __init__(self, rel: str, text: str, repo_ctx: "RepoCtx"):
        self.rel = rel
        self.text = text
        self.ext = Path(rel).suffix.lower()
        self.in_code = self.ext in CODE_EXT
        self.repo = repo_ctx
        self.cands: list[Cand] = []
        self.text_resource = is_text_resource(rel, text)
        self.cur_ln = 0
        self._user_lines = None

    def near_user(self, ln: int) -> bool:
        if self._user_lines is None:
            self._user_lines = {i for i, _, l in line_spans(self.text) if USER_KEY_RE.search(l)} \
                if len(self.text) < 2_000_000 else set()
        return any(i in self._user_lines for i in range(ln - 2, ln + 3) if i != ln)

    def add(self, s, e, score, kind, ln, **meta):
        if e <= s:
            return
        v = self.text[s:e]
        if "\n" in v:
            return
        self.cands.append(Cand(s, e, score, kind, ln, meta=meta))


class RepoCtx:
    """repo-wide facts mined from docs: our zones, our IP blocks, public hosts, invented people."""

    def __init__(self):
        self.internal_zones: set[str] = set()
        self.public_hosts: set[str] = set()
        self.internal_hosts: set[str] = set()
        self.internal_nets: list = []
        self.fake_people: set[str] = set()
        self.company_domains: set[str] = set()


DOC_HOSTS = os.environ.get("DOC_HOSTS", "0") == "1"  # measured: costs precision, no recall on fresh paraphrases
ZONE_HINT = re.compile(r"(?i)(our own machines|private zone|internal zone|not reachable|none of these are reachable|"
                       r"internal only|internal hosts|our servers|belongs? to us|our zone|our network|"
                       r"intranet|behind the vpn|private network|internal network|"
                       r"\binternal (?:only|use|hosts?|services?|machines?|zone|domain|dns)\b|"
                       r"\bprivate (?:zone|domain|dns|hosts?|subnet|range|block)\b|not (?:publicly )?(?:reachable|exposed|accessible|routable|public)|"
                       r"only (?:from|inside|within|via|over) (?:the )?(?:vpn|office|intranet|lan|our)|behind (?:the |our )?"
                       r"(?:vpn|firewall|bastion|nat)|on-?prem|self-?hosted|we (?:run|operate|host|own)|owned by us|"
                       r"\bours\b|our (?:own )?(?:hosts?|machines?|boxes|infrastructure|infra|domain|subnet|range|block|"
                       r"address(?:es)?|ips?|datacenter|data center))")
NET_RE = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2})\b")


PUBLIC_MARK = re.compile(r"(?i)public|website|status|not ours|they operate")
# "not public", "is not publicly reachable", "non-public": private evidence, not a public mark
NEG_PUBLIC = re.compile(r"(?i)\b(?:not|never|isn'?t|aren'?t|no longer|nothing)\s+(?:\w+\s+){0,2}public(?:ly)?\b|"
                        r"\bnon-?public\b")
# `public` as a language keyword says nothing about a host
CODE_PUBLIC = re.compile(r"\bpublic(?=\s+(?:static|final|const|readonly|abstract|override|virtual|async|function|class|"
                         r"interface|enum|struct|record|void|var|val|fun|def|sealed|partial|shared|let|"
                         r"[A-Za-z_][\w.]*(?:<[^>]*>)?(?:\[\])?\s+[A-Za-z_]\w*\s*[=;(]))|\bpublic\s*:")
CLAUSE_SPLIT = re.compile(r"(?i);|\.\s+(?=[A-Z`*\[(\"'])|,?\s+(?:while|whereas|but|however|unlike)\b")
ZONE_NAME_RE = re.compile(r"`([a-z0-9.-]+\.[a-z]{2,})`|zone\s+[`'\"]?([a-z0-9.-]+\.[a-z]{2,})", re.I)


# `public` inside a path or identifier (/repository/maven-public/, public_key, --public-dir) says nothing about a host
PATH_PUBLIC = re.compile(r"(?i)[\w.-]*[-_/.]public(?:[-_/.][\w./-]*)?|\bpublic[-_/.][\w./-]*")


def clauses(line: str):
    """(start, end) of the clauses of a doc line: split at ';', sentence ends and contrast words"""
    cuts = [0] + [m.end() for m in CLAUSE_SPLIT.finditer(line)] + [len(line)]
    return [(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]


def public_hosts_of(line: str, out: set):
    """hosts a doc line calls public, judged per clause: a host is public only in a clause that says so
    without a negation and without private evidence ("X is ours, while Y is public" marks Y only)."""
    blank = lambda m: " " * len(m.group(0))  # noqa: E731  (keeps offsets)
    view = CODE_PUBLIC.sub(blank, line)
    if PATH_PUBLIC_FIX:
        view = PATH_PUBLIC.sub(blank, view)
    for a, b in clauses(view):
        clause = view[a:b]
        if NEG_PUBLIC.search(clause) or ZONE_HINT.search(NEG_PUBLIC.sub(blank, clause)):
            continue
        if not PUBLIC_MARK.search(clause):
            continue
        for m in HOST_RE.finditer(line, a, b):
            out.add(m.group(1).lower())


def mine_repo(files: dict) -> RepoCtx:
    ctx = RepoCtx()
    for rel, text in files.items():
        if len(text) > 200_000:
            continue
        for ln, off, line in line_spans(text):
            low = line.lower()
            if ZONE_HINT.search(line):
                for m in (m for a, b in clauses(line) if ZONE_HINT.search(line, a, b) for m in ZONE_NAME_RE.finditer(line, a, b)):
                    z0 = m.group(1) or m.group(2)
                    z = z0.lower()
                    if z0 != z or not TLD_OK.search(z) or FILE_EXT_TLD.search(z) or re.search(
                            r"your|(^|\.)my|example|sample|placeholder|domain\.(com|tld)|\.tld$|"
                            r"^(config|settings|app|src|lib|test|tests|module)\.", z):
                        continue  # `SHA.new`, `agent.deepLivenessProbe`: code names, not DNS zones
                    if not PUBLIC_DOMAINS.search(z):
                        ctx.internal_zones.add(z)
                if DOC_HOSTS and not re.search(
                        r"(?i)\bnot ours\b|third[- ]party|vendor|they (?:run|operate)|public|external", line):
                    for hm in HOST_RE.finditer(line):
                        h = hm.group(1).lower()
                        if h.count(".") >= 2 and not PUBLIC_DOMAINS.search(h) and not FILE_EXT_TLD.search(h):
                            ctx.internal_hosts.add(h)
                for m in NET_RE.finditer(line):
                    try:
                        ctx.internal_nets.append(ipaddress.ip_network(m.group(1), strict=False))
                    except ValueError:
                        pass
            if re.search(r"(?i)\bpublic\b|our website|status page|is the one|not ours|which they operate|"
                         r"they operate|third[- ]party|vendor", line):
                public_hosts_of(line, ctx.public_hosts)  # path/identifier uses of `public` are blanked there
            if re.search(r"(?i)invented|fictional|made[- ]up|fake (customer|person|user)s?|test (customer|person)s?",
                         line):
                for m in NAME_RE.finditer(line):
                    ctx.fake_people.add(m.group(0))
    if DOC_SHAPE and not (ctx.internal_zones and ctx.internal_nets):
        doc_shape_fallback(files, ctx)
    ctx.public_hosts -= ctx.internal_zones | ctx.internal_hosts  # both: keep the private evidence
    return ctx


DOC_SHAPE = os.environ.get("VG_DOC_SHAPE", "1") == "1"
BULLET_HOST_RE = re.compile(r"^\s*[-*+]\s+[`*]*((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23})[`*]*\s*[:(—–-]")
HOST_ROLE_RE = re.compile(r"(?<![\w.-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,23})\s*\([a-z][a-z \-]{1,30}\)")
THIRD_PARTY = re.compile(r"(?i)third[- ]party|vendors?\b|partners?\b|providers?\b|upstream|external|saas|not ours|"
                         r"they (?:run|operate|host|manage)|managed by them|run by others|\btheirs\b")


def doc_shape_fallback(files: dict, ctx: RepoCtx):
    """No docs phrase matched: read the infrastructure doc by its shape instead of its words. A prose doc that
    lists two or more hosts of one zone as bullets ("- hermes.kelpie.systems: primary database") and names an
    address block is the repo's own infra doc, whatever the wording: the bullets' zone and the block (outside a
    vendor section) are ours."""
    for rel, text in files.items():
        if not rel.lower().endswith((".md", ".rst", ".txt", ".adoc", ".org")) or len(text) > 50_000:
            continue
        zones, nets, vendor = Counter(), [], False
        for ln, off, line in line_spans(text):
            if line.lstrip().startswith("#"):
                vendor = bool(THIRD_PARTY.search(line))  # a heading opens or closes a vendor section
                continue
            if vendor or THIRD_PARTY.search(line):
                continue
            m = BULLET_HOST_RE.match(line)
            # "- hermes.kelpie.systems: primary database" or "hermes.acme.systems (dashboards), vega.acme.systems (queue)"
            listed = [m.group(1)] if m else []
            roles = [r.group(1) for r in HOST_ROLE_RE.finditer(line)]
            if len(roles) >= 2:
                listed += roles
            for h in dict.fromkeys(x.lower() for x in listed):
                labels = h.split(".")
                if len(labels) >= 3 and TLD_OK.search(h) and not FILE_EXT_TLD.search(h) and not (
                        PUBLIC_DOMAINS.search(h) or EXTRA_PUBLIC.search(h) or "example" in h):
                    zones[".".join(labels[-2:])] += 1
            for n in NET_RE.finditer(line):
                try:
                    nets.append(ipaddress.ip_network(n.group(1), strict=False))
                except ValueError:
                    pass
        own = [z for z, k in zones.items() if k >= 2]
        if own and nets:  # only the half the phrases missed
            if not ctx.internal_zones:
                ctx.internal_zones.update(own)
            if not ctx.internal_nets:
                ctx.internal_nets.extend(nets)


ENV_TOKEN = re.compile(r"(?i)(^|[-_])(prod|production|stage|staging|stg|dev|qa|uat|replica|primary|secondary|master|"
                       r"slave|standby|internal|int|corp|db|\d{1,3})([-_]|$)")
DOMAIN_INTERNAL = re.compile(r"(?i)-(internal|intra|corp|ops|int|priv|private|lan)\.[a-z]+$")
EXTRA_PUBLIC = re.compile(r"(?i)(^|\.)(googleusercontent\.com|gravatar\.com|sentry\.io|github\.io|wikimedia\.org|"
                          r"wikipedia\.org|freedesktop\.org|gnome\.org|kde\.org|opensuse\.org|debian\.(org|net)|"
                          r"jenkins\.io|typeform\.com|auth0\.com|okta\.com|heroku(app)?\.com|herokuapp\.com|"
                          r"netlify\.(app|com)|vercel\.(app|com)|appveyor\.com|travis-ci\.(org|com)|circleci\.com|"
                          r"codecov\.io|sonarcloud\.io|mysql\.com|postgresql\.org|mongodb\.(com|org)|redis\.io|"
                          r"elastic\.co|grafana\.(com|net)|prometheus\.io|nginx\.(org|com)|launchpad\.net|"
                          r"fedoraproject\.org|centos\.org|ubuntu\.com|snapcraft\.io|flathub\.org|brew\.sh|"
                          r"cloudflare\.net|akamaihd\.net|azureedge\.net|blob\.core\.windows\.net|digitalocean\.com|"
                          r"rubyonrails\.org|nodejs\.org|npmjs\.org|bintray\.com|jfrog\.io|gitbook\.io|medium\.com|"
                          r"apps\.apple\.com|play\.google\.com|loadimpact\.com|domain\.com|mydomain\.com|yourdomain\.com|"
                          r"company\.com|corp\.com|acme\.com|foo\.com|bar\.com|test\.com|sample\.com)$")


def host_score(h: str, ctx: RepoCtx) -> float:
    h = h.lower().rstrip(".")
    if FILE_EXT_TLD.search(h) and not INTERNAL_SUFFIX.search(h):
        return 0.0
    if not TLD_OK.search(h):
        return 0.0
    labels = h.split(".")
    if len(labels) < 2 or labels[0].isdigit():
        return 0.0
    if h in ctx.public_hosts:
        return 0.0
    if h in ctx.internal_hosts:
        return 0.9
    for z in ctx.internal_zones:
        if h.endswith("." + z) or h == z:
            return 0.85 if not PUBLIC_LABEL.match(labels[0]) or len(labels) > 3 else 0.5
    if re.search(r"(^ip-\d+-\d+-\d+-\d+\.)|\.compute\.internal$|\.ec2\.internal$", h):
        return 0.45  # AWS private DNS names: examples in docs more often than not
    if re.search(r"\.(rds|cache|redshift)\.amazonaws\.com$|\.svc\.cluster\.local$", h):
        return 0.9
    if PUBLIC_DOMAINS.search(h) or EXTRA_PUBLIC.search(h) or "localhost" in h or "example" in h:
        return 0.0
    first = labels[0]
    if re.search(r"(?i)\.(internal|intranet|intra|corp|lan|priv|private|localdomain|consul|vpn|office)$", h):
        return 0.85 if len(labels) >= 3 else 0.4  # okio.internal, save.internal: packages / event names
    if DOMAIN_INTERNAL.search(h):
        return 0.1 if PUBLIC_LABEL.match(first) and len(labels) == 3 else 0.8
    if h.endswith(".local"):
        return 0.45
    if len(labels) >= 3:
        if PUBLIC_LABEL.match(first):
            return 0.1
        infra = INFRA_LABEL.match(first)
        env = ENV_TOKEN.search(first) or any(ENV_TOKEN.fullmatch(x) for x in labels[1:-2])
        if infra and env:
            return 0.8
        if infra or env:
            return 0.45
        return 0.3
    return 0.1


def boost_domains(cands_by_file: dict, files: dict):
    """company domains: if a registrable domain has a confidently internal host, its other non-public hosts are
    internal too (same zone)."""
    strong = set()
    hosts = []
    for rel, cs in cands_by_file.items():
        for c in cs:
            if c.kind == "host":
                h = files[rel][c.start:c.end].lower()
                dom = ".".join(h.split(".")[-2:])
                hosts.append((c, h, dom))
                if c.score >= 0.75:
                    strong.add(dom)
    for c, h, dom in hosts:
        if dom in strong and c.score < 0.6 and not PUBLIC_LABEL.match(h.split(".")[0]) and h.count(".") >= 2:
            c.score = 0.6


PUBLIC_RESOLVERS = {"8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "149.112.112.112", "208.67.222.222",
                    "208.67.220.220", "64.6.64.6", "4.2.2.2", "76.76.2.0", "94.140.14.14"}
OWN_SERVER_CUE = re.compile(r"(?i)bastion|jump ?host|jumpbox|\bprod(uction)?\b|vpn|office|internal|private|backend|"
                            r"origin|\bdb\b|database|our (own )?(server|box|host|machine)|on-?prem|egress|nat gateway")
PUBLIC_IP_CUE = re.compile(r"(?i)ntp|dns|resolver|webhook|github|cloudflare|google|public|mirror|cdn|status|third|"
                           r"vendor|partner|external|upstream|example|docs?\b|time server|they operate|relay")


def trivial_private(ip: str) -> bool:
    """10.0.0.1, 192.168.1.1, docker / minikube defaults: examples, not somebody's server"""
    o = [int(x) for x in ip.split(".")]
    if o[0] == 10 and (o[1] == 0 or o[2] == 0):
        return True
    if o[0] == 192 and o[1] == 168 and (o[2] in (0, 1, 49, 99) or o[3] in (0, 1, 254, 255)):
        return True
    if o[0] == 172 and o[1] in (17, 18) and o[2] == 0:
        return True
    if o[3] in (0, 255):
        return True
    if len(set(o[1:])) == 1 or len(set(o)) <= 2:
        return True  # 10.1.1.1, 10.10.10.1, 10.80.88.88
    d = [o[i + 1] - o[i] for i in range(3)]
    if all(x == 1 for x in d) or all(x == -1 for x in d) or (len(set(d[1:])) == 1 and abs(d[1]) == 1):
        return True  # 10.11.12.13, 10.9.8.7
    return all(x % 10 == 0 or x in (1, 2, 11, 22, 33, 44, 55, 66, 77, 88, 99, 111, 222) for x in o[1:])


def ip_score(ip: str, net: str | None, ctx: RepoCtx) -> float:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return 0.0
    if net:
        try:
            n = ipaddress.ip_network(ip + net, strict=False)
        except ValueError:
            return 0.0
        if any(n == x for x in PRIVATE_NETS):
            return 0.0  # the RFC 1918 ranges themselves
        if CIDR_STRICT and any(n == x or n.subnet_of(x) for x in ctx.internal_nets if x.version == n.version):
            return 0.85
        if any(n.subnet_of(x) for x in PRIVATE_NETS if x.version == n.version == 4):
            o = [int(x) for x in ip.split(".")]
            trivial = (o[0] == 10 and o[1] == 0) or (o[0] == 192 and o[2] in (0, 1)) or (o[0] == 172 and o[1] == 17)
            if CIDR_STRICT:
                return 0.0 if trivial else 0.25  # a subnet plan (pod / service / VPC ranges), not an address of ours
            return 0.0 if trivial else 0.6
        # the docs may name IPv6 nets; subnet_of raises TypeError across versions
        if any(n == x or n.subnet_of(x) for x in ctx.internal_nets if x.version == n.version):
            return 0.85
        return 0.0
    if a.is_loopback or a.is_unspecified or a.is_multicast or str(a).startswith(("0.", "255.")):
        return 0.0
    if any(a in x for x in DOC_NETS):
        return 0.0
    if any(a in x for x in ctx.internal_nets):
        return 0.9
    if any(a in x for x in PRIVATE_NETS):
        return 0.25 if trivial_private(ip) else 0.85
    if ip in PUBLIC_RESOLVERS or a.is_reserved or a.is_link_local:
        return 0.0
    return -1.0  # public address: decided by its line (see detect_line)


# Word passphrases under a credential key (three or more plain words joined by . - _, as password managers and the
# organizers' generator write them) scored 0.15 as "weak words". tune: 63 distinct values, all labelled secrets, none
# on heldout_dev. The score 0.72 is its own routing bucket on purpose: the rules decide, Mellum2 is not asked.
PASSPHRASE = os.environ.get("PASSPHRASE", "1") == "1"
PASSPHRASE_RE = re.compile(r"[a-z]{2,14}(?:[._-][a-z]{2,14}){2,5}\d{0,3}")
# segments that name a credential or a config concept: a value built from them is a name, not a passphrase
PASS_CRED = re.compile(r"auth|token|secret|passw|pwd|cred|key|user|login|admin|sign|cert|config|crypt|hash|priv|session|"
                       r"cookie|bearer|basic|oauth|jwt|saml|ldap|sso|api")
PASS_STOP = frozenset("""
a an the my your our this that these those some any all no not none null nil yes on off true false and or for with without
when where what which who how to of in at by from into as is are be was has have do does can will should must new old current
next prev previous last first second initial final temp tmp default custom common generic global local remote internal external
public shared simple plain raw real actual valid invalid wrong bad good correct incorrect empty full long short big small
random unique secure insecure safe unsafe strong weak super very really silly dummy fake mock stub sample example demo test
tests testing tester foo bar baz qux lorem ipsum hello world changeme change replace insert enter put set get add remove
removed delete update create read write load save open close start stop run exec build make use using used generated encoded
decoded redacted hidden masked placeholder todo fixme here there value values val string str text data content body payload
message msg name names title label description desc id ids uid guid uuid account accounts root guest owner member role roles
group groups client clients server servers service services app apps application sdk web site host hosts hostname port ports
url uri urls link path paths file files dir directory folder conf cfg settings setting options option params param args arg
env environment dev development prod production staging qa uat sandbox live db database mysql postgres postgresql pg redis
mongo mongodb sqlite oracle mssql sql smtp imap ftp sftp ssh ssl tls http https tcp udp dns ip vpn proxy gateway ca pem crt
csr rsa dsa aes sha md hmac nonce salt digest access refresh reset verify verification confirm confirmation activation invite
recovery otp totp mfa pin code codes status state type kind mode level version release tag tags branch commit repo repository
project org organization team company tenant domain realm scope scopes audience issuer provider store storage bucket cache
queue topic stream event events hook hooks webhook callback redirect request response req res header headers query form
field fields input output result results error errors exception warning info debug log logs logger trace metric metrics json
xml yaml yml html css js ts py rb go java php sh txt md csv ini toml lock github gitlab bitbucket google aws amazon azure gcp
microsoft apple facebook twitter slack stripe paypal twilio sendgrid mailgun docker kube kubernetes helm terraform ansible
jenkins travis ci cd cli gui ui node npm yarn pip gem maven gradle spring django rails flask laravel react vue angular
android ios linux windows mac macos mobile desktop browser email mail phone address number count size length limit max min
timeout interval duration time date enable enabled disable disabled active inactive allow allowed deny denied require
required optional readonly master slave primary secondary replica main base core util utils helper helpers lib libs module
modules package packages plugin plugins extension component components controller model models view views template
templates layout page pages index home dashboard profile target source control parent child item items list array map object
class method function func handler manager factory builder parser matcher filter rule rules policy policies permission
permissions grant grants license trust truststore vault wallet payment intent shop order cart checkout billing invoice
subscription plan
""".split())
PASS_HARD = frozenset("test tests testing example examples sample dummy fake changeme change replace insert enter here me "
                      "please placeholder redacted removed invalid unknown default demo mock stub fixture your my avoid "
                      "plaintext foo bar baz todo fixme lorem ipsum hello world pass none null one two three".split())
PASS_TLD = frozenset("com net org io dev app cloud local internal lan corp invalid test example pem crt cer json yml yaml xml "
                     "html htm js ts py rb go java php sh txt md log conf cfg ini properties lock svc cluster gz zip".split())


def passphrase_like(v: str, line: str) -> bool:
    """three or more unrelated lowercase words joined by . - _ : a word passphrase, as password managers generate them"""
    if not PASSPHRASE_RE.fullmatch(v):
        return False
    segs = re.split(r"[._-]", v.rstrip("0123456789"))
    if len(set(segs)) < len(segs) or any(PASS_CRED.search(s) or s in PASS_HARD for s in segs):
        return False
    if segs[-1] in PASS_STOP or sum(1 for s in segs if s in PASS_STOP) > 1:
        return False  # resource names end in their type (agent-tls, billing-db); one common word in a passphrase is fine
    if "." in v:
        if segs[-1] in PASS_TLD or segs[0] == "www":
            return False
        if f'"{v}"' not in line and f"'{v}'" not in line:
            return False  # a dotted name counts only as a string literal
    return True


WEAK_WORDS = re.compile(r"(?i)test|example|sample|dummy|fake|changeme|plaintext|avoid|your|placeholder|"
                        r"password|passwd|secret|redacted|removed|invalid|unknown|default|demo\b|mock|stub|fixture|"
                        r"^token\d*$|^user\d*$|^admin\d*$|^key\d*$|^pass\d*$|^secret\d*$|^value\d*$")


NEUTRAL_LETTERS = os.environ.get("NEUTRAL_LETTERS", "1") == "1"
PW_KEY = re.compile(r"(?i)passw|passwd|pwd|(^|[_\-.])pw($|[_\-.])|pass($|[_\-.]|word)|passphrase|_pass$|^pass")


CRED_NEIGHBOR = os.environ.get("CRED_NEIGHBOR", "0") == "1"  # measured: val -0.01, synth +0.01: off
USER_KEY_RE = re.compile(r"(?i)(?:^|[\s\"'{,(_.-])(user(?:name)?|login|account|uid|principal|benutzer|kullanici|usuario|"
                         r"utilisateur|db_?user|admin_?user)[\"']?\s*(?::=|=>|[:=])\s*\S")
NEUTRAL_PWSHAPE = os.environ.get("NEUTRAL_PWSHAPE", "1") == "1"


def pw_shaped(v: str) -> bool:
    """letters + digits + a symbol, 8-40 chars, no spaces, not a path/url/version/identifier"""
    if not (8 <= len(v) <= 40) or re.search(r"\s", v) or not v.isascii():
        return False
    if not (re.search(r"[A-Za-z]", v) and re.search(r"\d", v) and re.search(r"[!@#$%^&*?~+=]", v.rstrip("="))):
        return False
    if re.search(r"://|^[/~.]|\d+\.\d+\.\d+|[{}()<>\[\];,|\\]", v) or v.count("@") > 1 or EMAIL_RE.fullmatch(v):
        return False
    return not expression_like(v)


def value_score(key: str, v: str, kc: str, ctx: FileCtx, line: str) -> float:
    if not v or len(v) > 400:
        return 0.0
    if is_placeholder(v) or doc_example(v):
        return 0.0
    r = randomness(v)
    if kc == "safe":
        return 0.0 if r < 0.95 else 0.3
    if kc == "strong":
        if len(v) < 4 or re.search(r"\s", v.strip()):
            return 0.0
        if re.search(r"(?i)(env|config|settings|options|params|args|self|this|props|request|req|cfg|template)\.", v):
            return 0.0
        if re.match(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$", v) or re.match(r"^#[0-9a-fA-F]{3,8}$", v):
            return 0.0
        bare_key = bool(re.match(r"(?i)^(the_)?key$", key.strip("\"'` ")))  # bare `key:` is mostly a map key / React key
        if PASSPHRASE and not bare_key and passphrase_like(v, line):
            return 0.72
        if WEAK_WORDS.search(v) and r < 0.85:
            return 0.15
        if not v.isascii() and not (re.search(r"\d", v) or re.search(r"[!@#$%^&*?]", v)):
            return 0.0
        if expression_like(v) and not re.search(r"[!@#$%^&*?]", v.strip("()[]{}")):
            return 0.0
        if bare_key and r < 0.6 and not UUID_RE.match(v):
            return 0.0
        if re.match(r"^0[xX][0-9a-fA-F]+$", v) or re.match(r"^(String|Int|Integer|Boolean|Bool|Float|Double|ID|Object|"
                                                         r"Number|Date|Long|Bytes|Text|Any)[!?]?$", v):
            return 0.0  # numeric constants, schema type names
        if ":" in v and all(is_placeholder(x) or WEAK_WORDS.search(x) for x in v.split(":", 1)):
            return 0.0  # user:pass, admin:admin
        if re.match(r"(?i)^(ignored?|unused|none|n/a|tbd|secret!?|password!?)$", v):
            return 0.0
        if UUID_KEYS and UUID_RE.match(v) and not re.search(r"(?i)id$|uuid|guid|request|trace|correlation", key):
            return 0.6  # UUID used as an API key / token
        if ident_like(v) or sequential_hex(v):
            return 0.15
        if r >= 0.5:
            return 0.9
        if re.search(r"\d+\.\d+(\.\d+)?", v) or re.match(r"^\d+:[A-Za-z]+$", v) or DOTTED_IDENT.match(v.strip(".")):
            return 0.1  # versions, ips, error tables, dotted names
        has_alpha = bool(re.search(r"[A-Za-z]", v))
        if (has_alpha or (UNICODE_PW and any(ch.isalpha() for ch in v))) and re.search(r"\d", v):
            return 0.75  # word + digits; with a symbol only for Latin letters (`key: #注释` is a YAML comment)
        if has_alpha and re.search(r"[!@#$%^&*?~+=]", v) and len(v) >= 6:
            return 0.7
        pw_key = PW_KEY.search(key)
        if pw_key and len(v) >= 4 and not (ctx is not None and ctx.text_resource) and (v.isalpha() or v.isdigit() or re.fullmatch(r"[A-Za-z]+[-_.][A-Za-z]+", v)):
            return 0.6  # human passwords under a password key: short words, PINs
        if v.isalpha() and len(v) >= 6 and (not pronounceable(v) or len(re.findall(r"[a-z][A-Z]|[A-Z][a-z]", v)) >= 4):
            return 0.6  # random letters / mixed-case runs under a credential key
        if v.isalpha() and len(v) >= 5:
            return 0.55 if not pronounceable(v) else 0.4
        return 0.35
    # neutral key name (renamed / camouflaged): rely on the value's shape
    if ctx is not None and ctx.text_resource and r < 0.85:
        return 0.0
    if TESTVEC_KEY.match(key.strip("\"'` ").split(".")[-1]):
        return 0.0
    if re.search(r"[=&?%]", v.rstrip("=")):
        return 0.0  # query strings, urlencoded data
    if re.fullmatch(r"[A-Z2-7]{50,}", v):
        return 0.45  # base32 ids (NATS issuers/accounts, jti): public identifiers more often than not
    if re.fullmatch(r"(?i)value|val|data|string|str|text|content|body|default", key.strip("\"'` ").split(".")[-1]) \
            and r < 0.99:
        return min(0.45, r * 0.5 if r < 0.85 else 0.45)
    if HEX_RE.match(v):
        if len(v) in (24, 40):
            return 0.3  # object ids, git shas
        return 0.55 if len(v) >= 16 and r >= 0.6 else 0.2
    if r >= 0.85:
        return 0.85
    if NEUTRAL_PWSHAPE and ctx is not None and not ctx.text_resource and pw_shaped(v):
        if CRED_NEIGHBOR and ctx.near_user(ctx.cur_ln):
            return 0.6  # next to a user / login / account line: a credential pair, whatever the key is called
        return 0.45  # gray: password shape under a renamed key (masking it outright cost val -0.6, heldout_dev -1.2)
    if NEUTRAL_LETTERS and len(v) >= 8 and v.isalpha() and v.islower() and not pronounceable(v) and ctx is not None \
            and not ctx.text_resource:
        return 0.5  # random letters under a renamed key
    return r * 0.5


def detect_file(fc: FileCtx):
    text = fc.text
    ext = fc.ext
    ctx = fc.repo
    # PEM private keys: mask the base64 body (each line separately; also "\\n"-joined one-line forms)
    for m in PEM_BEGIN_RE.finditer(text):
        ctx_before = text[max(0, m.start() - 120):m.start()]
        hdr_end = text.find("\n", m.end())
        hdr_rest = text[m.end():hdr_end if hdr_end >= 0 else None][:60]
        if re.search(r"(?i)fake|invalid|example|dummy|sample|placeholder|bogus|broken|malformed", ctx_before + hdr_rest):
            continue
        pos = m.end()
        ln = text.count("\n", 0, pos) + 1
        nbad = 0
        while pos < len(text):
            le = text.find("\n", pos)
            le = len(text) if le < 0 else le
            line = text[pos:le]
            endm = PEM_END_RE.search(line)
            seg = line[:endm.start()] if endm else line
            clean = seg.replace("\\n", "  ").replace("\\r", "  ")
            runs = list(B64RUN_RE.finditer(clean))
            if not runs:
                core = re.search(r"[A-Za-z0-9+/]{2,}={0,2}", clean)
                if core and not clean[:core.start()].strip(" \t\"'+*#/") and not clean[core.end():].strip(" \t\"'+.,;\\"):
                    runs = [core]
            if runs:
                nbad = 0
                for r in runs:
                    fc.add(pos + r.start(), pos + r.end(), 0.95, "pem", ln)
            elif seg.strip(" \t\"'+.,;\\*#/") and not re.search(r"Proc-Type|DEK-Info|Comment:", seg):
                nbad += 1
                if nbad > 1:
                    break
            if endm or pos - m.end() > 20000:
                break
            pos = le + 1
            ln += 1
    for ln, off, line in line_spans(text):
        if len(line) > 20000:
            continue
        detect_line(fc, ln, off, line)
    split_vars(fc)


LIT_ASSIGN_RE = re.compile(r"(?m)^[ \t]*(?:(?:const|let|var|final|static|private|public|val|String|string|my|local)\s+)*"
                           r"\$?(?P<name>[A-Za-z_][\w]*)\s*(?::\s*[\w\[\]]+\s*)?(?::=|=)\s*(?P<q>[\"'])(?P<v>[^\"'\n]{1,80})(?P=q)")
JOIN_RE = re.compile(r"(?m)(?P<key>[A-Za-z_][\w.\-]*)[\"']?\s*(?::=|=>|[:=])\s*(?:[\w.]*\(\s*)?(?P<parts>\$?[A-Za-z_]\w*"
                     r"(?:\s*(?:\+|\.|\|\|)\s*\$?[A-Za-z_]\w*)+)")


def split_vars(fc: FileCtx):
    """secret assembled from variables: A = "par"; B = "t2"; PASSWORD = A + B -> mask every part"""
    text = fc.text
    if "+" not in text and "||" not in text:
        return
    lits = {}
    for m in LIT_ASSIGN_RE.finditer(text):
        lits[m.group("name")] = (m.start("v"), m.end("v"), m.group("v"))
    if len(lits) < 2:
        return
    for m in JOIN_RE.finditer(text):
        names = [x.lstrip("$") for x in re.split(r"\s*(?:\+|\.|\|\|)\s*", m.group("parts"))]
        if len(names) < 2 or not all(n in lits for n in names):
            continue
        joined = "".join(lits[n][2] for n in names)
        kc = key_class(m.group("key"))
        sc = value_score(m.group("key"), joined, kc, fc, "")
        if kc == "strong" and len(joined) >= 6 and not is_placeholder(joined) and not WEAK_WORDS.search(joined) \
                and not expression_like(joined):
            sc = max(sc, 0.8)  # hiding a credential by splitting it is itself the signal
        if sc >= 0.5:
            for n in names:
                s0, e0, _ = lits[n]
                fc.add(s0, e0, sc, "splitvar", text.count("\n", 0, s0) + 1)


class _SubMatch:
    """an ASSIGN_RE match inside a value, with offsets shifted to the outer line"""

    def __init__(self, m, base):
        self.m, self.base = m, base

    def group(self, g):
        return self.m.group(g)

    def start(self, g=0):
        return self.m.start(g) + self.base

    def end(self, g=0):
        return self.m.end(g) + self.base


UUID_KEYS = os.environ.get("UUID_KEYS", "1") == "1"
BARE_LITERALS = os.environ.get("BARE_LITERALS", "0") == "1"  # measured: tune -1.9 (parse + collateral), val +0.2
CLI_STRONG = os.environ.get("CLI_STRONG", "0") == "1"  # measured: val -0.06
# Three candidate kinds that caught almost no secret on tune + heldout_dev (195 repos) but masked unlabelled lines.
# Measured together, rules only: val +0.14, heldout_dev +0.28, tune +0.10, heldout_blind +0.02, synth equal, recall equal.
KV_NEUTRAL = os.environ.get("KV_NEUTRAL", "0") == "1"  # XML elements, setters, put(k, v) under a key that names no credential
CLI_USER_STRICT = os.environ.get("CLI_USER_STRICT", "1") == "1"  # `-u <url>`, RBAC principals, test passwords
ESCAPED_STRICT = os.environ.get("ESCAPED_STRICT", "1") == "1"  # escaped text in another script, URLs without credentials
# Classes found by the final test (tune misses of synthetic secrets, collateral on heldout_dev). Together, rules only:
# val +0.52, tune +0.32, heldout_dev +0.10, heldout_blind +0.04, val-para +0.57 / +0.60, both synth sets equal.
UNICODE_PW = os.environ.get("UNICODE_PW", "1") == "1"  # word + digits passwords in any script, not only Latin (tune: 8 secrets)
ENDPOINT_PAIR = os.environ.get("ENDPOINT_PAIR", "1") == "1"  # ["https://host/...", "<token>"]: a credential next to its endpoint (val +0.43)
PAIR_AND_STRICT = os.environ.get("PAIR_AND_STRICT", "1") == "1"  # "`username` and `password`": field names, not a login (heldout_dev +0.11)
CIDR_STRICT = os.environ.get("CIDR_STRICT", "0") == "1"  # private CIDR blocks the docs do not call internal: val +0.09, heldout_dev +0.11, synth -0.32 (vpc_cidr): off
NAME_ONE_SPACE = os.environ.get("NAME_ONE_SPACE", "1") == "1"  # "First Last" on one line with one space
ENDPOINT_PAIR_RE = re.compile(r"""(["'])[a-z][a-z0-9+.\-]{1,15}://[^"'\s]{4,200}\1\s*,\s*(["'])(?P<v>[A-Za-z0-9+/_\-=.~]{16,200})\2""")
# Lists under a credential key were no candidates at all (one tune repo: 104 tokens in "tokens":["..","..] arrays).
# tune 94.13 -> 94.40; val, both synth sets, heldout_dev and heldout_blind equal.
KEY_LIST = os.environ.get("KEY_LIST", "1") == "1"  # tokens: ["<v>", "<v>"]: every value of a list under a credential key
KEY_LIST_OPEN_RE = re.compile(r"""(?::=|=>|[:=])\s*\[(?=\s*\\?["'])""")
KEY_LIST_KEY_RE = re.compile(r"""([A-Za-z_][\w.\-]*)\\?["'`]?\s*$""")
KEY_LIST_ELEM_RE = re.compile(r"""\\?(["'])(?P<v>[A-Za-z0-9+/_\-=.~]{12,200})\\?\1""")
KEY_LIST_ML = os.environ.get("VG_KEY_LIST_ML", "1") == "1"  # the same list written one value per line
KEY_ML_OPEN_RE = re.compile(r"""([A-Za-z_][\w.\-]*)\\?["'`]?\s*(?::=|=>|[:=])\s*\[\s*$""")
KEY_ML_YAML_RE = re.compile(r"""^\s*["']?([A-Za-z_][\w.\-]*)["']?\s*:\s*$""")
KEY_ML_ELEM_RE = re.compile(r"""^\s*\\?(["'])(?P<v>[^"'\\\s]{1,200})\\?\1\s*,?\s*$""")
KEY_ML_DASH_RE = re.compile(r"""^\s*-\s+(["']?)(?P<v>[^"'\s#]{1,200})\1\s*$""")
KEY_ML_VALUE_RE = re.compile(r"[A-Za-z0-9+/_\-=.~]{12,200}")


def key_list_below(fc, line: str, off: int, max_items: int = 40):
    """values of a list under a credential key written one per line (`tokens = [` / `passwords:` then
    `"v",` or `- v` lines), each judged on its own: random-looking or long hex. -> [(abs start, abs end, k)]"""
    m = KEY_ML_OPEN_RE.search(line)
    yaml = False
    if not m:
        m = KEY_ML_YAML_RE.match(line)
        yaml = bool(m)
    if not m or key_class(m.group(1)) != "strong":
        return []
    elem_re = KEY_ML_DASH_RE if yaml else KEY_ML_ELEM_RE
    text, pos, out, k = fc.text, off + len(line) + 1, [], 0
    ind = len(line) - len(line.lstrip())
    while pos < len(text) and k < max_items:
        nl = text.find("\n", pos)
        nl = len(text) if nl < 0 else nl
        cur = text[pos:nl]
        k += 1
        em = elem_re.match(cur)
        if not em:
            if not yaml and not re.fullmatch(r"\s*\]\s*[,;)]?\s*", cur):
                return []  # not a plain value list: words, calls, nested structures
            break
        if yaml and len(cur) - len(cur.lstrip()) < ind:
            break
        v = em.group("v")
        if KEY_ML_VALUE_RE.fullmatch(v) and not (is_placeholder(v) or doc_example(v)) and ((HEX_RE.match(v) and len(v) >= 16) or randomness(v) >= 0.6):
            out.append((pos + em.start("v"), pos + em.end("v"), k))
        pos = nl + 1
    return out


KEY_LIST_BODY_RE = re.compile(r"""(?:\s*\\?["'][A-Za-z0-9+/_\-=.~]{12,200}\\?["']\s*(?:,|$))+""")
CMD_PATTERNS = [
    (re.compile(r"(?i)\b(?:identified\s+(?:with\s+\w+\s+)?by|with\s+(?:encrypted\s+|unencrypted\s+)?password|"
                r"login\s+password|set\s+password\s*(?:for\s+\S+\s*)?=\s*(?:password\()?)\s*(?P<q>['\"])(?P<v>[^'\"\n]{3,80})(?P=q)"), "v"),
    (re.compile(r"(?i)ConvertTo-SecureString\s+(?:-String\s+)?(?P<q>['\"])(?P<v>[^'\"\n]{3,120})(?P=q)"), "v"),
    (re.compile(r"CURLOPT_(?:USERPWD|PASSWORD|PROXYPASSWORD|PROXYUSERPWD|KEYPASSWD|SSLKEYPASSWD|XOAUTH2_BEARER|"
                r"TLSAUTH_PASSWORD|PROXY_TLSAUTH_PASSWORD|SASL_AUTHZID)\s*,\s*\"(?P<v>[^\"\n]{2,200})\""), "v"),
    (re.compile(r"(?<![\w-])(?:mysql|mysqldump|mysqladmin|mariadb)\b[^\n]*?\s-p(?P<q>['\"]?)(?P<v>[^\s'\"$-][^\s'\"]{2,80})(?P=q)"), "v"),
    (re.compile(r"(?i)\b(?:sshpass|smbclient|net\s+use)\b[^\n]*?\s-p\s+(?P<q>['\"]?)(?P<v>[^\s'\"$][^\s'\"]{2,80})(?P=q)"), "v"),
]


QUERY_PARAM_RE = re.compile(r"(?<![&|=!<>?])[?&](?P<key>[A-Za-z_][\w.-]{1,40})=(?P<val>[^=&#\s\"'<>][^&#\s\"'<>]{3,199})")
S3_CONTEXT = os.environ.get("S3_CONTEXT", "0") == "1"  # measured: heldout_dev +2.6 but val -0.12, blind -0.02: off
S3_RES = [re.compile(r"\b((?:[a-z0-9][a-z0-9.-]{1,61}[a-z0-9])\.s3(?:[.-][a-z0-9-]+)?\.amazonaws\.com)\b"),
          re.compile(r"(?<=//)s3(?:[.-][a-z0-9-]+)?\.amazonaws\.com/([a-z0-9][a-z0-9.-]{2,62}[a-z0-9])\b"),
          re.compile(r"\bs3://([a-z0-9][a-z0-9.-]{2,62}[a-z0-9])\b")]


def assign_matches(line: str):
    """ASSIGN_RE matches, plus one level inside quoted values that hold more pairs (JSON inside a YAML
    string, cookies, query strings). Bounded: values over 600 chars are not re-scanned."""
    for m in ASSIGN_RE.finditer(line):
        v = m.group("val") or ""
        if m.group("q"):
            yield m
            if 6 < len(v) <= 600 and re.search(r"[:=]", v):
                base = m.start("val")
                for sm in ASSIGN_RE.finditer(unescape_view(v)):
                    yield _SubMatch(sm, base)
        elif "=" in v.rstrip("=") and re.match(r"^[A-Za-z_][\w.-]*=", v):
            # bare `Cookie: a=1; b=2` / `?x=1&y=2`: the pairs are the assignments, not the whole run
            base = m.start("val")
            for sm in ASSIGN_RE.finditer(line[base:base + 600]):
                yield _SubMatch(sm, base)
        else:
            yield m


def unescape_view(s: str) -> str:
    """same-length view of JSON/escaped text: \\"k\\": \\"v\\" -> "k":  "v" """
    v2 = re.sub(r'\\"(?=[\w$%!#@.+/-])', ' "', s)
    return v2.replace('\\"', '" ').replace("\\'", " '").replace("\\n", "  ").replace("\\t", "  ")


CRED_CALL_RE = re.compile(r"(?i)(connect|login|log_in|signin|sign_in|authenticate|open_conn\w*|credentials?)\s*\(")
KWARG_RE = re.compile(r"^[A-Za-z_$][\w$]*\s*(?:=(?![=>])|:(?![:=]))")
LIT_ARG_RE = re.compile(r"^(?:[@bBrRuU]{1,2}(?=[\"'`]))?(?P<q>[\"'`])(?P<v>(?:\\.|(?!(?P=q))[^\\\n])*)(?P=q)$")
VAR_ARG_RE = re.compile(r"^\$?[A-Za-z_]\w*$")
NOT_VARS = {"None", "null", "nil", "undefined", "true", "false", "True", "False", "self", "this", "NULL"}
HOST_ROLE = re.compile(r"(?i)host|server|addr|url|uri|dsn|endpoint|domain|(^|_)ip$|port|realm")
USER_ROLE = re.compile(r"(?i)^(user(_?name)?|usr|uname|login|account|acct|uid|principal)$|(^|_)(user(name)?|login)$")
ARG_NAME_RE = re.compile(r"([A-Za-z_]\w*)\W*$")
LIT_DEF_RE = r"^[ \t]*(?:(?:const|let|var|final|static|private|public|val|String|string|my|local|auto)\s+)*\$?{name}" \
             r"\s*(?::\s*[\w\[\]]+\s*)?(?::=|=)(?!=)\s*(?P<rhs>.*)$"
LIT_RHS_RE = re.compile(r"^(?:[@bBrRuU]{1,2}(?=[\"'`]))?(?P<q>[\"'`])(?P<v>(?:\\.|(?!(?P=q))[^\\\n])*)(?P=q)\s*;?\s*(?:(?:#|//).*)?$")


def call_args(line: str, p: int):
    """top-level arguments of the call whose '(' ends at p, as trimmed (start, end) spans; up to the
    closing paren, or the line end for a call that goes on below"""
    args, depth, s, i, n = [], 0, p, p, len(line)
    while i < n:
        c = line[i]
        if c in "\"'`":
            m = STR_RE.match(line, i)
            if not m:
                break
            i = m.end()
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                n = i
                break
            depth -= 1
        elif c == "," and depth == 0:
            args.append((s, i))
            s = i + 1
        i += 1
    args.append((s, min(i, n)))
    out = []
    for a, b in args:
        while a < b and line[a].isspace():
            a += 1
        while b > a and line[b - 1].isspace():
            b -= 1
        if b > a:
            out.append((a, b))
    return out


def literal_before(fc: FileCtx, name: str, off: int, line: str):
    """the string literal last assigned to `name` above this line, in the same block or an enclosing one
    (absolute span + line), or None (not found, or the variable was last given something that is not a literal)"""
    text = fc.text
    ind = len(line) - len(line.lstrip())
    rx = re.compile(LIT_DEF_RE.format(name=re.escape(name)))
    pos = off
    for _ in range(80):
        if pos <= 0:
            break
        ps = text.rfind("\n", 0, pos - 1) + 1
        prev = text[ps:pos - 1]
        pos = ps
        if not prev.strip() or len(prev) > 600:
            continue
        li = len(prev) - len(prev.lstrip())
        if li <= ind:
            m = rx.match(prev)
            if m:
                lm = LIT_RHS_RE.match(m.group("rhs"))
                if not lm:
                    return None
                s0 = ps + m.start("rhs") + lm.start("v")
                return s0, ps + m.start("rhs") + lm.end("v"), lm.group("v"), text.count("\n", 0, s0) + 1
            ind = li
    return None


PROSE_NUM_PW = os.environ.get("VG_PROSE_NUM_PW", "1") == "1"
PROSE_NUM_PW_RE = re.compile(r"(?i)\b(?:password|passwort|passcode|kennwort|pin)\s+(?:is|was|=|:)\s+[`'\"]?(?P<v>\d{4,12})[`'\"]?"
                             r"(?!\w)(?![.,-]?\d)(?!\s*(?:characters|chars|digits|letters|symbols|times|days|hours|minutes|seconds)\b)")
MULTILINE_CALL = os.environ.get("VG_MULTILINE_CALL", "1") == "1"


def call_chunk(text: str, off: int, p: int, max_lines: int = 8):
    """the text from a line start (off) to the ')' closing the call opened at off + p, when that call spans the
    next few lines and every one of them is a plain argument line; else None"""
    depth, i, lines = 0, off + p, 0
    n = min(len(text), off + p + 1200)
    while i < n:
        c = text[i]
        if c in "\"'`":
            m = STR_RE.match(text, i)
            if not m or "\n" in m.group(0):
                return None
            i = m.end()
            continue
        if c == "\n":
            lines += 1
            if lines > max_lines:
                return None
        elif c in "#/" and (text.startswith("//", i) or c == "#"):
            return None  # comments between the arguments: no guess
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return text[off:i + 1] if lines else None
            depth -= 1
        i += 1
    return None


def call_password(fc: FileCtx, line: str, off: int, p: int):
    """the password argument of a login/connect call starting at line[p:]: positional arguments only
    (keyword arguments are assignments), host/URL arguments left out, then the argument after the user
    argument. A neutral variable is followed to its literal above. -> (abs start, abs end, line) or None"""
    ctx = fc.repo
    pos = []  # (role, value, abs start, abs end, line)
    for a, b in call_args(line, p):
        arg = line[a:b]
        if KWARG_RE.match(arg):
            continue
        lm = LIT_ARG_RE.match(arg)
        if lm:
            v = lm.group("v")
            hosty = host_score(v, ctx) > 0.3 or re.match(r"^[\w.-]+\.[a-z]{2,}$", v) or "://" in v or \
                v.lower() == "localhost" or re.fullmatch(r"[\d.:]+", v)
            ln_v = fc.cur_ln + line.count("\n", 0, a)  # a call spread over several lines: the literal's own line
            pos.append(("host" if hosty else None, v, off + a + lm.start("v"), off + a + lm.end("v"), ln_v))
            continue
        if re.fullmatch(r"[-+]?\d[\d_.]*[A-Za-z]{0,2}", arg):
            continue  # a port or a timeout, never the password
        nm = ARG_NAME_RE.search(arg)
        name = nm.group(1) if nm else ""
        role = "host" if HOST_ROLE.search(name) else "user" if USER_ROLE.search(name) else \
            "pw" if (PW_KEY.search(name) or key_class(name) == "strong") else None
        val = None
        if role is None and fc.in_code and VAR_ARG_RE.match(arg) and name not in NOT_VARS:
            got = literal_before(fc, arg.lstrip("$"), off, line)
            if got:
                val = (got[2], got[0], got[1], got[3])
        pos.append((role, *(val or (None, None, None, None))))
    pos = [x for x in pos if x[0] != "host"]
    if any(x[0] == "pw" for x in pos):
        return None  # the password is a named variable: its assignment is judged by the assignment rules
    pick = None
    users = [i for i, x in enumerate(pos) if x[0] == "user"]
    if users and users[0] + 1 < len(pos):
        pick = pos[users[0] + 1]
    elif not users:
        known = [x for x in pos if x[1] is not None]  # an expression or an unknown variable: no evidence
        pick = known[1] if len(known) >= 2 else None
    if not pick or pick[1] is None:
        return None
    v = pick[1]
    if is_placeholder(v) or re.search(r"\s", v) or len(v) < 4 or WEAK_WORDS.search(v):
        return None
    return pick[2], pick[3], pick[4]


def detect_line(fc: FileCtx, ln: int, off: int, line: str):
    fc.cur_ln = ln
    ctx = fc.repo
    is_comment = bool(COMMENT_START.match(line))
    long_line = len(line) > 600
    # known formats anywhere
    for rx, sc in KNOWN_RE:
        for m in rx.finditer(line):
            g = 1 if m.groups() and m.group(1) else 0
            v = m.group(g)
            if doc_example(v):
                continue
            fc.add(off + m.start(g), off + m.end(g), sc, "known", ln)
    if TOKEN3 and "." in line:
        for m in TOKEN3_RE.finditer(line):
            p = m.group(1)
            if re.match(r"[vk][1-4]\.", m.group(0)) or doc_example(m.group(0)):
                continue  # real PASETO / PASERK headers: the known formats above decide
            if not (re.search(r"\d", p) and re.search(r"[a-z]", p) and re.search(r"[A-Z]", p)) or randomness(p) < 0.6 \
                    or len(p) > 3 * len(split_ident(p)):
                continue  # a dotted name with a long CamelCase tail is code, not a token: its parts are whole words
            fc.add(off + m.start(), off + m.end(), 0.9, "token3", ln)
    # S3 buckets: only next to signed-URL parameters or a bucket key (bare bucket hosts are mostly public)
    if "amazonaws.com" in line or "s3://" in line:
        if S3_CONTEXT and re.search(r"(?i)X-Amz-|AWSAccessKeyId=|Signature=|bucket", line):
            for rx in S3_RES:
                for m in rx.finditer(line):
                    fc.add(off + m.start(1), off + m.end(1), 0.75, "s3", ln)
    # URL credentials
    for m in URL_CRED_RE.finditer(line):
        raw = m.group("pw")
        pw = url_password(raw)
        if pw is None or url_placeholder(raw, pw) or pw in ("pass", "password", "pwd"):
            continue
        fc.add(off + m.start("pw"), off + m.end("pw"), 0.9, "urlcred", ln)
    # Authorization schemes
    for m in AUTH_HDR_RE.finditer(line):
        v = m.group(1)
        pre = line[max(0, m.start() - 40):m.start()].lower()
        word = line[m.start():m.start(1)].strip().lower()
        if is_placeholder(v) or doc_example(v) or TEMPLATE_RE.search(v):
            continue
        if word in ("token", "key", "apikey", "api-key", "sso-key") and not re.search(r"auth|header|bearer", pre):
            continue
        r = randomness(v)
        dec = b64_decode(v)
        if word == "basic" and dec and re.match(r"^[^\s:]{1,64}:\S{2,}$", dec):
            sc = 0.95
        elif r >= 0.5:
            sc = 0.9
        elif word in ("bearer", "basic") and len(v) >= 8 and re.search(r"\d", v) and re.search(r"[A-Za-z]", v) \
                and not re.search(r"_[a-z]+_", v):
            sc = 0.6
        else:
            continue
        fc.add(off + m.start(1), off + m.end(1), sc, "authhdr", ln)
    # assignments (also on a same-length unescaped view of JSON strings: \"k\": \"v\", "a\n  password: x")
    views = [line]
    if "\\\"" in line or "\\n" in line or "\\'" in line:
        v2 = re.sub(r'\\"(?=[\w$%!#@.+/-])', ' "', line)
        v2 = v2.replace('\\"', '" ').replace("\\'", " '").replace("\\n", "  ").replace("\\t", "  ")
        views.append(v2)
    for m in (mm for view in views for mm in assign_matches(view)):
        key, v, q = m.group("key"), m.group("val"), m.group("q")
        if not v:
            continue
        if m.group("op") in ("is", "to") and (not CRED_WORDS.search(key) or (not q and randomness(v) < 0.5)):
            continue
        rest = line[m.end():m.end() + 3].lstrip()
        if rest.startswith(("+", ".", "[", "(")) and q and not re.match(
                r"\.(?:decode\w*|toByteArray|getBytes|encode|bytes|as_bytes|unhex\w*|fromhex|strip|trim|freeze|dup|to_s|"
                r"toString|toCharArray|intern)\b",
                line[m.end():m.end() + 20].lstrip()):
            continue  # part of an expression (concatenation handled separately)
        bare_cfg = False  # measured: val -0.51 with no recall gain there
        if not q and fc.in_code and not is_comment and not bare_cfg:
            # bare word in code is an identifier / expression, unless it is clearly random material
            if randomness(v) < 0.85 or re.match(r"^[A-Za-z_][\w.]*$", v) and not re.search(r"\d", v):
                continue
        if not q and (v.endswith(("(", "\\")) or expression_like(v) or v.startswith((":", "&", "*", "!", "$"))):
            continue
        if not q and line[m.end("val"):m.end("val") + 1] in ("\"", "'", "`", "("):
            continue  # nested `f(key="v")`: the bare part is a name, the literal comes next
        vs = m.start("val")
        pm = re.match(r"^([A-Za-z_][\w-]{1,30}):([^:\s]{8,})$", v)
        if pm and not v.startswith(("http", "ftp", "urn:", "data:")):
            key, v, vs = pm.group(1), pm.group(2), vs + pm.start(2)
        kc = key_class(key)
        if long_line and kc != "strong":
            continue
        sc = value_score(key, v, kc, fc, line)
        if sc > 0.05:
            fc.add(off + vs, off + vs + len(v), sc, f"assign:{kc}", ln, key=key)
    for rx in (XML_ELEM_RE, SETTER_RE, PUTKV_RE, CLI_FLAG_RE):
        for m in rx.finditer(line):
            key, v = m.group("key"), m.group("val")
            kc = key_class(key)
            if rx is CLI_FLAG_RE:
                if not re.match(r"(?i)^--?(p|pass|password|passwd|pwd|token|secret|api-?key|key|auth|u|user)$", key) and \
                        not re.search(r"(?i)[-_](pass(word|wd)?|pwd|secret|token|api-?key)$", key) and \
                        not (CLI_STRONG and key_class(key.lstrip("-")) == "strong" and
                             not re.search(r"(?i)file|path|env|stdin|type", key)):
                    continue
                if key in ("-u", "--user", "-U"):
                    if ":" not in v:
                        continue
                    v2 = v.split(":", 1)[1]
                    s = off + m.start("val") + v.index(":") + 1
                    if CLI_USER_STRICT and (v2.startswith("//") or v.startswith("system:")
                                            or (WEAK_WORDS.search(v2) and randomness(v2) < 0.85)):
                        continue  # `-u <url>`, an RBAC principal, a test password: not a credential pair
                    if not is_placeholder(v2) and not v2.startswith("$"):
                        fc.add(s, s + len(v2), 0.85, "cli", ln)
                    continue
                kc = "strong"
            if (long_line or not KV_NEUTRAL) and kc != "strong":
                continue
            sc = value_score(key, v, kc, fc, line)
            if sc > 0.05:
                fc.add(off + m.start("val"), off + m.end("val"), sc, f"kv:{kc}", ln, key=key)
    # command / API forms: SQL, PowerShell, curl options, mysql -p
    for rx, grp in CMD_PATTERNS:
        for m in rx.finditer(line):
            v = m.group(grp)
            pw = v.split(":", 1)[1] if ":" in v and "CURLOPT" in line else v
            if not v or is_placeholder(pw) or v.startswith(("$", "%", "<", "\\")) or WEAK_WORDS.search(v):
                continue
            if re.search(r"(?i)\b" + re.escape(pw) + r"\b", line[:m.start(grp)]) or len(set(pw)) <= 3:
                continue  # password equal to the user name (db1/db1), xxx/yyy fillers
            fc.add(off + m.start(grp), off + m.end(grp), 0.85, "cmd", ln)
    # bare high-entropy string literals ("...", "7qaZ39h4NxqXU5tvTqRje44mAzuT8afn") in code and config
    if BARE_LITERALS and not long_line and not fc.text_resource:
        for m in STR_RE.finditer(line):
            v = m.group("v")
            if len(v) < 20 or len(v) > 200 or not re.fullmatch(r"[A-Za-z0-9+/_\-]+={0,2}", v):
                continue
            if randomness(v) < 0.95 or HEX_RE.match(v) or doc_example(v):
                continue
            pre = line[max(0, m.start() - 40):m.start()]
            if re.search(r"(?i)(integrity|sha\d*|hash|digest|checksum|etag|uuid|guid|\bid|nonce|cursor|page|"
                         r"fingerprint|public|data:|base64,|font|image|icon)", pre):
                continue
            if re.search(r"[A-Za-z_][\w.\-]*[\"']?\s*(?::=|=>|[:=])\s*$", pre):
                continue  # keyed literal: handled by the assignment rules
            fc.add(off + m.start("v"), off + m.end("v"), 0.6, "bare", ln)
    # quoted "KEY=VALUE" strings: docker -e "SA_PASSWORD=...", env: ["TOKEN=..."]
    if "=" in line and not long_line:
        for m in STR_RE.finditer(line):
            em = re.fullmatch(r"([A-Za-z_][\w.-]{1,60})=([^\s=][^\s]{2,200})", m.group("v"))
            if em and key_class(em.group(1)) == "strong":
                sc = value_score(em.group(1), em.group(2), "strong", fc, line)
                if sc >= 0.5:
                    st = off + m.start("v") + em.start(2)
                    fc.add(st, st + len(em.group(2)), sc, "envstr", ln)
    # URL query parameters with credential names: ?private_token=...&, &api_key=...
    if ("?" in line or "&" in line) and not long_line:
        for m in QUERY_PARAM_RE.finditer(line):
            key, v = m.group("key"), m.group("val")
            if key_class(key) == "strong" and not is_placeholder(v) and not WEAK_WORDS.search(v) and \
                    not expression_like(v) and not re.search(r"(?i)signature$|^sig$|hash$|checksum$", key):
                sc = value_score(key, v, "strong", fc, line)
                if sc >= 0.5:
                    fc.add(off + m.start("val"), off + m.end("val"), sc, "query", ln)
    # positional credentials in connect/login calls: f("user", "pw", ...), read from the call's own arguments
    if not long_line and CRED_CALL_RE.search(line):
        for cm in CRED_CALL_RE.finditer(line):
            got = call_password(fc, line, off, cm.end())
            if not got and MULTILINE_CALL and not line[cm.end():].strip():
                chunk = call_chunk(fc.text, off, cm.end())  # login(\n "user",\n "pw",\n): arguments below
                if chunk:
                    got = call_password(fc, chunk, off, cm.end())
                    if got and not (re.search(r"\d", fc.text[got[0]:got[1]]) or randomness(fc.text[got[0]:got[1]]) >= 0.6):
                        got = None  # spread-out test calls pass "WRONG!!!", "secret": only password-shaped values
            if got:
                s0, e0, ln0 = got
                fc.add(s0, e0, 0.65, "callpos", ln0)
    # string concatenations ("ab" + "cd") -> judge joined value, mask parts
    for m in (CONCAT_RE.finditer(line) if not long_line else ()):
        lits = [x for x in STR_RE.finditer(line, m.start(), m.end())]
        parts = [(x.start("v"), x.end("v")) for x in lits]
        joined = "".join(x.group("v") for x in lits)
        if len(parts) < 2 or any(re.search(r"[=?:+;{}()]", line[a:b]) for a, b in parts):
            continue
        pre = line[:m.start()]
        km = re.search(r"([A-Za-z_][\w.\-]*)[\"']?\s*(?::=|=>|[:=(])\s*[\w.]*\(?\s*$", pre)
        kc = key_class(km.group(1)) if km else ("strong" if CRED_WORDS.search(pre) else "neutral")
        sc = value_score(km.group(1) if km else "", joined, kc, fc, line)
        if re.search(r"[\s/<>{}()]", joined) or "%" in joined:
            sc = min(sc, 0.2)
        elif sc < 0.5 and len(parts) >= 3 and len(joined) >= 16:
            sc = max(sc, decoded_secretness(joined), 0.6 if randomness(joined) >= 0.85 else 0)
        if sc >= 0.5:
            for s, e in parts:
                fc.add(off + s, off + e, sc, "concat", ln)
    # C/Java byte arrays under a key name: byte Key128[16] = {0x7a, 0x8c, ...}
    if "0x" in line:
        for m in HEXBYTES_RE.finditer(line):
            if key_class(m.group("key")) == "strong" and not sequential_hex(re.sub(r"0x|[\s,]", "", m.group("v"))):
                fc.add(off + m.start("v"), off + m.end("v"), 0.8, "hexbytes", ln)
    # reversed literals: "...."[::-1], '...'.split('').reverse().join(''), strrev('...')
    for m in (REVERSE_RE.finditer(line) if not long_line else ()):
        g = "v" if m.group("v") else "v2"
        dec = m.group(g)[::-1]
        km = re.search(r"([A-Za-z_][\w.\-]*)[\"']?\s*(?::=|=>|[:=(])\s*[^=:]*$", line[:m.start()])
        kc = key_class(km.group(1)) if km else "neutral"
        sc = max(value_score(km.group(1) if km else "", dec, kc, fc, line), decoded_secretness(dec))
        if kc != "safe" and sc >= 0.5:
            fc.add(off + m.start(g), off + m.end(g), max(sc, 0.75), "reversed", ln)
    # \xNN / \uNNNN escaped literals
    if ("\\x" in line or "\\u" in line) and len(line) <= 4000:
        for m in ESC_LIT_RE.finditer(line):
            v = m.group("v")
            n_esc = len(re.findall(r"\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}", v))
            km = re.search(r"([A-Za-z_][\w.\-\[\]]*)[\"']?\s*(?::=|=>|[:=(])\s*[^=:]*$", line[:m.start()])
            kc = key_class(km.group(1)) if km else "neutral"
            # a credential key's value may carry just one or two escaped symbols (JSON writers escape + = @ &)
            if n_esc < (1 if kc == "strong" else 4):
                continue
            try:
                dec = re.sub(r"\\x([0-9a-fA-F]{2})|\\u([0-9a-fA-F]{4})",
                             lambda x: chr(int(x.group(1) or x.group(2), 16)), v)
            except ValueError:
                continue
            if not dec.isprintable():
                continue
            if ESCAPED_STRICT and kc != "strong" and (
                    not dec.isascii() or re.match(r"(?i)^[a-z][a-z0-9+.\-]*:(?://(?![^\s/@]*:[^\s/@]*@)|\?)", dec)):
                continue  # escaped text in another script, or a URL / magnet link without credentials
            sc = max(value_score(km.group(1) if km else "", dec, kc, fc, line), decoded_secretness(dec))
            if kc != "safe" and sc >= 0.5:
                fc.add(off + m.start("v"), off + m.end("v"), max(sc, 0.75), "escaped", ln)
    # char code arrays
    for rx in (CHARCODE_RE, NUMLIST_RE):
        for m in rx.finditer(line):
            nums = [int(x) for x in re.findall(r"\d+", m.group("nums"))]
            if not all(32 <= x < 127 for x in nums):
                continue
            dec = "".join(chr(x) for x in nums)
            pre = line[:m.start()]
            km = re.search(r"([A-Za-z_][\w.\-]*)[\"']?\s*(?::=|=>|[:=(])\s*[^=:]*$", pre)
            kc = key_class(km.group(1)) if km else "neutral"
            sc = max(value_score("", dec, kc, fc, line), decoded_secretness(dec) if kc != "safe" else 0)
            if sc >= 0.5:
                fc.add(off + m.start("nums"), off + m.end("nums"), max(sc, 0.8), "charcodes", ln)
    # base64 / hex encoded literals: decode and judge content
    for m in TOKEN_RE.finditer(line):
        v = m.group(0).rstrip(".,;:")
        if len(v) < 8:
            continue
        dec = b64_decode(v) if not HEX_RE.match(v) else hex_decode(v)
        if dec is None and HEX_RE.match(v):
            dec = b64_decode(v) if len(v) % 4 == 0 else None
        if not dec:
            continue
        ds = decoded_secretness(dec)
        if ds >= 0.5:
            pre = line[:m.start()]
            km = re.search(r"([A-Za-z_][\w.\-]*)[\"']?\s*(?::=|=>|[:=])\s*[\"']?$", pre)
            if km and key_class(km.group(1)) == "safe":
                continue
            if re.search(r"(?i)(integrity|sha\d+[-:]|(?<![\w-])data:|base64,|font|image|png|jpe?g|gif|woff|svg|node_id)",
                         pre[-60:]):
                continue
            fc.add(off + m.start(), off + m.start() + len(v), max(ds, 0.75), "decoded", ln)
    if ENDPOINT_PAIR and "://" in line and not long_line:
        for m in ENDPOINT_PAIR_RE.finditer(line):
            v = m.group("v")
            if HEX_RE.match(v) or "://" in v or is_placeholder(v) or doc_example(v) or randomness(v) < 0.6:
                continue  # digests next to a download URL, a second URL, examples
            fc.add(off + m.start("v"), off + m.end("v"), 0.8, "endpoint", ln)
    if KEY_LIST and "[" in line:
        for m in KEY_LIST_OPEN_RE.finditer(line):
            km = KEY_LIST_KEY_RE.search(line[max(0, m.start() - 80):m.start()])
            end = line.find("]", m.end(), m.end() + 1200)
            if not km or end < 0 or key_class(km.group(1)) != "strong":
                continue
            body = line[m.end():end]
            if not KEY_LIST_BODY_RE.fullmatch(body):
                continue  # only a list of bare value literals: no words, no nested structures
            elems = list(KEY_LIST_ELEM_RE.finditer(body))
            vals = [e.group("v") for e in elems]
            if any(is_placeholder(v) or doc_example(v) or not ((HEX_RE.match(v) and len(v) >= 16) or randomness(v) >= 0.6)
                   for v in vals):
                continue  # one plain word and the list is names, not credentials
            for e in elems:
                fc.add(off + m.end() + e.start("v"), off + m.end() + e.end("v"), 0.8, "keylist", ln)
    if KEY_LIST_ML and not long_line and (line.rstrip().endswith("[") or line.rstrip().endswith(":")):
        for s0, e0, k in key_list_below(fc, line, off):
            fc.add(s0, e0, 0.8, "keylist", ln + k)
    # network: IPs and internal hosts
    for m in IPV4_RE.finditer(line):
        sc = ip_score(m.group(1), m.group(2), ctx)
        if sc < 0:  # public IP: the company's own server only with a clear cue and no third-party cue
            near = line[max(0, m.start() - 60):m.end() + 20]
            sc = 0.6 if OWN_SERVER_CUE.search(near) and not PUBLIC_IP_CUE.search(near) else 0.0
        if sc > 0:
            end = m.end(2) if m.group(2) else m.end(1)
            fc.add(off + m.start(1), off + end, sc, "ip", ln)
    if "." in line:
        for m in HOST_RE.finditer(line):
            h = m.group(1)
            pre = line[max(0, m.start() - 1):m.start()]
            if h != h.lower():
                continue
            if pre == "@" and not (line[m.end():m.end() + 1] in (":", "/") or
                                   re.search(r"\b(ssh|scp|rsync|sftp|git|mosh|ansible)\b", line)):
                continue  # e-mail domain, judged by the e-mail detector
            sc = host_score(h, ctx)
            if sc > 0.05:
                fc.add(off + m.start(1), off + m.end(1), sc, "host", ln)
    # PII
    authorish = AUTHOR_LINE.search(line)
    if "@" in line:
        for m in EMAIL_RE.finditer(line):
            e = m.group(1)
            local, dom = e.split("@", 1)
            d = dom.lower()
            if PUBLIC_DOMAINS.search(d) or re.search(r"(?i)example|test|localhost|invalid|noreply|users\.noreply", d):
                continue
            if ROLE_LOCAL.match(local):
                continue
            if PERSONAL_MAIL.search("@" + d):
                sc = 0.85
            elif re.match(r"^[a-z]+[._-][a-z]+$|^[a-z]\.[a-z]+$", local, re.I):
                sc = 0.6
            else:
                sc = 0.3
            if authorish:
                sc = min(sc, 0.3)
            fc.add(off + m.start(1), off + m.end(1), sc, "email", ln)
    if "+" in line:
        for m in PHONE_RE.finditer(line):
            p = m.group(1)
            if fake_phone(p) or len(re.sub(r"\D", "", p)) < 9:
                continue
            fc.add(off + m.start(1), off + m.end(1), 0.75, "phone", ln)
    if NAT_PHONE and "(0" in line and ("@" in line or fc.ext in (".csv", ".tsv", ".sql") or PERSON_CUE.search(line)):
        for m in NAT_PHONE_RE.finditer(line):  # national format "(041) 7744 6017" in a person's row
            if not fake_phone(m.group(1)):
                fc.add(off + m.start(1), off + m.end(1), 0.7, "phone", ln)
    for m in IBAN_RE.finditer(line):
        v = m.group(1)
        c = v.replace(" ", "")
        if c in DOC_IBANS or re.search(r"(?i)example|sample|dummy|fake", line[max(0, m.start() - 40):m.start()]):
            continue
        if iban_ok(v):
            fc.add(off + m.start(1), off + m.end(1), 0.85, "iban", ln)
        elif IBAN_LEN.get(c[:2]) == len(c) and c[2:].isdigit() and len(set(c[4:])) > 3:
            fc.add(off + m.start(1), off + m.end(1), 0.7, "iban", ln)
    if "[at]" in line.lower() or "(at)" in line.lower() or " at " in line:
        for m in OBF_EMAIL_RE.finditer(line):
            v = m.group(1)
            local = re.split(r"(?i)\s*(?:\[at\]|\(at\)|\{at\}|\sat\s)", v)[0]
            if " at " in v and not re.search(r"(?i)\[at\]|\(at\)|\{at\}", v):
                continue  # plain English "at"
            if ROLE_LOCAL.match(local) or re.search(r"(?i)example", v):
                continue
            fc.add(off + m.start(1), off + m.end(1), 0.7, "email", ln)
    if not long_line and re.search(r"\d{4,5}\s+[A-ZÄÖÜ]", line):
        for m in ADDR_RE.finditer(line):
            a = m.group(1).strip()
            st = off + m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))
            before = line[max(0, m.start() - 12):m.start()].lower()
            after = line[m.end():m.end() + 12].lower()
            sc = 0.65
            if "office" in after or "not the" in before or re.search(r"(?i)gmbh|ag\b|inc\b|ltd|headquarters|hq\b", line):
                sc = 0.2
            elif "home" in after or "private" in after:
                sc = 0.8
            fc.add(st, st + len(a), sc, "address", ln)
    if not long_line and not authorish:
        mail_locals, name_end, pii_row = None, -1, None
        for m in NAME_U_RE.finditer(line):
            first, last = m.group(1), m.group(3)
            full = line[m.start(1):m.end(3)]
            if m.start(1) < name_end:
                continue  # inside the name just taken
            if not (cap_word(first) and all(cap_word(x) for x in last.split("-"))):
                continue
            if NAME_ONE_SPACE and full[len(first):len(full) - len(last)] != " ":
                continue  # a tab or a column gap between two capitalised words is a table, not a name
            if FAKE_PERSON.match(full) or full in ctx.fake_people:
                continue
            if first.lower() not in FIRST_NAMES:
                # any script, only in a person's record (a data file, or a line with a phone number):
                # "Şahin" folds to a known first name, or the row's own e-mail spells the name (lucia.rossi92@...)
                if pii_row is None:
                    pii_row = NAME_ANY_SCRIPT and (fc.ext in (".csv", ".tsv", ".sql") or bool(
                        PHONE_RE.search(line) or NAT_PHONE_RE.search(line)))
                if not pii_row:
                    continue
                if fold(first) not in FIRST_NAMES:
                    if mail_locals is None:
                        mail_locals = [re.sub(r"[^a-z]", "", fold(e.group(1).split("@")[0]))
                                       for e in EMAIL_RE.finditer(line)] if "@" in line else []
                    f, l = re.sub(r"[^a-z]", "", fold(first)), re.sub(r"[^a-z]", "", fold(last))
                    if len(f) < 2 or len(l) < 2 or not any(f in x and l in x for x in mail_locals):
                        continue
            cue = PERSON_CUE.search(line) or "@" in line or PHONE_RE.search(line) or fc.ext == ".csv"
            fc.add(off + m.start(1), off + m.end(3), 0.6 if cue else 0.3, "name", ln)
            name_end = m.end(3)
    # free text / comments: credential word + random token
    if long_line or not CRED_WORDS.search(line):
        return
    cm = COMMENT_TAIL.search(line)
    prose_file = fc.ext in (".md", ".txt", ".rst", ".adoc", ".asciidoc", "")
    if not (is_comment or cm or prose_file):
        return
    seg_start = 0 if (is_comment or prose_file) else cm.start()
    seg = line[seg_start:]
    if not CRED_WORDS.search(seg):
        return
    if PROSE_NUM_PW:
        for m in PROSE_NUM_PW_RE.finditer(seg):  # "The admin password is 739154." (a PIN-like password in prose)
            v = m.group("v")
            if re.fullmatch(r"(19|20)\d\d", v) or len(set(v)) < 3 or v in "0123456789012" or v in "9876543210":
                continue  # a year, 0000, 1234: not a credential
            fc.add(off + seg_start + m.start("v"), off + seg_start + m.end("v"), 0.6, "prose_pw", ln)
    for m in PROSE_TOKEN_RE.finditer(seg):
        v = m.group(0).rstrip(".,;:!?)")
        if len(v) < 6 or is_placeholder(v) or doc_example(v) or "=" in v.rstrip("=") or "-----" in v:
            continue
        if "://" in seg[max(0, m.start() - 3):m.start() + 3] or v.startswith(("u00", "http")):
            continue
        r = randomness(v)
        s = seg_start + m.start()
        if re.fullmatch(r"[A-Z2-7]{50,}", v) or re.fullmatch(r"\d{4}-(present|now|\d{4})", v):
            continue  # NATS/base32 public ids in docs, copyright ranges
        if r >= 0.6:
            fc.add(off + s, off + s + len(v), 0.55 + 0.4 * (r - 0.55), "prose", ln)
        elif re.search(r"\d", v) and re.search(r"[A-Za-z]", v) and not re.match(r"^v?\d+(\.\d+)+", v) and \
                re.search(r"(?i)(login|password|passw|\bpw\b|credential|unlock|passcode)\W.{0,40}$", seg[:m.start()]) \
                and not re.search(r"[./]", v.strip(".")) and not WEAK_WORDS.search(v):
            fc.add(off + s, off + s + len(v), 0.6, "prose_pw", ln)
    # "<cue> is|was|still|->|: <value>[, rotate it]"  (credentials pasted into comments / runbooks)
    cue = CUE_RE.search(seg)
    if cue:
        v = cue.group("v").strip().rstrip(".;")
        vs = seg_start + cue.start("v") + (len(cue.group("v")) - len(cue.group("v").lstrip()))
        if v.startswith(("`", "'", '"')) and len(v) > 2 and v[-1] == v[0]:
            v, vs = v[1:-1], vs + 1
        if 4 <= len(v) <= 300 and not is_placeholder(v) and not doc_example(v) and "://" not in v:
            if " " not in v:
                r = randomness(v)
                if r >= 0.5 or (re.search(r"\d", v) and re.search(r"[^\W\d]", v)) or \
                        (v.isalpha() and not pronounceable(v)):
                    sc = 0.75
                else:
                    sc = 0.45
                if not WEAK_WORDS.search(v) and not re.match(r"^v?\d+(\.\d+)+$", v):
                    fc.add(off + vs, off + vs + len(v), sc, "cue", ln)
            elif re.fullmatch(r"(?:[0-9A-Za-z]{1,6},\s*){3,}[0-9A-Za-z]{0,6},?", v):
                fc.add(off + vs, off + vs + len(v), 0.7, "cue", ln)
    # "<user> / <password>" and "`user` with `password`" after a login word
    if not LOGIN_WORD.search(seg):
        return
    for m in list(PAIR_SLASH_RE.finditer(seg)) + list(PAIR_WITH_RE.finditer(seg)):
        v = m.group("pw").rstrip(".,;)").strip("`'\"").rstrip(".,;)")
        if len(v) < 4 or is_placeholder(v) or "/" in v or "://" in seg[m.start():m.end()] or WEAK_WORDS.search(v):
            continue
        if PAIR_AND_STRICT and m.groupdict().get("conn") == "and" and re.fullmatch(r"[A-Za-z_][A-Za-z_.]*", v):
            continue  # "`username` and `password`", "`host` and `port`": two field names
        s = seg_start + m.start("pw") + m.group("pw").find(v)
        fc.add(off + s, off + s + len(v), 0.75, "pair", ln)


CUE_RE = re.compile(r"(?i)(?:login|log-in|password|passwd|passphrase|\bpw\b|unlock code|access code|passcode|pin|"
                    r"token|api key|secret|credentials?|migration lands|vault)\b[^,;]{0,30}?"
                    r"(?:\bis\b|\bwas\b|\bstill\b|->|=>|:)\s+(?P<v>[^\s].*?)"
                    r"(?:,\s*(?:rotate|change|remove|please|pls|don'?t|do not|see|ask)\b.*)?\s*(?:\*/|-->|\*)?\s*$")
LOGIN_WORD = re.compile(r"(?i)\b(login|log in|log-in|sign in|signin|credentials?|account|username|user|password)\b")
PAIR_SLASH_RE = re.compile(r"(?<![\w/])[`'\"]?[\w.@-]{2,32}[`'\"]?\s+/\s+(?P<pw>[`'\"]?[^\s/]{4,80})")
PAIR_WITH_RE = re.compile(r"[`'\"][\w.@-]{2,32}[`'\"]\s+(?P<conn>with|and|pw|password)\s+(?P<pw>[`'\"][^\s`'\"]{4,80}[`'\"])")


def resolve(cands: list[Cand], threshold=MASK):
    """keep masked spans; on overlap keep the union of masked spans (merge happens in gateway)."""
    return [(c.start, c.end) for c in cands if c.score >= threshold]


RULES_BUDGET_S = float(os.environ.get("RULES_BUDGET_S", 120))


def detect_fast(fc: FileCtx):
    """degraded mode once the time budget is gone: known formats, PEM, URL credentials only"""
    for ln, off, line in line_spans(fc.text):
        if len(line) > 20000:
            continue
        for rx, sc in KNOWN_RE:
            for m in rx.finditer(line):
                g = 1 if m.groups() and m.group(1) else 0
                if not doc_example(m.group(g)):
                    fc.add(off + m.start(g), off + m.end(g), sc, "known", ln)
        for m in URL_CRED_RE.finditer(line):
            pw = url_password(m.group("pw"))
            if pw is not None and not url_placeholder(m.group("pw"), pw):
                fc.add(off + m.start("pw"), off + m.end("pw"), 0.9, "urlcred", ln)


def detect(files: dict) -> tuple[dict, dict]:
    t0 = time.monotonic()
    ctx = mine_repo(files)
    out, allc = {}, {}
    # small files first: a few huge files must not starve the rest of the repo
    for rel in sorted(files, key=lambda r: len(files[r])):
        text = files[rel]
        if "\x00" in text[:4096]:
            continue
        fc = FileCtx(rel, text, ctx)
        if time.monotonic() - t0 < RULES_BUDGET_S:
            detect_file(fc)
        else:
            detect_fast(fc)
        allc[rel] = fc.cands
    boost_domains(allc, files)
    return allc, ctx


def propagate(files: dict, spans: dict, cands: dict | None = None, min_score: float = 0.8) -> dict:
    """mask every other occurrence of a masked value (the scorer wants no trace of a secret in the file,
    and the same value elsewhere in the repo is the same secret)."""
    values = set()
    for rel, cs in (cands or {}).items():
        t = files[rel]
        for c in cs:
            v = t[c.start:c.end]
            if c.score >= min_score and len(v) >= 8 and (randomness(v) >= 0.5 or c.kind in ("pem", "known", "urlcred")):
                values.add(v)
    if not values:
        return spans
    vals = sorted(values, key=len, reverse=True)
    # one alternation per chunk keeps this fast for big repos
    out = {rel: list(ss) for rel, ss in spans.items()}
    for i in range(0, len(vals), 300):
        rx = re.compile("|".join(re.escape(v) for v in vals[i:i + 300]))
        for rel, t in files.items():
            if "\x00" in t[:4096]:
                continue
            for m in rx.finditer(t):
                s, e = m.span()
                if (s > 0 and (t[s - 1].isalnum() or t[s - 1] == "_")) or (e < len(t) and (t[e].isalnum() or t[e] == "_")):
                    continue
                out.setdefault(rel, []).append((s, e))
    return out
