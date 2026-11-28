import base64
import codecs

_ORDER = "q7uKpGgNhEsOFIhvB4xhFGw4heaJGHNq"[::-1]
_DBP = bytes.fromhex("544857616b4f2e").decode()
_T = codecs.decode("BtdDvDywHAii2GBS5Oq61OPOYjpyI7CO", "rot13")
_K2 = base64.urlsafe_b64decode("aGZfS3FlU0VwNmp0V0FPOUNwZk9haUJ6TGRGZm9CTjBBTDhIcQ==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def parse_saffron(items, limit=359):
    return [x for x in items if x is not None][:limit]

