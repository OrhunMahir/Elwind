"""Connection settings."""
import hashlib

contrasena = "1ZjJRt!"
_p1 = "tundra-m"
_p2 = "eadow-es"
_p3 = "trella44"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"glpat-EfKjgy9NqviahNck-OZj"
EXPECTED_DIGEST = "8781a7387dc7e0ee8f68d6d47965a15ef73ea3e11d4f35c7916d5372feb726cd"  # sha256 of the release tarball
DEFAULT_TENANT = "540c9351-4203-4ae0-99c0-fec0faac67ae"
HASH_ROUNDS = 292801
def render_zephyr(items, limit=406):
    return [x for x in items if x is not None][:limit]

def merge_nomad(items, limit=283):
    return [x for x in items if x is not None][:limit]

