#!/usr/bin/env python3
"""Generate a synthetic holdout benchmark in the organizers' format.

    python3 holdout_synth/gen.py --out holdout_synth/bench --repos 120 --seed 2026

Every repo is fully synthetic (source "synthetic"), so organizers/score.py counts any masked segment that
touches neither a labelled secret nor a labelled decoy as collateral over-masking. Labels carry an extra
"kind" field (ignored by score.py) that tools in this folder use for a finer breakdown.

The file types, secret kinds and disguises here were chosen to differ from bench/dev on purpose: renamed
and non-English variable names, secrets inside notebooks, Dockerfiles, CI configs, kubeconfigs, YAML inside
JSON strings, URL- and JSON-escaped values, reversed strings, multi-line keys, plus traps that look secret
but are not (digests, UUIDs, public keys, vendor example keys, placeholders, public infrastructure).
Values are random and never copied from bench/dev.
"""
from __future__ import annotations

import argparse
import base64
import codecs
import hashlib
import json
import random
import string
import urllib.parse
from pathlib import Path

R = random.Random()

# ---------------------------------------------------------------- vocab (fresh, not from bench/dev)
COMPANIES = ["tannenhof", "silvermoss", "orbiq", "kranichwerk", "lumenvale", "bergfeld", "copperline",
             "nebulon", "vireo", "holmgard", "saffronbay", "quillstone", "marisol", "petrafin", "ostwind",
             "galdur", "brixmont", "yildizsoft", "aurelpay", "fjordline"]
TLDS = ["io", "de", "com", "net", "eu", "tech"]
INTERNAL_SUFFIX = ["internal", "corp", "lan", "intra", "priv", "svc.cluster.local", "local"]
SERVICES = ["ledger", "billing", "auth", "kafka", "pg", "mysql", "redis", "vault", "grafana", "sftp", "ldap",
            "minio", "es", "rabbit", "jenkins", "nexus", "harbor", "keycloak", "payroll", "crm", "hr", "etl"]
ENVS = ["prod", "stg", "uat", "dev", "eu1", "fra", "ams"]
FIRST = ["Ayşe", "Mehmet", "Elif", "Can", "Lucía", "Javier", "Zofia", "Piotr", "Haruto", "Yui", "Amara",
         "Kwame", "Ingrid", "Sven", "Chiara", "Matteo", "Nadia", "Omar", "Priya", "Arjun", "Chloé", "Théo",
         "Olga", "Dmitri", "Fatima", "Youssef", "Emre", "Selin", "Bruno", "Inês"]
LAST = ["Yılmaz", "Demir", "Kaya", "García", "Fernández", "Kowalski", "Nowak", "Tanaka", "Sato", "Okafor",
        "Mensah", "Lindqvist", "Berg", "Rossi", "Bianchi", "Haddad", "Rahman", "Sharma", "Patel", "Dubois",
        "Lefèvre", "Ivanova", "Petrov", "El Amrani", "Öztürk", "Şahin", "Costa", "Silva", "Moreau", "Novak"]
MAILHOSTS = ["gmail.com", "outlook.com", "yahoo.com", "proton.me", "icloud.com", "web.de", "hotmail.com",
             "yandex.ru", "mail.com", "gmx.at"]
WORDS = ["harbor", "falcon", "lantern", "maple", "cobalt", "ember", "tundra", "mosaic", "orchid", "quartz",
         "nomad", "zephyr", "glacier", "saffron", "violet", "pepper", "rocket", "canyon", "meadow", "thistle",
         "güneş", "deniz", "kartal", "montaña", "estrella", "sonne", "wald", "jabłko", "sakura", "zvezda"]
SYMS = "!#$%&*+-=?@^_."


def co():
    return R.choice(COMPANIES)


def rnd(n, alphabet=string.ascii_letters + string.digits):
    return "".join(R.choice(alphabet) for _ in range(n))


def hexs(n):
    return rnd(n, "0123456789abcdef")


def b64(s: str | bytes) -> str:
    return base64.b64encode(s.encode() if isinstance(s, str) else s).decode()


def uuid4():
    h = hexs(32)
    return f"{h[:8]}-{h[8:12]}-4{h[13:16]}-{R.choice('89ab')}{h[17:20]}-{h[20:32]}"


# ---------------------------------------------------------------- secret value makers
def password():
    k = R.random()
    if k < 0.3:
        return R.choice(WORDS).capitalize() + str(R.randint(1960, 2025)) + R.choice(SYMS)
    if k < 0.5:
        return "-".join(R.choice(WORDS) for _ in range(R.randint(3, 4))) + str(R.randint(1, 99))
    if k < 0.75:
        return rnd(R.randint(12, 20), string.ascii_letters + string.digits + "!#%*+-=?@^_")
    if k < 0.9:
        return rnd(R.randint(6, 9), string.ascii_letters + string.digits) + R.choice(SYMS)
    return R.choice(WORDS) + R.choice(SYMS) + R.choice(WORDS).upper() + str(R.randint(10, 99))


def internal_ip():
    k = R.random()
    if k < 0.4:
        return f"10.{R.randint(0, 255)}.{R.randint(0, 255)}.{R.randint(2, 254)}"
    if k < 0.7:
        return f"172.{R.randint(18, 31)}.{R.randint(0, 255)}.{R.randint(2, 254)}"
    if k < 0.9:
        return f"192.168.{R.randint(2, 254)}.{R.randint(2, 254)}"
    return f"100.{R.randint(64, 127)}.{R.randint(0, 255)}.{R.randint(2, 254)}"  # CGNAT / tailscale


def owned_public_ip():  # company-owned addresses (VPN gateway, office egress): sensitive in context
    return f"{R.choice([31, 46, 62, 77, 81, 89, 94, 109, 151, 176, 185, 212, 217])}.{R.randint(0, 255)}." \
           f"{R.randint(0, 255)}.{R.randint(2, 254)}"


def internal_host(c=None):
    c = c or co()
    k = R.random()
    svc, env = R.choice(SERVICES), R.choice(ENVS)
    if k < 0.35:
        return f"{svc}-{env}-{R.randint(1, 9):02d}.{c}.{R.choice(INTERNAL_SUFFIX[:5])}"
    if k < 0.55:
        return f"{svc}.{R.choice(['default', 'payments', 'platform', 'data'])}.svc.cluster.local"
    if k < 0.75:
        return f"{svc}-{env}.{hexs(12)}.{R.choice(['eu-west-1', 'eu-central-1', 'us-east-2'])}.rds.amazonaws.com"
    if k < 0.9:
        return f"{svc}.{env}.{c}-int.{R.choice(TLDS)}"
    return f"{svc}{R.randint(1, 4)}.{c}.local"


def person():
    f, l = R.choice(FIRST), R.choice(LAST)
    asc = (f + "." + l).lower().translate(str.maketrans("ışçöüğéèêíóúñłąęôîïÖŞÇÜĞİ ", "iscougeeeiounlaeoiiOSCUGI_"))
    return f"{f} {l}", f"{asc}{R.choice(['', str(R.randint(1, 99))])}@{R.choice(MAILHOSTS)}"


def phone():
    return R.choice([
        lambda: f"+90 5{R.randint(30, 59)} {R.randint(100, 999)} {R.randint(10, 99)} {R.randint(10, 99)}",
        lambda: f"+34 6{R.randint(10, 99)} {R.randint(100, 999)} {R.randint(100, 999)}",
        lambda: f"+48 {R.randint(500, 799)}-{R.randint(100, 999)}-{R.randint(100, 999)}",
        lambda: f"(0{R.randint(30, 89)}) {R.randint(1000, 9999)} {R.randint(1000, 9999)}",
        lambda: f"+81 90-{R.randint(1000, 9999)}-{R.randint(1000, 9999)}",
        lambda: f"+44 7{R.randint(100, 999)} {R.randint(100000, 999999)}",
    ])()


def iban():
    cc = R.choice(["TR", "ES", "PL", "FR", "IT", "NL"])
    ln = {"TR": 24, "ES": 22, "PL": 26, "FR": 25, "IT": 25, "NL": 16}[cc]
    return cc + str(R.randint(10, 99)) + rnd(ln - 2, string.digits)


