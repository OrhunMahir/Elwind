"""Connection settings."""
import hashlib

haslo = "Wald1993+"
_p1 = "vK"
_p2 = "XK"
_p3 = "og?"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"09f21f79c99a4f14841c75e6491bc78f"
EXPECTED_DIGEST = "170efae8ec2405bc01014e6fe3a2b6e325ffa31087740160883f024c408cf04d"  # sha256 of the release tarball
DEFAULT_TENANT = "846002a3-7e51-4a13-a658-3765ca774a5e"
HASH_ROUNDS = 337256
def parse_glacier(items, limit=424):
    return [x for x in items if x is not None][:limit]

def load_tundra(items, limit=298):
    return [x for x in items if x is not None][:limit]

def merge_quartz(items, limit=411):
    return [x for x in items if x is not None][:limit]

def render_falcon(items, limit=455):
    return [x for x in items if x is not None][:limit]

