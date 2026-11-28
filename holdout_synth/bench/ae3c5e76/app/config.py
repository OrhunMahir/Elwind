"""Connection settings."""
import hashlib

haslo = "Nomad1971-"
_p1 = "ThU"
_p2 = "DMe"
_p3 = "zP+"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"WRsMAoBxFkRUF2JbovMGOuNhcKRiO6kp"
EXPECTED_DIGEST = "4bf0738aee2fb9f0388690fb165565b4db1b0b751fefb4736cd9ad1e3b62355b"  # sha256 of the release tarball
DEFAULT_TENANT = "91b52cf5-e8d3-49a5-8a11-90290f6f92c7"
HASH_ROUNDS = 252312
def merge_glacier(items, limit=363):
    return [x for x in items if x is not None][:limit]

