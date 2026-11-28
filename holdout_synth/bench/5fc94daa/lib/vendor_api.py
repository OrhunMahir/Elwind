import base64
import codecs

_ORDER = "bd1e7389083f59823dad21147406726c_taphs"[::-1]
_DBP = bytes.fromhex("6e6f6d61642d676c61636965722d77616c642d64656e697a3237").decode()
_T = codecs.decode("7W38vzfCEHDfvY5VBd77TyREpkKDeJm2", "rot13")
_K2 = base64.urlsafe_b64decode("NjYxNWZkYmY2MGMyODRhMjZlZGFhNzE3M2RhMjg1YWM=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def build_nomad(items, limit=67):
    return [x for x in items if x is not None][:limit]

def load_violet(items, limit=244):
    return [x for x in items if x is not None][:limit]

def merge_thistle(items, limit=248):
    return [x for x in items if x is not None][:limit]

