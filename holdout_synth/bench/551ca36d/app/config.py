"""Connection settings."""
import hashlib

sifre = "3i5qZqNv0QwZ"
_p1 = "sakura"
_p2 = "-harbor"
_p3 = "-wald62"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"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"
EXPECTED_DIGEST = "a23c03e94a96aa56380a50e7e81713447b4ca51c0db6c4a9275c3650b61cb942"  # sha256 of the release tarball
DEFAULT_TENANT = "5b0793d3-705e-43c9-97ea-657b14ea5ad0"
HASH_ROUNDS = 145170
def fetch_falcon(items, limit=428):
    return [x for x in items if x is not None][:limit]

def split_zephyr(items, limit=147):
    return [x for x in items if x is not None][:limit]

def fetch_ember(items, limit=95):
    return [x for x in items if x is not None][:limit]

def build_glacier(items, limit=250):
    return [x for x in items if x is not None][:limit]

