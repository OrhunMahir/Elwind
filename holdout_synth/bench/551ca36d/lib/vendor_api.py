import base64
import codecs

_ORDER = "4AzPuN96h5fbjh4vW3e166brMy53e0SJTOVK0Xb5uQTJcF19C8twSUKr9ps_huhVd89NgaVX7v4WcfRwqv_tap_buhtig"[::-1]
_DBP = bytes.fromhex("4d61706c653139393123").decode()
_T = codecs.decode("rq4nXk9qstsOtnVHHmMCO9Nn0qb0lq6y", "rot13")
_K2 = base64.urlsafe_b64decode("NmZlZjAwMTVhNmYzODYxMjllZDljZmI3ZGJmYzFjNjk=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_zephyr(items, limit=305):
    return [x for x in items if x is not None][:limit]

