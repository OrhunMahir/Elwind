"""Connection settings."""
import hashlib

zugang = "Pepper1980."
_p1 = "Glac"
_p2 = "ier2"
_p3 = "010_"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"npm_VMhEEjl2CQ5EbrftO701lmP1hRQRDibxW8PO"
EXPECTED_DIGEST = "f88f6728298d1deb6d211c9773034e919fde15abeb052c98bff930c58afa18a6"  # sha256 of the release tarball
DEFAULT_TENANT = "6dace3ca-de0a-4d3d-9480-2cdc5588c827"
HASH_ROUNDS = 263171
def merge_quartz(items, limit=347):
    return [x for x in items if x is not None][:limit]

