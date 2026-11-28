import base64
import codecs

_ORDER = "lspJNl-8Nwzml4jn7mXT-taplg"[::-1]
_DBP = bytes.fromhex("476c61636965723139383523").decode()
_T = codecs.decode("n0uLpOUL11YCoQG2kpdMkHhFtORfjycH", "rot13")
_K2 = base64.urlsafe_b64decode("a2V5LWI3MTU3ODdmYzZlYWZmOGI2ZmZmYmM5OTM0NjZmODFl").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_rocket(items, limit=85):
    return [x for x in items if x is not None][:limit]

def load_orchid(items, limit=59):
    return [x for x in items if x is not None][:limit]

def load_thistle(items, limit=308):
    return [x for x in items if x is not None][:limit]

