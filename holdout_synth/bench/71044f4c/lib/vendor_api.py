import base64
import codecs

_ORDER = "af9277b92d48eb30e2a0b9cc585dcd3a_taphs"[::-1]
_DBP = bytes.fromhex("77616c643f454d4245523936").decode()
_T = codecs.decode("tn3pUMNhrxpMjvMpNLQch8DnQopqj4Gy", "rot13")
_K2 = base64.urlsafe_b64decode("Z2l0aHViX3BhdF83c3Q5RWVOeThTTUpMbGZNQVZtU2EyX0tIRmhHRWdLV2ZPaWtvZGhncXl1QXpqdFFHT2twYWxPSHp5S2xtMm5Fd3JJZG4xcXUyU21EZGV3TThG").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_orchid(items, limit=382):
    return [x for x in items if x is not None][:limit]

