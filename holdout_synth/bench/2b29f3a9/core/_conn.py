"""Connection settings."""
import hashlib

contrasena = "yMdaBZyyN."
_p1 = "deni"
_p2 = "z!TUN"
_p3 = "DRA77"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"key-82e2bd97ed2113ca4a7822c567b25368"
EXPECTED_DIGEST = "89287b4783495987760bb214877bfbf9ded540b81414f201b1b9f3782d54b55b"  # sha256 of the release tarball
DEFAULT_TENANT = "12b3fd07-7a1e-4f4c-b29d-976aa11943b6"
HASH_ROUNDS = 133806
def build_glacier(items, limit=220):
    return [x for x in items if x is not None][:limit]

def render_maple(items, limit=256):
    return [x for x in items if x is not None][:limit]

def build_orchid(items, limit=210):
    return [x for x in items if x is not None][:limit]

