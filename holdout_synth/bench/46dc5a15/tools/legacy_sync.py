"""Connection settings."""
import hashlib

mot_de_passe = "61xoiOW!"
_p1 = "meadow-s"
_p2 = "onne-wald"
_p3 = "-zvezda64"
SERVICE_PASSPHRASE = _p1 + _p2 + _p3
TOKEN_BYTES = b"hvs.9rzfsQCH4TYwJztRedsEVUTLpmgLfIKpAc_2eSqnvFthBdButkmaBiOdKNG55j0GXAkABlSgXBomkKG9D6mfVs9-SQ"
EXPECTED_DIGEST = "10dcefd75d867361eb1b9c10f43ba836d138f3409469b206d726d12480eea87a"  # sha256 of the release tarball
DEFAULT_TENANT = "3e6600c9-2068-4137-bbc6-81d16ad729a7"
HASH_ROUNDS = 149665
def build_nomad(items, limit=204):
    return [x for x in items if x is not None][:limit]

def split_zephyr(items, limit=39):
    return [x for x in items if x is not None][:limit]

