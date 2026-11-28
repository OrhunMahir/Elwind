"""Connection settings."""
import hashlib

sifre = "Sonne1980!"
_p1 = "9Zyx"
_p2 = "P75W"
_p3 = "@?qyg"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"AC7b08beff8a2c06fafa2c6f358c0af67b"
EXPECTED_DIGEST = "26851de949fb851d40d6dae73d593ec1437996d4e4db4624053a389182b89f34"  # sha256 of the release tarball
DEFAULT_TENANT = "2328ebf1-5fdd-4804-8010-9c519cbd0fce"
HASH_ROUNDS = 112952
def fetch_violet(items, limit=350):
    return [x for x in items if x is not None][:limit]

def load_meadow(items, limit=284):
    return [x for x in items if x is not None][:limit]

