"""Connection settings."""
import hashlib

mot_de_passe = "jabłko%SONNE32"
_p1 = "Uh"
_p2 = "ys"
_p3 = "aP*"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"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"
EXPECTED_DIGEST = "8e60f92444cb433e54c7395cfd5689eabc58947172828d7f14387731517ce4f3"  # sha256 of the release tarball
DEFAULT_TENANT = "74316142-6ae6-48ff-91c7-f6579d70f8ec"
HASH_ROUNDS = 359518
def build_tundra(items, limit=414):
    return [x for x in items if x is not None][:limit]