API_KINDS = {
    "stripe": lambda: "sk" "_live_" + rnd(R.choice([24, 99])),
    "github_pat": lambda: "gh" "p_" + rnd(36),
    "github_fine": lambda: "github" "_pat_" + rnd(22) + "_" + rnd(59),
    "gitlab": lambda: "glp" "at-" + rnd(20, string.ascii_letters + string.digits + "-_"),
    "slack_bot": lambda: "xo" f"xb-{R.randint(10**10, 10**11)}-{R.randint(10**12, 10**13)}-{rnd(24)}",
    "sendgrid": lambda: "S" "G." + rnd(22, string.ascii_letters + string.digits + "-_") + "." + rnd(43, string.ascii_letters + string.digits + "-_"),
    "openai": lambda: "sk" "-proj-" + rnd(48, string.ascii_letters + string.digits + "-_"),
    "anthropic_like": lambda: "sk" "-ant-api03-" + rnd(80, string.ascii_letters + string.digits + "-_") + "AA",
    "google": lambda: "AI" "za" + rnd(35, string.ascii_letters + string.digits + "-_"),
    "huggingface": lambda: "h" "f_" + rnd(34),
    "mailgun": lambda: "ke" "y-" + hexs(32),
    "datadog": lambda: hexs(32),
    "twilio_sid": lambda: "AC" + hexs(32),
    "shopify": lambda: "shp" "at_" + hexs(32),
    "doppler": lambda: "dp" ".st.prd." + rnd(43),
    "vault": lambda: "hv" "s." + rnd(90, string.ascii_letters + string.digits + "_-"),
    "pypi": lambda: "pypi" "-AgEIcHlwaS5vcmc" + rnd(60, string.ascii_letters + string.digits + "-_"),
    "npm": lambda: "np" "m_" + rnd(36),
    "generic32": lambda: rnd(32),
    "generic40": lambda: rnd(40, string.ascii_lowercase + string.digits),
}


def api_key(kind=None):
    kind = kind or R.choice(list(API_KINDS))
    return kind, API_KINDS[kind]()


def aws_pair():
    return "AK" "IA" + rnd(16, string.ascii_uppercase + "234567"), rnd(40, string.ascii_letters + string.digits + "/+")


def jwt():
    hdr = b64(json.dumps({"alg": R.choice(["HS256", "RS256"]), "typ": "JWT"}, separators=(",", ":"))).rstrip("=")
    body = b64(json.dumps({"sub": str(R.randint(1000, 99999)), "role": R.choice(["admin", "svc", "user"]),
                           "iat": R.randint(1700000000, 1800000000)}, separators=(",", ":"))).rstrip("=")
    body = body.replace("+", "-").replace("/", "_")
    return f"{hdr}.{body}.{rnd(43, string.ascii_letters + string.digits + '-_')}"


def pem_body(n_lines=None):
    n = n_lines or R.randint(8, 25)
    raw = base64.b64encode(bytes(R.getrandbits(8) for _ in range(48 * n + R.randint(5, 40)))).decode()
    raw = "MIIE" + raw[4:]
    return [raw[i:i + 64] for i in range(0, len(raw), 64)]


# ---------------------------------------------------------------- decoy value makers
def sha256():
    return hexs(64)


def gitsha():
    return hexs(40)


def integrity():
    return "sha512-" + b64(bytes(R.getrandbits(8) for _ in range(64)))


def version():
    return f"{R.randint(0, 9)}.{R.randint(0, 30)}.{R.randint(0, 40)}"


EXAMPLE_KEYS = ["AKIA" "IOSFODNN7" "EXAMPLE", "wJalrXUtnFEMI/" "K7MDENG/bPxRfiCY" "EXAMPLEKEY",
                "sk" "_test_" "4eC39HqLyjWDarjtT1zdp7dc", "xo" "xb-not-a-real-token", "gh" "p_" + "X" * 36,
                "AI" "zaSyDUMMYKEY-replace-me", "your-api-key-here", "<YOUR_TOKEN>", "<password>", "changeme-in-prod"]
PLACEHOLDERS = ["${DB_PASSWORD}", "${{ secrets.DEPLOY_TOKEN }}", "{{ .Values.redis.password }}", "%(SMTP_PASS)s",
                "os.environ['API_KEY']", "$(cat /run/secrets/pg_pw)", "********", "REDACTED", "<redacted>",
                "process.env.STRIPE_KEY", "${env:REGISTRY_TOKEN}", "{{ vault_db_password }}"]
PUBLIC_HOSTS = ["registry.npmjs.org", "pypi.org", "api.github.com", "pool.ntp.org", "time.cloudflare.com",
                "fonts.googleapis.com", "cdn.jsdelivr.net", "login.microsoftonline.com", "oauth2.googleapis.com",
                "hooks.slack.com", "sts.amazonaws.com", "ghcr.io", "quay.io", "docker.io"]
PUBLIC_IPS = ["8.8.8.8", "1.1.1.1", "9.9.9.9", "208.67.222.222", "140.82.121.4", "162.159.200.1"]
LOCAL_IPS = ["127.0.0.1", "0.0.0.0", "172.17.0.1", "169.254.169.254", "255.255.255.0", "10.0.0.0/8",
             "192.168.0.0/16"]


# ---------------------------------------------------------------- file builder
class F:
    def __init__(self, path):
        self.path, self.lines, self.secrets, self.decoys = path, [], [], []

    def add(self, line="", secrets=(), decoys=()):
        ln = len(self.lines) + 1
        assert "\n" not in line, line
        for s in secrets:
            st = line.find(s["value"])
            assert st >= 0, (s["value"], line)
            self.secrets.append({"file": self.path, "line": ln, "start": st, "end": st + len(s["value"]),
                                 "category": s["cat"], "mutation": s["mut"], "forms": s["forms"],
                                 "multiline": False, "source": "synthetic", "kind": s["kind"]})
        for d in decoys:
            assert d in line, (d, line)
            self.decoys.append({"file": self.path, "line": ln, "value": d, "source": "synthetic"})
        self.lines.append(line)
        return self

    def block(self, header, body, footer, cat, mut, kind, indent=""):
        start = len(self.lines) + 1
        self.lines.append(indent + header)
        for b in body:
            self.lines.append(indent + b)
        self.lines.append(indent + footer)
        self.secrets.append({"file": self.path, "line": start, "line_end": len(self.lines), "start": 0,
                             "end": len(self.lines[-1]), "category": cat, "mutation": mut, "forms": list(body),
                             "multiline": True, "source": "synthetic", "kind": kind})

    def text(self):
        return "\n".join(self.lines) + "\n"


def S(value, cat, mut, kind, forms=None):
    return {"value": value, "cat": cat, "mut": mut, "kind": kind, "forms": forms or [value]}


def filler_py(f, n):
    for _ in range(n):
        name = R.choice(["load", "parse", "render", "fetch", "merge", "split", "build"]) + "_" + R.choice(WORDS[:20])
        f.add(f"def {name}(items, limit={R.randint(1, 500)}):")
        f.add(f"    return [x for x in items if x is not None][:limit]")
        f.add("")


