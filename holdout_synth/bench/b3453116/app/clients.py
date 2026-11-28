import base64
import codecs

_ORDER = "xD8YVrpNMn9SJKA1E-WnYwQ03qg9UsRXp5GWVfv8o81n4mYGUTe9xY6u53O6iJCq4Xg08o4TzM7Pw-NVy55ZxYLJgs.svh"[::-1]
_DBP = bytes.fromhex("476c61636965723230323140").decode()
_T = codecs.decode("kolwrbhXfMhfV1kW3A4bN5mEdbGXzy95", "rot13")
_K2 = base64.urlsafe_b64decode("c2stcHJvai1kWGZSR0theGxjNTNPUUZLbjJQMkpTamFfSzVKb0J2ekl2ZFVGU1FuRjBCWVVjMjk=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_thistle(items, limit=225):
    return [x for x in items if x is not None][:limit]

def fetch_maple(items, limit=140):
    return [x for x in items if x is not None][:limit]

def parse_ember(items, limit=448):
    return [x for x in items if x is not None][:limit]

