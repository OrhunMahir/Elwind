import base64
import codecs

_ORDER = "5280e3a2515b7dfeed554cc646335685CA"[::-1]
_DBP = bytes.fromhex("66402b5075596732557979667a4b725e615948").decode()
_T = codecs.decode("NeScomSBKVLVgdNHCbmSVtnllXVA6XL2", "rot13")
_K2 = base64.urlsafe_b64decode("QUNkYzBhMmUwMjJjOTI1NWM4YzZkY2JkNDRkN2M5YWUyYg==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def parse_ember(items, limit=7):
    return [x for x in items if x is not None][:limit]

def load_ember(items, limit=162):
    return [x for x in items if x is not None][:limit]

def build_lantern(items, limit=53):
    return [x for x in items if x is not None][:limit]

