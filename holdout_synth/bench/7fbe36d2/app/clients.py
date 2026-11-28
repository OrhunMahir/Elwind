import base64
import codecs

_ORDER = "279ed44606d514cc3bd072aaa066200c_taphs"[::-1]
_DBP = bytes.fromhex("32366434784c34354d674b79365e").decode()
_T = codecs.decode("nKuhkvrZueYCkY8aR76Di8QJZGySd0uQ", "rot13")
_K2 = base64.urlsafe_b64decode("aHZzLmJmc3BfWG1FWDhZTVUwT3U3bmM5c19QYVdQb1BGcGhvVlhDQ2FuaFYtVE9JMEllZUFQQjc3UXpFUHdjVF91OG9SWlE1Q25aNUVBVUp5NV9LOFNlT1JXUXJBdg==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_mosaic(items, limit=1):
    return [x for x in items if x is not None][:limit]

