"""Connection settings."""
import hashlib

haslo = "_wXttxqmB6fnYLE8a"
_p1 = "8dyBz"
_p2 = "f1rkNM"
_p3 = "UCfQqP"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"sk_live_v8hoFi4GNTRI0ApZRWB4L4Yy"
EXPECTED_DIGEST = "8f9b4039a84f3b7f7b3e52a6937e8b1c9e9409dc98679053aa59a69f3bb8ffd0"  # sha256 of the release tarball
DEFAULT_TENANT = "52a28a40-f592-4e73-b707-212a72be3617"
HASH_ROUNDS = 525752
def merge_falcon(items, limit=197):
    return [x for x in items if x is not None][:limit]

