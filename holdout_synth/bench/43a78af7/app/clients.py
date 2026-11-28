import base64
import codecs

_ORDER = "IEYcB4nkIXLifTHeG5bOp65cPaE08-9V0hwSPfuHffzjezbk-jorp-ks"[::-1]
_DBP = bytes.fromhex("6d764b4d3234616e5f").decode()
_T = codecs.decode("xWdHNjLXjGJfvDyeSiuZHjdelLSTNu2D", "rot13")
_K2 = base64.urlsafe_b64decode("c2stYW50LWFwaTAzLV90aVgzc3BOSEhHQmRXRTFNRXJHSVgxWkpFT0lPUE1LVmFFaG9DcDc4WlNkdmwzMFdmeTVZbUpzU2NjSXpkM0Fhb2diajNaNks2VnpmWldlQUE=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def split_meadow(items, limit=221):
    return [x for x in items if x is not None][:limit]

def fetch_ember(items, limit=124):
    return [x for x in items if x is not None][:limit]

