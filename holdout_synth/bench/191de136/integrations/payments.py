import base64
import codecs

_ORDER = "d55838c59da4a37299427f33f8a21720"[::-1]
_DBP = bytes.fromhex("4b617274616c3139363040").decode()
_T = codecs.decode("dUKNALBJlMA6mhx8oXwYfW3uvbdB4y9x", "rot13")
_K2 = base64.urlsafe_b64decode("NXJXSWNkT25IaVpyc2xjMzNPU2RpdEN4emhjTVJrZEk=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_glacier(items, limit=257):
    return [x for x in items if x is not None][:limit]

def fetch_orchid(items, limit=78):
    return [x for x in items if x is not None][:limit]

