"""Connection settings."""
import hashlib

kennwort = "2M*zYZ@WCD2L"
_p1 = "lS"
_p2 = "kVJ"
_p3 = "X9%"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"dp.st.prd.o7F8Br62K1mrR5h53G8u5EP6Pex2vApzUdjSsCqdOXG"
EXPECTED_DIGEST = "ffb19dc5ef7d5fdcc0949c1f07df1f487f625bca869ead2cd5a9391ae61ff6aa"  # sha256 of the release tarball
DEFAULT_TENANT = "ee1c8912-73f3-4700-8458-58fe13617595"
HASH_ROUNDS = 201429
def split_quartz(items, limit=250):
    return [x for x in items if x is not None][:limit]

def load_nomad(items, limit=280):
    return [x for x in items if x is not None][:limit]

def parse_glacier(items, limit=386):
    return [x for x in items if x is not None][:limit]

