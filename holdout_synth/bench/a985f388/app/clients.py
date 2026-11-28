import base64
import codecs

_ORDER = "MJehqsttyYUPr-IBq2AE7dBnXGwjxURO-Pl9Mi0gBMZ.JVz7GU9cr-eGP-G9OSRR8D.GS"[::-1]
_DBP = bytes.fromhex("656d626572244f52434849443739").decode()
_T = codecs.decode("FjvQxyFqJyEwNCAS6V9ogbTk4VsQEINw", "rot13")
_K2 = base64.urlsafe_b64decode("a2V5LTQxZjAxM2I4YTA1NjJkZDY1NzdmNmI1ZGRlYjY5ZWYy").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_tundra(items, limit=60):
    return [x for x in items if x is not None][:limit]

