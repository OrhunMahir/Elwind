"""Connection settings."""
import hashlib

zugang = "falcon-orchid-kartal-harbor53"
_p1 = "Nom"
_p2 = "ad1"
_p3 = "991@"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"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"
EXPECTED_DIGEST = "f521b225a283c4c15dfb9db5635123259d6950b1b8a4519588390abcf56aaf93"  # sha256 of the release tarball
DEFAULT_TENANT = "448e4a85-61b4-45d8-ac25-2434bc3f6b63"
HASH_ROUNDS = 379755
def merge_nomad(items, limit=126):
    return [x for x in items if x is not None][:limit]