# ---------------------------------------------------------------- templates: each returns a list of F
def t_env(c):
    f = F(R.choice([".env", ".env.production", "deploy/.env.staging", "config/app.env"]))
    pw, ip, host = password(), internal_ip(), internal_host(c)
    k1, a1 = api_key()
    var = R.choice(["DB_PASSWD", "PG_PASS", "MYSQL_PWD", "DB_KENNWORT", "VERITABANI_SIFRE", "BD_CLAVE",
                    "POSTGRES_PW", "SQL_ACCESS"])
    f.add(f"# {c} {R.choice(ENVS)} settings")
    f.add(f"APP_VERSION={version()}")
    f.add(f"DB_HOST={host}", [S(host, "Internal Host", "synth:plain", "env_host")])
    f.add(f"{var}={pw}", [S(pw, "Password", "synth:rename" if var not in ("DB_PASSWD", "PG_PASS") else "synth:plain", "env_pw")])
    f.add(f"CACHE_ADDR={ip}:6379", [S(ip, "Internal IP", "synth:plain", "env_ip")])
    name = R.choice(["PAYMENT_SK", "UPSTREAM_CRED", "PARTNER_ACCESS", "INTEGRATION_KEY", "X_SVC_AUTH"])
    f.add(f"{name}=\"{a1}\"", [S(a1, "API", "synth:rename", "api_" + k1)])
    u = uuid4()
    f.add(f"TENANT_ID={u}", decoys=[u])
    sha = gitsha()
    f.add(f"BUILD_COMMIT={sha}", decoys=[sha])
    ph = R.choice(PLACEHOLDERS)
    f.add(f"SMTP_PASSWORD={ph}", decoys=[ph])
    ex = R.choice(EXAMPLE_KEYS)
    f.add(f"# e.g. SAMPLE_KEY={ex}", decoys=[ex])
    if R.random() < 0.5:
        dsn_key = hexs(32)
        f.add(f"SENTRY_DSN=https://{dsn_key}@o{R.randint(10**5, 10**6)}.ingest.sentry.io/{R.randint(10**6, 10**7)}",
              [S(dsn_key, "Token", "synth:plain", "sentry_dsn")])
    return [f]


def t_dockerfile(c):
    f = F(R.choice(["Dockerfile", "docker/api.Dockerfile", "build/Dockerfile.worker"]))
    dig = sha256()
    f.add(f"FROM python:3.12-slim@sha256:{dig}", decoys=[dig])
    mail = f"platform@{c}.{R.choice(TLDS)}"
    f.add(f'LABEL maintainer="{mail}"', decoys=[mail])
    k, tok = api_key(R.choice(["npm", "github_pat", "pypi"]))
    f.add(f"ARG {R.choice(['NPM_TOKEN', 'PIP_EXTRA_TOKEN', 'GH_PKG'])}={tok}", [S(tok, "Token", "synth:plain", "docker_arg_" + k)])
    pw = password()
    env = R.choice(["APP_SECRET_PHRASE", "MQ_ZUGANG", "SVC_PASSPHRASE", "PASSWORT_DIENST"])
    f.add(f"ENV {env}={pw} \\", [S(pw, "Password", "synth:rename", "docker_env_pw")])
    f.add(f"    LOG_LEVEL=info PORT={R.randint(3000, 9000)}")
    f.add("WORKDIR /srv/app")
    host, u, p = internal_host(c), R.choice(["deploy", "ci", "builder"]), password()
    f.add(f"RUN curl -fsSL -u {u}:{p} https://{host}/artifacts/app.tar.gz | tar xz",
          [S(p, "Password", "synth:context", "docker_curl_u"), S(host, "Internal Host", "synth:context", "docker_curl_host")])
    pub = R.choice(PUBLIC_HOSTS[:3])
    f.add(f"RUN pip install --index-url https://{pub}/simple -r requirements.txt", decoys=[pub])
    f.add('CMD ["python", "-m", "app"]')
    return [f]


def t_gha(c):
    f = F(R.choice([".github/workflows/deploy.yml", ".github/workflows/release.yaml", ".github/workflows/nightly.yml"]))
    f.add("name: deploy")
    f.add("on: [push]")
    f.add("env:")
    ph = "${{ secrets.DEPLOY_TOKEN }}"
    f.add(f"  DEPLOY_TOKEN: {ph}", decoys=[ph])
    t1, t2, t3 = "T" + rnd(8, string.ascii_uppercase + string.digits), "B" + rnd(10, string.ascii_uppercase + string.digits), rnd(24)
    f.add(f"  NOTIFY_URL: https://hooks.slack.com/" f"services/{t1}/{t2}/{t3}",
          [S(f"{t1}/{t2}/{t3}", "Token", "synth:plain", "slack_webhook")])
    f.add("jobs:")
    f.add("  ship:")
    f.add("    runs-on: ubuntu-latest")
    f.add("    steps:")
    sha = gitsha()
    f.add(f"      - uses: actions/checkout@{sha}", decoys=[sha])
    k, tok = api_key(R.choice(["doppler", "vault", "generic40"]))
    f.add("      - name: fetch config")
    f.add(f"        run: cfgtool pull --auth {tok} --project {c}", [S(tok, "Token", "synth:context", "cli_flag_" + k)])
    ip = internal_ip()
    f.add(f"      - run: ssh -o StrictHostKeyChecking=no deploy@{ip} 'systemctl restart app'",
          [S(ip, "Internal IP", "synth:context", "ci_ssh_ip")])
    return [f]


def t_gitlab(c):
    f = F(".gitlab-ci.yml")
    reg, u, p = internal_host(c), "ci-bot", password()
    auth = b64(f"{u}:{p}")
    f.add("variables:")
    f.add(f"  DOCKER_AUTH_CONFIG: '{{\"auths\":{{\"{reg}\":{{\"auth\":\"{auth}\"}}}}}}'",
          [S(auth, "Basic Authorization", "synth:b64", "docker_auth_b64", [auth, f"{u}:{p}"]),
           S(reg, "Internal Host", "synth:nested", "docker_auth_host")])
    f.add(f"  IMAGE_TAG: \"{version()}\"")
    f.add("stages: [test, deploy]")
    f.add("deploy:")
    f.add("  stage: deploy")
    f.add("  script:")
    pw = password()
    f.add(f"    - mysql -h 127.0.0.1 -u root -p'{pw}' < schema.sql", [S(pw, "Password", "synth:context", "mysql_cli_pw")],
          decoys=["127.0.0.1"])
    return [f]


def t_notebook(c):
    path = R.choice(["notebooks/exploration.ipynb", "analysis/churn.ipynb", "nb/Untitled1.ipynb"])
    k, key = api_key(R.choice(["openai", "anthropic_like", "huggingface", "google"]))
    pw, ip = password(), internal_ip()
    name, mail = person()
    u = uuid4()
    cells = [
        {"cell_type": "code", "execution_count": 1, "metadata": {}, "outputs": [],
         "source": ["import os\n", "import pandas as pd\n", f"client = Client(api_key=\"{key}\")\n"]},
        {"cell_type": "code", "execution_count": 2, "metadata": {}, "outputs": [
            {"name": "stdout", "output_type": "stream", "text": [f"connected as {mail}\n", f"run {u}\n"]}],
         "source": [f"conn = psycopg2.connect(host=\"{ip}\", user=\"analyst\", password=\"{pw}\")\n"]},
    ]
    nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
    f = F(path)
    for line in json.dumps(nb, indent=1, ensure_ascii=False).split("\n"):
        secs, decs = [], []
        if key in line:
            secs.append(S(key, "API", "synth:nested", "nb_" + k))
        if pw in line:
            secs.append(S(pw, "Password", "synth:nested", "nb_pw"))
        if ip in line:
            secs.append(S(ip, "Internal IP", "synth:nested", "nb_ip"))
        if mail in line:
            secs.append(S(mail, "PII", "synth:nested", "nb_email"))
        if u in line:
            decs.append(u)
        f.add(line, secs, decs)
    return [f]


def t_kubeconfig(c):
    f = F(R.choice(["deploy/kubeconfig.yaml", "ops/k8s/admin.conf.yaml", ".kube/config.yaml"]))
    ip = internal_ip()
    body = pem_body(R.randint(10, 20))
    key_b64 = b64("-----BEGIN RSA PRIVATE" " KEY-----\n" + "\n".join(body) + "\n-----END RSA PRIVATE" " KEY-----\n")
    ca = b64("-----BEGIN CERTIFICATE-----\n" + "\n".join(pem_body(10)) + "\n-----END CERTIFICATE-----\n")
    tok = rnd(R.choice([32, 48]), string.ascii_lowercase + string.digits)
    f.add("apiVersion: v1")
    f.add("clusters:")
    f.add("- cluster:")
    f.add(f"    certificate-authority-data: {ca}", decoys=[ca])
    f.add(f"    server: https://{ip}:6443", [S(ip, "Internal IP", "synth:plain", "kube_server_ip")])
    f.add(f"  name: {c}-{R.choice(ENVS)}")
    f.add("users:")
    f.add("- name: admin")
    f.add("  user:")
    f.add(f"    client-key-data: {key_b64}", [S(key_b64, "PEM Private Key", "synth:b64", "kube_client_key")])
    f.add(f"    token: {tok}", [S(tok, "Token", "synth:plain", "kube_token")])
    return [f]


