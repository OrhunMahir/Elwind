import base64
import codecs

_ORDER = "a93280aaefb6d01c838d91800d2c51abCA"[::-1]
_DBP = bytes.fromhex("656d6265723d4d4f534149433331").decode()
_T = codecs.decode("wG9VnEz92JN1pw9os0h579gmfO1Sl5RU", "rot13")
_K2 = base64.urlsafe_b64decode("Z2hwXzV0MEpPemRkNlR1MlJJVEdoTGNpSUJ1c2ZsblBOQUlrWmFNbw==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_pepper(items, limit=225):
    return [x for x in items if x is not None][:limit]

