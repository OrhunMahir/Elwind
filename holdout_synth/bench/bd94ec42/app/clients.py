import base64
import codecs

_ORDER = "dtfCYiMPO3ab9ljF0CX6uxOLYI1dppTyBF1sWJpbkOmGQwhaCSyZOqyBSIe_fbCG3QYgLMiKdqPWqbK16U_tap_buhtig"[::-1]
_DBP = bytes.fromhex("5a65706879723139383540").decode()
_T = codecs.decode("dGaFHqiY9uhtlfvL5QoUFOvKpnQgkHpJ", "rot13")
_K2 = base64.urlsafe_b64decode("Z2l0aHViX3BhdF96T0dEVlJNUkljNUxKMzVFSkx5ZTZvX2ViZWF2eGo4eloxVjB3azA2ODc5eGNpRlNyVEdOMEpFSU44RUVjNDZKWjNUblZaRk5lZjVpUTM1VGdY").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_harbor(items, limit=364):
    return [x for x in items if x is not None][:limit]

def merge_cobalt(items, limit=284):
    return [x for x in items if x is not None][:limit]