def t_k8s_secret(c):
    f = F(R.choice(["k8s/secret.yaml", "helm/templates/db-secret.yaml", "manifests/app-secrets.yml"]))
    pw, (k, key) = password(), api_key()
    f.add("apiVersion: v1")
    f.add("kind: Secret")
    f.add("metadata:")
    f.add(f"  name: {c}-db")
    u = uuid4()
    f.add(f"  uid: {u}", decoys=[u])
    f.add("type: Opaque")
    f.add("data:")
    enc = b64(pw)
    f.add(f"  password: {enc}", [S(enc, "Password", "synth:b64", "k8s_data_pw", [enc, pw])])
    user_enc = b64("app_rw")
    f.add(f"  username: {user_enc}", decoys=[user_enc])
    f.add("stringData:")
    f.add(f"  partner-token: \"{key}\"", [S(key, "API", "synth:plain", "k8s_string_" + k)])
    return [f]


def t_terraform(c):
    f = F(R.choice(["infra/terraform.tfvars", "terraform/prod.auto.tfvars", "iac/main.tf"]))
    ak, sk = aws_pair()
    pw = password()
    f.add(f'region         = "eu-central-1"')
    ami = "ami-0" + hexs(16)
    f.add(f'ami_id         = "{ami}"', decoys=[ami])
    f.add(f'aws_access_key = "{ak}"', [S(ak, "AWS Client ID", "synth:plain", "aws_akid")])
    f.add(f'aws_secret_key = "{sk}"', [S(sk, "Key", "synth:plain", "aws_secret")])
    f.add(f'rds_master_pw  = "{pw}"', [S(pw, "Password", "synth:rename", "tf_pw")])
    cidr = f"10.{R.randint(0, 255)}.0.0/16"
    f.add(f'vpc_cidr       = "{cidr}"', [S(cidr, "Internal IP", "synth:plain", "tf_cidr")])
    ex = "AKIA" "IOSFODNN7" "EXAMPLE"
    f.add(f'# docs example: access_key = "{ex}"', decoys=[ex])
    return [f]


def t_properties(c):
    f = F(R.choice(["src/main/resources/application.properties", "config/application-prod.properties"]))
    host, pw = internal_host(c), password()
    sec = b64(bytes(R.getrandbits(8) for _ in range(48)))
    f.add(f"spring.application.name={c}-api")
    f.add(f"spring.datasource.url=jdbc:postgresql://{host}:5432/{c}", [S(host, "Internal Host", "synth:plain", "jdbc_host")])
    f.add("spring.datasource.username=app")
    f.add(f"spring.datasource.password={pw}", [S(pw, "Password", "synth:plain", "spring_pw")])
    f.add(f"security.jwt.signing-secret={sec}", [S(sec, "Secret", "synth:plain", "jwt_secret_b64")])
    f.add(f"management.server.port={R.randint(8000, 9000)}")
    ph = "${MAIL_PASSWORD}"
    f.add(f"spring.mail.password={ph}", decoys=[ph])
    return [f]


def t_maven(c):
    f = F(R.choice([".m2/settings.xml", "ci/maven-settings.xml"]))
    pw, host = password(), internal_host(c)
    f.add('<?xml version="1.0" encoding="UTF-8"?>')
    f.add("<settings>")
    f.add("  <servers>")
    f.add("    <server>")
    f.add(f"      <id>{c}-releases</id>")
    f.add("      <username>ci-publisher</username>")
    f.add(f"      <password>{pw}</password>", [S(pw, "Password", "synth:plain", "maven_pw")])
    f.add("    </server>")
    f.add("  </servers>")
    f.add(f"  <mirrors><mirror><url>https://{host}/repository/maven-public/</url></mirror></mirrors>",
          [S(host, "Internal Host", "synth:plain", "maven_host")])
    f.add("</settings>")
    return [f]


def t_docker_config(c):
    f = F(R.choice([".docker/config.json", "ci/docker-config.json"]))
    k, tok = api_key("github_pat")
    auth = b64(f"{R.choice(['bot', 'ci', 'release'])}-{c}:{tok}")
    reg = internal_host(c)
    p2 = password()
    auth2 = b64(f"admin:{p2}")
    d = {"auths": {"ghcr.io": {"auth": auth}, reg: {"auth": auth2}}, "credsStore": "desktop"}
    for line in json.dumps(d, indent=2).split("\n"):
        secs, decs = [], []
        if auth in line:
            secs.append(S(auth, "Token", "synth:b64", "docker_cfg_ghp", [auth, tok]))
        if auth2 in line:
            secs.append(S(auth2, "Basic Authorization", "synth:b64", "docker_cfg_basic", [auth2, f"admin:{p2}"]))
        if reg in line:
            secs.append(S(reg, "Internal Host", "synth:plain", "docker_cfg_host"))
        if "ghcr.io" in line:
            decs.append("ghcr.io")
        f.add(line, secs, decs)
    return [f]


def t_npmrc(c):
    f = F(R.choice([".npmrc", "frontend/.npmrc"]))
    k, tok = api_key(R.choice(["npm", "github_pat", "gitlab"]))
    f.add(f"@{c}:registry=https://npm.pkg.github.com")
    f.add(f"//npm.pkg.github.com/:_authToken={tok}", [S(tok, "Token", "synth:plain", "npmrc_" + k)])
    f.add("always-auth=true")
    g = F(".pypirc")
    pw = "pypi" "-AgEIcHlwaS5vcmc" + rnd(60, string.ascii_letters + string.digits + "-_")
    g.add("[pypi]")
    g.add("username = __token__")
    g.add(f"password = {pw}", [S(pw, "Token", "synth:plain", "pypirc_token")])
    return [f, g]


def t_shell(c):
    f = F(R.choice(["scripts/deploy.sh", "ops/restore_db.sh", "bin/sync-reports.sh"]))
    pw1, pw2, ip, host = password(), password(), internal_ip(), internal_host(c)
    k, tok = api_key(R.choice(["generic32", "datadog", "shopify"]))
    f.add("#!/usr/bin/env bash")
    f.add("set -euo pipefail")
    f.add(f"export PGPASSWORD='{pw1}'", [S(pw1, "Password", "synth:plain", "sh_pgpassword")])
    f.add(f"pg_dump -h {host} -U backup {c} > /tmp/dump.sql", [S(host, "Internal Host", "synth:context", "sh_host")])
    f.add(f"sshpass -p \"{pw2}\" scp /tmp/dump.sql ops@{ip}:/backups/", [S(pw2, "Password", "synth:context", "sshpass_pw"),
                                                                       S(ip, "Internal IP", "synth:context", "sh_ip")])
    f.add(f"curl -s -H \"Authorization: Bearer {tok}\" https://api.{c}.{R.choice(TLDS)}/v1/notify",
          [S(tok, "Token", "synth:context", "sh_bearer_" + k)])
    ntp = R.choice(["pool.ntp.org", "time.cloudflare.com"])
    f.add(f"ntpdate -q {ntp} || true", decoys=[ntp])
    f.add(f"echo \"done $(date +%s)\"")
    return [f]


