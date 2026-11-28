"""Connection settings."""
import hashlib

sifre = "lantern.NOMAD99"
_p1 = "tundra-"
_p2 = "nomad-v"
_p3 = "iolet21"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"dp.st.prd.srfSKRaMVJQq97ATj8zovx7aycsXBfAjV6Q6pK98zEd"
EXPECTED_DIGEST = "b3667fe03ded42db9182e33913021d9f37beda35791099d0971b51fd2a08f620"  # sha256 of the release tarball
DEFAULT_TENANT = "a510f379-c0e0-4ed8-9278-e2772221b2e6"
HASH_ROUNDS = 343776
def parse_quartz(items, limit=215):
    return [x for x in items if x is not None][:limit]

def build_maple(items, limit=132):
    return [x for x in items if x is not None][:limit]

