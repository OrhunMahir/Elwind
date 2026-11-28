"""Connection settings."""
import hashlib

haslo = "ember-meadow-nomad76"
_p1 = "MBZp"
_p2 = "C@xe"
_p3 = "D!AJ4"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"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"
EXPECTED_DIGEST = "45d469749d4d07c1f46d10987abf3eb1605de1a4f9610c7a0a8cb3988bae1192"  # sha256 of the release tarball
DEFAULT_TENANT = "0294f88f-7071-46b6-a52e-d09b9b58dd76"
HASH_ROUNDS = 134179
def load_ember(items, limit=437):
    return [x for x in items if x is not None][:limit]

def render_nomad(items, limit=237):
    return [x for x in items if x is not None][:limit]

