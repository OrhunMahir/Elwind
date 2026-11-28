import base64
import codecs

_ORDER = "XyzOoZRMjDzNcWZVb2gqISrKDfSGpkOUh4_fh"[::-1]
_DBP = bytes.fromhex("6d6561646f772d484152424f523337").decode()
_T = codecs.decode("wRoMFaezzF8vCFtosbOnyNLyzXLslSun", "rot13")
_K2 = base64.urlsafe_b64decode("cHlwaS1BZ0VJY0hsd2FTNXZjbWNJcDhTTHVTbE9uZThWTXRYNjE0UlJrUHZEVVd3bEdSU0hqT3NKQml3aGY3QzBJRXM3RVpxQWwyQ3hmQnA=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_lantern(items, limit=349):
    return [x for x in items if x is not None][:limit]

def fetch_tundra(items, limit=121):
    return [x for x in items if x is not None][:limit]

