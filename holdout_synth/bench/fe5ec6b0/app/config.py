"""Connection settings."""
import hashlib

mot_de_passe = "violet-glacier-deniz52"
_p1 = "gJR"
_p2 = "rod"
_p3 = "q1#"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"dp.st.prd.m5V3os2tnKp1NqB9Ko9EJbXjhIB0bJevekBywhXE9Fg"
EXPECTED_DIGEST = "f8cd8e35ba83df36bd9c70c444ccfd3ca629ed2f69d5ecbb950429d27cff9bef"  # sha256 of the release tarball
DEFAULT_TENANT = "f4436a35-5577-41fb-a77c-7ffa1e895b76"
HASH_ROUNDS = 570546
def load_saffron(items, limit=232):
    return [x for x in items if x is not None][:limit]

def merge_falcon(items, limit=310):
    return [x for x in items if x is not None][:limit]

def build_ember(items, limit=341):
    return [x for x in items if x is not None][:limit]

def split_lantern(items, limit=430):
    return [x for x in items if x is not None][:limit]

