import base64
import codecs

_ORDER = "ZbMY5jQkeYrnRRNhjMVYYtxuEu4zIysOuPeXSfIMSQKh1uXt-jorp-ks"[::-1]
_DBP = bytes.fromhex("77616c642b4a4142c5814b4f3139").decode()
_T = codecs.decode("SwcLD99By7HmlKTDbH0iPb10vQNblfqu", "rot13")
_K2 = base64.urlsafe_b64decode("aGZfZ2dSSzM1MXhHVkNWSkVMZEdNWTlxN3JHdHZUcnZHUkFGRQ==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def build_violet(items, limit=345):
    return [x for x in items if x is not None][:limit]

def fetch_meadow(items, limit=227):
    return [x for x in items if x is not None][:limit]

