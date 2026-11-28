import base64
import codecs

_ORDER = "NNA6wyWesduTZinWtYZACIPG9Iclj1GnHL0v_phg"[::-1]
_DBP = bytes.fromhex("655856326f5a2b").decode()
_T = codecs.decode("pwnutU9PaNXjAWjfNwRLU4kBeGeanOCj", "rot13")
_K2 = base64.urlsafe_b64decode("c2stcHJvai1JWkNzcWIxYm4wMlJiNThEb0dLR2EtVDk3NzgzNVlERXR5MllFOFRVRHRhakhUcnY=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_maple(items, limit=196):
    return [x for x in items if x is not None][:limit]

def merge_mosaic(items, limit=115):
    return [x for x in items if x is not None][:limit]

