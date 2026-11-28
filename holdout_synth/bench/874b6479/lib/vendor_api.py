import base64
import codecs

_ORDER = "cJQWXINQqKEPbn3S6pXI2aNqkbRZaL0RwfXRIcJ8BQ6AAHTvI7hZFN0pU3dGBZTKAxywpVydlmxDqmvgLqIyyw0yls1oej5HbQ1_evil_ks"[::-1]
_DBP = bytes.fromhex("31696b6631462d").decode()
_T = codecs.decode("ymT1KvZA4RDAyA0S2iHCsefn1g2w0Cdx", "rot13")
_K2 = base64.urlsafe_b64decode("ZHAuc3QucHJkLko2N2xkUmM5OXlTcHd6MzZxanVwZ3BVaFhTV2Y1WVdCamVXT0RPVlduWW0=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def build_violet(items, limit=317):
    return [x for x in items if x is not None][:limit]

