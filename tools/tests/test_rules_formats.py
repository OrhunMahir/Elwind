"""Spec-defined formats the rules must catch (and the look-alikes they must leave alone).

    python3 tools/tests/test_rules_formats.py
"""
import base64
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
import rules  # noqa: E402

R = random.Random(7)


def rnd(n, alphabet=string.ascii_letters + string.digits):
    return "".join(R.choice(alphabet) for _ in range(n))


def masked(rel, text):
    allc, _ = rules.detect({rel: text})
    return {text[c.start:c.end] for c in allc[rel] if c.score >= 0.5}


def pem(kind):
    body = "\n".join(rnd(64, string.ascii_letters + string.digits + "+/") for _ in range(6))
    return f"-----BEGIN {kind}-----\n{body}\n-----END {kind}-----\n"


key_b64 = base64.b64encode(pem("RSA PRIVATE KEY").encode()).decode()
ca_b64 = base64.b64encode(pem("CERTIFICATE").encode()).decode()
kube = (f"apiVersion: v1\nclusters:\n- cluster:\n    certificate-authority-data: {ca_b64}\n"
        f"users:\n- name: admin\n  user:\n    client-key-data: {key_b64}\n")
got = masked("admin.conf.yaml", kube)
assert key_b64 in got, "kubeconfig client-key-data (base64 PEM private key) not masked"
assert ca_b64 not in got, "kubeconfig certificate-authority-data (a certificate) must stay"
print("ok   kubeconfig: private key masked, CA certificate kept")

dp = "dp.st.prd." + rnd(43)
hf = "hf_" + rnd(34)
got = masked("settings.toml", f'doppler = "{dp}"\nmodel_hub = "{hf}"\n')
assert dp in got and hf in got, got
print("ok   doppler and hugging face token formats")

esc = rnd(8) + "\\u003d\\u0040x"
got = masked("local.settings.json", '{\n  "Values": {\n    "ServiceBusPassword": "' + esc + '",\n    "Region": "west"\n  }\n}\n')
assert esc in got, got
got = masked("strings.json", '{\n  "greeting": "caf\\u00e9 au lait"\n}\n')
assert not got, got
print("ok   JSON-escaped password under a credential key; escaped prose stays")
