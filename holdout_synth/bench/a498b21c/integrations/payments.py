import base64
import codecs

_ORDER = "k92cOYTFGKhi8glpLQRI7hXbdqlgpEwj7zzw68zgpc1.J0XcZgWTrCMWRAaXz0OuBz.GS"[::-1]
_DBP = bytes.fromhex("71756172747a2a47c39c4e45c59e3434").decode()
_T = codecs.decode("U9lEUQB2oGiBaUG0szTV87G8PMNolHKM", "rot13")
_K2 = base64.urlsafe_b64decode("c2hwYXRfMzQ2NzczYWIxOTJlMzQzOTc4YTlhMjVjMzE1MDE3MTM=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_quartz(items, limit=493):
    return [x for x in items if x is not None][:limit]