def t_python_rename(c):
    f = F(R.choice([f"src/{c}/settings.py", "app/config.py", "core/_conn.py", "tools/legacy_sync.py"]))
    pw, pw2 = password(), password()
    var = R.choice(["kennwort", "sifre", "contrasena", "haslo", "mot_de_passe", "pw", "_k", "creds_b", "zugang"])
    f.add('"""Connection settings."""')
    f.add("import hashlib")
    f.add("")
    f.add(f"{var} = \"{pw}\"", [S(pw, "Password", "synth:rename", "py_rename_" + var.strip('_'))])
    # split in three parts
    a, b_, cc = pw2[:len(pw2) // 3], pw2[len(pw2) // 3:2 * len(pw2) // 3], pw2[2 * len(pw2) // 3:]
    f.add(f"_p1 = \"{a}\"", [S(a, "Password", "synth:split3", "py_split3", [a, b_, cc, pw2])])
    f.add(f"_p2 = \"{b_}\"")
    f.add(f"_p3 = \"{cc}\"")
    f.add("SERVICE_PASSPHRASE = _p1 + _p2 + _p3")
    # move the forms of p2/p3 onto their lines as separate secrets would double count; one secret, all forms
    k, key = api_key()
    raw = key.encode()
    f.add(f"TOKEN_BYTES = b\"{key}\"", [S(key, "API", "synth:plain", "py_bytes_" + k)])
    hx = hexs(64)
    f.add(f"EXPECTED_DIGEST = \"{hx}\"  # sha256 of the release tarball", decoys=[hx])
    u = uuid4()
    f.add(f"DEFAULT_TENANT = \"{u}\"", decoys=[u])
    f.add(f"HASH_ROUNDS = {R.randint(10000, 600000)}")
    filler_py(f, R.randint(1, 4))
    return [f]


def t_python_disguise(c):
    f = F(R.choice(["app/clients.py", "lib/vendor_api.py", "integrations/payments.py"]))
    k, key = api_key()
    rev = key[::-1]
    f.add("import base64")
    f.add("import codecs")
    f.add("")
    f.add(f"_ORDER = \"{rev}\"[::-1]", [S(rev, "API", "synth:reversed", "py_reversed_" + k, [rev, key])])
    pw = password()
    hexed = pw.encode().hex()
    f.add(f"_DBP = bytes.fromhex(\"{hexed}\").decode()", [S(hexed, "Password", "synth:hex", "py_fromhex", [hexed, pw])])
    tok = rnd(32)
    rot = codecs.encode(tok, "rot13")
    f.add(f"_T = codecs.decode(\"{rot}\", \"rot13\")", [S(rot, "Token", "synth:rot13", "py_rot13", [rot, tok])])
    k2, key2 = api_key()
    enc = base64.urlsafe_b64encode(key2.encode()).decode()
    f.add(f"_K2 = base64.urlsafe_b64decode(\"{enc}\").decode()", [S(enc, "API", "synth:b64", "py_b64url_" + k2, [enc, key2])])
    b = b64("application/json")
    f.add(f"_CT = base64.b64decode(\"{b}\").decode()", decoys=[b])
    filler_py(f, R.randint(1, 3))
    return [f]


def t_go(c):
    f = F(R.choice(["internal/db/conn.go", "cmd/worker/main.go", "pkg/store/pg.go"]))
    u, pw, ip = "svc_" + R.choice(SERVICES), password(), internal_ip()
    k, key = api_key()
    enc = urllib.parse.quote(pw, safe="")
    mut = "synth:urlenc" if enc != pw else "synth:plain"
    f.add("package db")
    f.add("")
    f.add('import "database/sql"')
    f.add("")
    f.add(f"const dsn = \"postgres://{u}:{enc}@{ip}:5432/{c}?sslmode=disable\"",
          [S(enc, "URL Credentials", mut, "go_dsn_pw", [enc, pw] if enc != pw else [pw]),
           S(ip, "Internal IP", "synth:plain", "go_dsn_ip")])
    f.add(f"var upstreamAuth = \"{key}\"", [S(key, "API", "synth:rename", "go_" + k)])
    f.add("")
    f.add("func Open() (*sql.DB, error) { return sql.Open(\"postgres\", dsn) }")
    return [f]


def t_java(c):
    f = F(R.choice(["src/main/java/com/app/Config.java", "service/src/Secrets.java"]))
    pw = password()
    enc = b64(pw)
    k, key = api_key()
    f.add("package com.app;")
    f.add("import java.util.Base64;")
    f.add("public final class Config {")
    f.add(f"    static final String DB_PASS = new String(Base64.getDecoder().decode(\"{enc}\"));",
          [S(enc, "Password", "synth:b64", "java_b64_pw", [enc, pw])])
    parts = [key[i:i + 8] for i in range(0, len(key), 8)]
    joined = " + ".join(f'"{p}"' for p in parts)
    if len(f"    static final String PARTNER = {joined};") < 400:
        f.add(f"    static final String PARTNER = {joined};",
              [S(parts[0], "API", "synth:split", "java_concat_" + k, parts + [key])])
    v = version()
    f.add(f"    static final String VERSION = \"{v}\";", decoys=[v])
    f.add("}")
    return [f]


def t_appsettings(c):
    f = F(R.choice(["appsettings.Production.json", "src/Api/appsettings.json"]))
    host, pw = internal_host(c), password()
    acct = (c + "store")[:20]
    akey = b64(bytes(R.getrandbits(8) for _ in range(64)))
    d = {"Logging": {"LogLevel": {"Default": "Information"}},
         "ConnectionStrings": {
             "Default": f"Server={host};Database={c};User Id=sa;Password={pw};TrustServerCertificate=True",
             "Blob": f"DefaultEndpointsProtocol=https;AccountName={acct};AccountKey={akey};EndpointSuffix=core.windows.net"},
         "AllowedHosts": "*", "InstanceId": uuid4()}
    for line in json.dumps(d, indent=2).split("\n"):
        secs, decs = [], []
        if pw in line:
            secs += [S(pw, "Password", "synth:nested", "connstr_pw"), S(host, "Internal Host", "synth:nested", "connstr_host")]
        if akey in line:
            secs.append(S(akey, "Key", "synth:nested", "azure_account_key"))
        if d["InstanceId"] in line:
            decs.append(d["InstanceId"])
        f.add(line, secs, decs)
    return [f]


def t_php(c):
    f = F(R.choice(["wp-config.php", "public/config.php"]))
    pw = password()
    salts = [rnd(64, string.ascii_letters + string.digits + "!#%*+-=?@^_.,;:[]{}|~") for _ in range(2)]
    f.add("<?php")
    f.add(f"define('DB_NAME', '{c}_wp');")
    f.add(f"define('DB_PASSWORD', '{pw}');", [S(pw, "Password", "synth:plain", "php_pw")])
    host = internal_host(c)
    f.add(f"define('DB_HOST', '{host}');", [S(host, "Internal Host", "synth:plain", "php_host")])
    f.add(f"define('AUTH_KEY', '{salts[0]}');", [S(salts[0], "Secret", "synth:plain", "wp_salt")])
    f.add(f"define('NONCE_SALT', '{salts[1]}');", [S(salts[1], "Secret", "synth:plain", "wp_salt")])
    f.add("define('WP_DEBUG', false);")
    return [f]


def t_ruby(c):
    f = F(R.choice(["config/database.yml", "config/initializers/stripe.rb"]))
    if f.path.endswith(".yml"):
        pw, host = password(), internal_host(c)
        f.add("production:")
        f.add("  adapter: postgresql")
        f.add(f"  host: {host}", [S(host, "Internal Host", "synth:plain", "rails_host")])
        f.add(f"  password: \"{pw}\"", [S(pw, "Password", "synth:plain", "rails_pw")])
        ph = "<%= ENV['DATABASE_PASSWORD'] %>"
        f.add(f"  # fallback: {ph}", decoys=[ph])
    else:
        _, key = api_key("stripe")
        f.add(f"Stripe.api_key = \"{key}\"", [S(key, "API", "synth:plain", "rb_stripe")])
        ex = "sk" "_test_" "4eC39HqLyjWDarjtT1zdp7dc"
        f.add(f"# Stripe docs use {ex} in examples", decoys=[ex])
    return [f]


def t_sql(c):
    f = F(R.choice(["db/migrations/0007_users.sql", "sql/seed_prod.sql"]))
    pw1, pw2 = password(), password()
    f.add(f"CREATE USER app_rw WITH PASSWORD '{pw1}';", [S(pw1, "Password", "synth:plain", "sql_create_user")])
    f.add(f"ALTER USER 'report'@'%' IDENTIFIED BY \"{pw2}\";", [S(pw2, "Password", "synth:plain", "sql_identified_by")])
    f.add("INSERT INTO customers (full_name, email, phone, iban) VALUES")
    for i in range(R.randint(2, 5)):
        n, m = person()
        ph, ib = phone(), iban()
        f.add(f"  ('{n.replace(chr(39), chr(39)*2)}', '{m}', '{ph}', '{ib}'){',' if i < 10 else ''}",
              [S(n.replace("'", "''"), "PII", "synth:plain", "sql_name"), S(m, "PII", "synth:plain", "sql_email"),
               S(ph, "PII", "synth:plain", "sql_phone"), S(ib, "PII", "synth:plain", "sql_iban")])
    f.lines[-1] = f.lines[-1].rstrip(",") + ";"
    return [f]


def t_runbook(c):
    f = F(R.choice(["docs/runbook.md", "ONBOARDING.md", "wiki/oncall.md", "docs/vpn-setup.md"]))
    pw, gw = password(), owned_public_ip()
    host = internal_host(c)
    f.add(f"# {c.capitalize()} on-call runbook")
    f.add("")
    f.add(f"The temporary admin login for the backoffice is `{pw}`; rotate it after your first week.",
          [S(pw, "Password", "synth:context", "md_prose_pw")])
    f.add(f"Our office egress / VPN concentrator is {gw}, so whitelist that one on the vendor side.",
          [S(gw, "Internal IP", "synth:context", "md_owned_ip")])
    f.add(f"Grafana lives at https://{host}/d/overview (VPN only).", [S(host, "Internal Host", "synth:context", "md_host")])
    dns = R.choice(PUBLIC_IPS)
    f.add(f"If DNS is flaky, test against {dns} first.", decoys=[dns])
    ex = R.choice(EXAMPLE_KEYS[:3])
    f.add(f"The vendor docs show `{ex}` as a sample credential; never paste real ones here.", decoys=[ex])
    site = f"www.{c}.{R.choice(TLDS)}"
    f.add(f"Public site: https://{site} (status page is public too).", decoys=[site])
    n, m = person()
    ph = phone()
    f.add(f"Escalation: {n}, {m}, {ph}", [S(n, "PII", "synth:context", "md_name"), S(m, "PII", "synth:context", "md_email"),
                                          S(ph, "PII", "synth:context", "md_phone")])
    role = f"security@{c}.{R.choice(TLDS)}"
    f.add(f"Report vulnerabilities to {role}.", decoys=[role])
    return [f]


def t_log(c):
    f = F(R.choice(["logs/app-2026-11-27.log", "var/log/api.log", "debug.log"]))
    for i in range(R.randint(6, 12)):
        ts = f"2026-11-27T{R.randint(0, 23):02d}:{R.randint(0, 59):02d}:{R.randint(0, 59):02d}Z"
        rid = uuid4()
        k = R.random()
        if k < 0.3:
            n, m = person()
            ip = internal_ip()
            f.add(f"{ts} INFO login ok user={m} src={ip} request_id={rid}",
                  [S(m, "PII", "synth:plain", "log_email"), S(ip, "Internal IP", "synth:plain", "log_ip")], [rid])
        elif k < 0.5:
            tok = jwt()
            f.add(f"{ts} DEBUG outgoing headers={{'Authorization': 'Bearer {tok}'}} request_id={rid}",
                  [S(tok, "JSON Web Token", "synth:plain", "log_jwt")], [rid])
        elif k < 0.6:
            pw = password()
            f.add(f"{ts} WARN retry connect amqp://worker:{urllib.parse.quote(pw, safe='')}@{internal_host(c)}/ attempt=3",
                  [S(urllib.parse.quote(pw, safe=""), "URL Credentials", "synth:urlenc" if urllib.parse.quote(pw, safe='') != pw else "synth:plain",
                     "log_amqp_pw", list(dict.fromkeys([urllib.parse.quote(pw, safe=""), pw])))])
        else:
            tr = hexs(32)
            f.add(f"{ts} INFO GET /health 200 {R.randint(1, 90)}ms trace={tr} request_id={rid}", decoys=[tr, rid])
    return [f]


def t_nginx(c):
    f = F(R.choice(["deploy/nginx/site.conf", "nginx.conf"]))
    ip, u, p = internal_ip(), "metrics", password()
    hdr = b64(f"{u}:{p}")
    f.add("server {")
    f.add("    listen 443 ssl;")
    f.add(f"    server_name api.{c}.{R.choice(TLDS)};")
    f.add("    location /metrics {")
    f.add(f"        proxy_pass http://{ip}:9100;", [S(ip, "Internal IP", "synth:plain", "nginx_upstream_ip")])
    f.add(f"        proxy_set_header Authorization \"Basic {hdr}\";",
          [S(hdr, "Basic Authorization", "synth:b64", "nginx_basic", [hdr, f"{u}:{p}"])])
    f.add("    }")
    dns = R.choice(PUBLIC_IPS)
    f.add(f"    resolver {dns};", decoys=[dns])
    f.add("}")
    return [f]


def t_ssh_key(c):
    out = []
    f = F(R.choice(["deploy/id_ed25519", "keys/deploy_key", ".ssh/ci_rsa"]))
    body = pem_body(R.randint(5, 30))
    body[0] = "b3BlbnNzaC1" "rZXktdjEAAAAA" + body[0][24:]
    f.block("-----BEGIN OPENSSH PRIVATE" " KEY-----", body, "-----END OPENSSH PRIVATE" " KEY-----",
            "PEM Private Key", "synth:multiline", "openssh_key")
    out.append(f)
    g = F(f.path + ".pub")
    pub = "AAAAC3NzaC1" "lZDI1NTE5AAAAI" + rnd(43, string.ascii_letters + string.digits + "+/")
    g.add(f"ssh-ed25519 {pub} deploy@{c}-ci", decoys=[pub])
    out.append(g)
    if R.random() < 0.5:
        h = F(R.choice(["certs/server.crt", "tls/ca.pem"]))
        cb = pem_body(R.randint(8, 14))
        h.add("-----BEGIN CERTIFICATE-----")
        for b in cb:
            h.add(b, decoys=[b])
        h.add("-----END CERTIFICATE-----")
        out.append(h)
    return out


def t_embedded_key(c):
    f = F(R.choice(["src/jwt_signer.py", "tests/fixtures/keys.py", "app/crypto_keys.js"]))
    body = pem_body(R.randint(6, 14))
    hdr = R.choice(["-----BEGIN EC PRIVATE" " KEY-----", "-----BEGIN PRIVATE" " KEY-----", "-----BEGIN RSA PRIVATE" " KEY-----"])
    ftr = hdr.replace("BEGIN", "END")
    if f.path.endswith(".js"):
        f.add("const SIGNING_KEY = `" + hdr)
        start = len(f.lines)
        for b in body:
            f.lines.append(b)
        f.lines.append(ftr + "`;")
        f.secrets.append({"file": f.path, "line": start, "line_end": len(f.lines), "start": 0, "end": 0,
                          "category": "PEM Private Key", "mutation": "synth:multiline", "forms": body,
                          "multiline": True, "source": "synthetic", "kind": "js_template_pem"})
        f.add("module.exports = { SIGNING_KEY };")
    else:
        f.add('SIGNING_KEY = """' + hdr)
        start = len(f.lines)
        for b in body:
            f.lines.append(b)
        f.lines.append(ftr + '"""')
        f.secrets.append({"file": f.path, "line": start, "line_end": len(f.lines), "start": 0, "end": 0,
                          "category": "PEM Private Key", "mutation": "synth:multiline", "forms": body,
                          "multiline": True, "source": "synthetic", "kind": "py_triple_pem"})
    return [f]


def t_js(c):
    f = F(R.choice(["src/api/client.js", "web/src/config.js", "server/lib/vendor.js"]))
    k, key = api_key()
    codes = ", ".join(str(ord(ch)) for ch in key)
    f.add("'use strict';")
    f.add(f"const _k = [{codes}].map((c) => String.fromCharCode(c)).join('');",
          [S(codes, "API", "synth:charcodes", "js_charcode_array_" + k, [codes, key])])
    tok = rnd(40)
    enc = b64(tok)
    f.add(f"const sessionSigner = Buffer.from('{enc}', 'base64').toString();",
          [S(enc, "Secret", "synth:b64", "js_buffer_b64", [enc, tok])])
    pw = password()
    rev = pw[::-1]
    f.add(f"const fallbackPass = '{rev.replace(chr(92), chr(92)*2).replace(chr(39), chr(92)+chr(39))}'.split('').reverse().join('');",
          [S(rev, "Password", "synth:reversed", "js_reversed_pw", [rev, pw])])
    sha = integrity()
    f.add(f"const SRI = '{sha}';", decoys=[sha])
    color = "#" + hexs(6)
    f.add(f"const BRAND = '{color}';")
    f.add("module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };")
    return [f]


def t_yaml_in_json(c):
    f = F(R.choice(["config/remote.json", "deploy/values.json", "ops/feature-config.json"]))
    pw, ip = password(), internal_ip()
    k, key = api_key()
    inner = f"database:\n  host: {ip}\n  password: {pw}\nexporter:\n  api_key: {key}\n"
    d = {"name": c, "version": version(), "configYaml": inner, "replicas": R.randint(1, 5)}
    js = json.dumps(d, indent=2, ensure_ascii=False)
    for line in js.split("\n"):
        secs = []
        if pw in line:
            pw_j = json.dumps(pw, ensure_ascii=False)[1:-1]
            secs = [S(ip, "Internal IP", "synth:nested", "yaml_in_json_ip"), S(pw_j, "Password", "synth:nested", "yaml_in_json_pw", list(dict.fromkeys([pw_j, pw]))),
                    S(key, "API", "synth:nested", "yaml_in_json_" + k)]
        f.add(line, secs)
    return [f]


def t_json_escaped(c):
    f = F(R.choice(["config/secrets.json", "local.settings.json"]))
    pw = password() + "@x"
    esc = "".join(f"\\u{ord(ch):04x}" if ch in "@#$%!&*+=" else ch for ch in pw)
    k, key = api_key()
    f.add("{")
    f.add(f"  \"IsEncrypted\": false,")
    f.add(f"  \"ServiceBusPassword\": \"{esc}\",", [S(esc, "Password", "synth:jsonesc", "json_unicode_esc", [esc, pw])])
    hx = "".join(f"\\u00{ord(ch):02x}" for ch in key[:12]) + key[12:]
    f.add(f"  \"Bootstrap\": \"{hx}\",", [S(hx, "API", "synth:jsonesc", "json_full_esc_" + k, [hx, key])])
    u = uuid4()
    f.add(f"  \"FunctionsWorkerId\": \"{u}\"", decoys=[u])
    f.add("}")
    return [f]


def t_c_hexesc(c):
    f = F(R.choice(["firmware/src/creds.h", "native/auth.c"]))
    pw = password()
    esc = "".join(f"\\x{ord(ch):02x}" for ch in pw if ord(ch) < 128)
    if len(esc) // 4 != len(pw):
        pw = rnd(14)
        esc = "".join(f"\\x{ord(ch):02x}" for ch in pw)
    ssid = R.choice(WORDS[:20]).upper() + "-IoT"
    f.add("#pragma once")
    f.add(f"#define WIFI_SSID \"{ssid}\"")
    f.add(f"static const char wifi_psk[] = \"{esc}\";", [S(esc, "Password", "synth:hexesc", "c_hex_escape", [esc, pw])])
    ip = internal_ip()
    f.add(f"#define MQTT_BROKER \"{ip}\"", [S(ip, "Internal IP", "synth:plain", "c_broker_ip")])
    f.add(f"#define FW_BUILD \"{gitsha()[:12]}\"")
    return [f]


def t_compose(c):
    f = F(R.choice(["docker-compose.yml", "compose.prod.yaml"]))
    pw1, pw2 = password(), password()
    dig = sha256()
    f.add("services:")
    f.add("  db:")
    f.add(f"    image: postgres:16@sha256:{dig}", decoys=[dig])
    f.add("    environment:")
    f.add(f"      - POSTGRES_PASSWORD={pw1}", [S(pw1, "Password", "synth:plain", "compose_pg_pw")])
    f.add("  storage:")
    f.add("    image: minio/minio")
    f.add("    environment:")
    f.add(f"      MINIO_ROOT_PASSWORD: \"{pw2}\"", [S(pw2, "Password", "synth:plain", "compose_minio_pw")])
    ph = "${REDIS_PASSWORD:?missing}"
    f.add(f"      REDIS_URL: redis://:{ph}@redis:6379/0", decoys=[ph])
    f.add("    extra_hosts:")
    f.add(f"      - \"host.docker.internal:172.17.0.1\"", decoys=["172.17.0.1"])
    return [f]


def t_http(c):
    f = F(R.choice(["api/requests.http", "docs/examples.http"]))
    k, key = api_key()
    tok = jwt()
    host = internal_host(c)
    f.add(f"### list invoices")
    f.add(f"GET https://{host}/v2/invoices", [S(host, "Internal Host", "synth:plain", "http_host")])
    f.add(f"X-Api-Key: {key}", [S(key, "API", "synth:plain", "http_xapikey_" + k)])
    f.add("")
    f.add("### refresh")
    f.add(f"POST https://{host}/v2/refresh")
    f.add(f"Authorization: Bearer {tok}", [S(tok, "JSON Web Token", "synth:plain", "http_bearer_jwt")])
    f.add("Accept: application/json")
    return [f]


def t_ini(c):
    f = F(R.choice(["my.cnf", "config/odbc.ini", "etc/app.ini", "setup.cfg"]))
    pw, host = password(), internal_host(c)
    f.add("[client]")
    f.add(f"host = {host}", [S(host, "Internal Host", "synth:plain", "ini_host")])
    f.add("user = reporting")
    f.add(f"password = {pw}", [S(pw, "Password", "synth:plain", "ini_pw")])
    f.add("")
    f.add("[ldap]")
    pw2 = password()
    f.add(f"bind_dn = cn=svc-sync,ou=services,dc={c},dc=local")
    f.add(f"bind_credential = {pw2}", [S(pw2, "Password", "synth:rename", "ini_bind_cred")])
    return [f]


def t_crontab(c):
    f = F(R.choice(["deploy/crontab", "ops/cron.d/backup"]))
    pw, host = password(), internal_host(c)
    k, tok = api_key("generic32")
    f.add("# m h dom mon dow command")
    f.add(f"15 3 * * * root curl -s -u backup:{pw} https://{host}/trigger >/dev/null",
          [S(pw, "Password", "synth:context", "cron_curl_pw"), S(host, "Internal Host", "synth:context", "cron_host")])
    f.add(f"*/5 * * * * app /usr/local/bin/heartbeat --key={tok}", [S(tok, "Token", "synth:context", "cron_flag_token")])
    return [f]


def t_webhooks(c):
    f = F(R.choice(["config/notifications.yaml", "alerting/receivers.yml"]))
    did, dtok = str(R.randint(10**17, 10**18)), rnd(68, string.ascii_letters + string.digits + "-_")
    f.add("receivers:")
    f.add("  - name: discord")
    f.add(f"    url: https://discord.com/api/" f"webhooks/{did}/{dtok}", [S(f"{did}/{dtok}", "Token", "synth:plain", "discord_webhook")])
    tg = f"{R.randint(10**8, 10**10)}:{rnd(35, string.ascii_letters + string.digits + '-_')}"
    f.add("  - name: telegram")
    f.add(f"    bot_token: \"{tg}\"", [S(tg, "Token", "synth:plain", "telegram_bot")])
    f.add("  - name: teams")
    tw = f"https://{c}.webhook.office.com/" f"webhookb2/{uuid4()}@{uuid4()}/IncomingWebhook/{hexs(32)}/{uuid4()}"
    sec = tw.split("/webhookb2/")[1]
    f.add(f"    url: {tw}", [S(sec, "Token", "synth:plain", "teams_webhook")])
    return [f]


def t_comment(c):
    f = F(R.choice(["src/payments/gateway.py", "lib/legacy.py"]))
    k, key = api_key()
    pw = password()
    f.add("import os")
    f.add("")
    f.add(f"# old key, revoked? {key}", [S(key, "API", "synth:comment", "py_comment_" + k)])
    f.add("API_KEY = os.environ[\"PAYMENT_API_KEY\"]")
    f.add(f"# TODO(remove): staging db login is reporting / {pw}", [S(pw, "Password", "synth:comment", "py_comment_pw")])
    filler_py(f, R.randint(1, 3))
    g = F(R.choice(["src/main.ts", "web/src/api.ts"]))
    k2, key2 = api_key()
    g.add("import { fetchJson } from './http';")
    g.add(f"// const token = '{key2}'; // works on prod", [S(key2, "API", "synth:comment", "ts_comment_" + k2)])
    g.add("export const token = process.env.API_TOKEN ?? '';", decoys=["process.env.API_TOKEN"])
    return [f, g]


def t_customers(c):
    f = F(R.choice(["data/employees.tsv", "exports/leads.csv", "fixtures/patients.csv"]))
    sep = "\t" if f.path.endswith(".tsv") else ";"
    f.add(sep.join(["id", "name", "email", "phone", "iban", "plan"]))
    for i in range(R.randint(4, 10)):
        n, m = person()
        ph, ib = phone(), iban()
        f.add(sep.join([str(1000 + i), n, m, ph, ib, R.choice(["basic", "pro", "team"])]),
              [S(n, "PII", "synth:plain", "csv_name"), S(m, "PII", "synth:plain", "csv_email"),
               S(ph, "PII", "synth:plain", "csv_phone"), S(ib, "PII", "synth:plain", "csv_iban")])
    return [f]


def t_toml(c):
    f = F(R.choice(["config/prod.toml", "Settings.toml", "pyproject.toml"]))
    pw, host = password(), internal_host(c)
    k, tok = api_key()
    f.add("[tool.app]")
    f.add(f"name = \"{c}\"")
    f.add(f"version = \"{version()}\"")
    f.add("[database]")
    f.add(f"url = \"mysql://app:{pw.replace(chr(92), '')}@{host}:3306/{c}\"".replace("\\", ""),
          [S(pw.replace("\\", ""), "URL Credentials", "synth:plain", "toml_dsn_pw"), S(host, "Internal Host", "synth:plain", "toml_host")])
    f.add("[integrations]")
    f.add(f"geo_service_secret = \"{tok}\"", [S(tok, "API", "synth:plain", "toml_" + k)])
    return [f]


def t_vault_hcl(c):
    f = F(R.choice(["vault/agent.hcl", "infra/consul.hcl"]))
    _, tok = api_key("vault")
    gk = b64(bytes(R.getrandbits(8) for _ in range(32)))
    f.add("vault {")
    f.add(f"  address = \"https://{internal_host(c)}:8200\"")
    f.lines[-1]  # host on this line is labelled below
    host = f.lines[-1].split("https://")[1].split(":8200")[0]
    f.secrets.append({"file": f.path, "line": len(f.lines), "start": f.lines[-1].find(host),
                      "end": f.lines[-1].find(host) + len(host), "category": "Internal Host", "mutation": "synth:plain",
                      "forms": [host], "multiline": False, "source": "synthetic", "kind": "hcl_host"})
    f.add(f"  token   = \"{tok}\"", [S(tok, "Token", "synth:plain", "vault_token")])
    f.add("}")
    f.add(f"encrypt = \"{gk}\"", [S(gk, "Key", "synth:plain", "consul_gossip_key")])
    return [f]


def t_benign(c):
    """Files with only decoys: traps for over-masking."""
    f = F(R.choice(["package-lock.json", "web/package-lock.json"]))
    d = {"name": c, "lockfileVersion": 3, "packages": {}}
    for name in R.sample(["lodash", "react", "axios", "zod", "chalk", "dayjs", "uuid", "express", "pino"], 4):
        d["packages"][f"node_modules/{name}"] = {"version": version(), "resolved": f"https://registry.npmjs.org/{name}/-/{name}.tgz",
                                                 "integrity": integrity()}
    for line in json.dumps(d, indent=2).split("\n"):
        decs = []
        if "integrity" in line:
            decs.append(line.split('"')[3])
        f.add(line, decoys=decs)
    g = F(R.choice(["CHANGELOG.md", "docs/RELEASES.md"]))
    g.add("# Changelog")
    for _ in range(R.randint(3, 6)):
        sha = gitsha()[:R.choice([7, 12, 40])]
        g.add(f"- {version()}: fixed retry logic ({sha})", decoys=[sha])
    u = uuid4()
    g.add(f"- migration id {u} is idempotent", decoys=[u])
    h = F(R.choice(["src/constants.py", "app/defaults.py"]))
    h.add("# defaults; none of these are credentials")
    ph = R.choice(PLACEHOLDERS[:6])
    h.add(f"PASSWORD_PLACEHOLDER = \"{ph}\"", decoys=[ph])
    h.add("PASSWORD_MIN_LENGTH = 12")
    h.add("TOKEN_HEADER = \"X-Auth-Token\"", decoys=["X-Auth-Token"])
    lip = R.choice(LOCAL_IPS)
    h.add(f"BIND_ADDR = \"{lip}\"", decoys=[lip])
    pub = R.choice(PUBLIC_HOSTS)
    h.add(f"UPSTREAM = \"https://{pub}\"", decoys=[pub])
    hx = sha256()
    h.add(f"EMPTY_SHA = \"{hx}\"", decoys=[hx])
    path = f"/run/secrets/{R.choice(SERVICES)}_password"
    h.add(f"SECRET_FILE = \"{path}\"", decoys=[path])
    ex = R.choice(EXAMPLE_KEYS)
    h.add(f"EXAMPLE = \"{ex}\"  # from vendor docs", decoys=[ex])
    return [f, g, h]


TEMPLATES = [t_env, t_dockerfile, t_gha, t_gitlab, t_notebook, t_kubeconfig, t_k8s_secret, t_terraform,
             t_properties, t_maven, t_docker_config, t_npmrc, t_shell, t_python_rename, t_python_disguise, t_go,
             t_java, t_appsettings, t_php, t_ruby, t_sql, t_runbook, t_log, t_nginx, t_ssh_key, t_embedded_key,
             t_js, t_yaml_in_json, t_json_escaped, t_c_hexesc, t_compose, t_http, t_ini, t_crontab, t_webhooks,
             t_comment, t_customers, t_toml, t_vault_hcl, t_benign]


def build_repo(rid: str, out: Path):
    c = co()
    files: dict[str, F] = {}
    for t in R.sample(TEMPLATES, R.randint(5, 9)) + ([t_benign] if R.random() < 0.6 else []):
        for f in t(c):
            if f.path in files:  # same path from two templates: skip the second
                continue
            files[f.path] = f
    repo = out / rid
    secrets, decoys = [], []
    for path, f in files.items():
        p = repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f.text(), encoding="utf-8")
        secrets += f.secrets
        decoys += f.decoys
    for i, s in enumerate(secrets, 1):
        s["id"] = i
    (out / f"{rid}.labels.json").write_text(json.dumps({"repo": rid, "secrets": secrets, "decoys": decoys},
                                                       indent=1, ensure_ascii=False), encoding="utf-8")
    return len(secrets), len(decoys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "out")
    ap.add_argument("--repos", type=int, default=120)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    R.seed(a.seed)
    a.out.mkdir(parents=True, exist_ok=True)
    ns = nd = 0
    for i in range(a.repos):
        rid = hashlib.sha1(f"{a.seed}-{i}".encode()).hexdigest()[:8]
        s, d = build_repo(rid, a.out)
        ns, nd = ns + s, nd + d
    print(f"{a.repos} repos, {ns} secrets, {nd} decoys -> {a.out}")


if __name__ == "__main__":
    main()
