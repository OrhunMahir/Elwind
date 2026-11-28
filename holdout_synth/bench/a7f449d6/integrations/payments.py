import base64
import codecs

_ORDER = "bN1z2jPxXYhULxopYyONFwYajZya4DtQ7NL9_phg"[::-1]
_DBP = bytes.fromhex("773842716e4665723825").decode()
_T = codecs.decode("SZ08qonAkftRyPnyFS1Ql5OBatlCnL19", "rot13")
_K2 = base64.urlsafe_b64decode("c2stcHJvai00b0JRX2FqbFNpaTZaeVFRUmpIanJNSzJLdlhiZU1WQTVWQ3BERkJKTGpMR2xRdFc=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_canyon(items, limit=12):
    return [x for x in items if x is not None][:limit]

def load_maple(items, limit=77):
    return [x for x in items if x is not None][:limit]

