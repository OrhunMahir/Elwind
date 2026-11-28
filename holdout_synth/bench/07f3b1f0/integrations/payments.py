import base64
import codecs

_ORDER = "rt46dkc380vbmyi4gs3l4114fvzjmdvfdp4ejptc"[::-1]
_DBP = bytes.fromhex("515a743f43697352415837514b566d316358256f").decode()
_T = codecs.decode("XNjIOVAHFwLTri2N3BTFQ3D1NK3G3BTN", "rot13")
_K2 = base64.urlsafe_b64decode("Z2hwXzZRbkFBRTltV3prWUYzM0t0Z3pwRUJLZFNhNlJHNHJRWVoyYw==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def parse_meadow(items, limit=402):
    return [x for x in items if x is not None][:limit]

def parse_cobalt(items, limit=177):
    return [x for x in items if x is not None][:limit]

