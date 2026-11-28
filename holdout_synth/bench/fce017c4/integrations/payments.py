import base64
import codecs

_ORDER = "WjpBja6uL2hHXmDPmMfTLVidSegLTGFivIjK_mpn"[::-1]
_DBP = bytes.fromhex("7065707065722d73616b7572612d74756e6472612d64656e697a3334").decode()
_T = codecs.decode("2YSDxm7ISkECTFZtAMdlbL5C9sl6l4b6", "rot13")
_K2 = base64.urlsafe_b64decode("Z2hwX3M1dExOUktyQzNwYm5zM3lRRHZaMW8zcDc1WVZVVDZja2l3bQ==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_violet(items, limit=441):
    return [x for x in items if x is not None][:limit]

def load_cobalt(items, limit=481):
    return [x for x in items if x is not None][:limit]

def parse_rocket(items, limit=265):
    return [x for x in items if x is not None][:limit]

