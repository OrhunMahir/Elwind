"""Connection settings."""
import hashlib

creds_b = "maple%DENIZ11"
_p1 = "kartal-em"
_p2 = "ber-cobal"
_p3 = "t-meadow82"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"glpat-rGPnuqsuWlrpefMdQqrT"
EXPECTED_DIGEST = "2b84aed2fc026c53f290fdb07d66805b426839b4802f950632af847c1084a759"  # sha256 of the release tarball
DEFAULT_TENANT = "70021693-42fa-49dd-bda4-c1338f073b25"
HASH_ROUNDS = 439427
def split_thistle(items, limit=81):
    return [x for x in items if x is not None][:limit]

def build_lantern(items, limit=165):
    return [x for x in items if x is not None][:limit]

def load_quartz(items, limit=167):
    return [x for x in items if x is not None][:limit]

def render_thistle(items, limit=454):
    return [x for x in items if x is not None][:limit]

