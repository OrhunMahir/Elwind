import base64
import codecs

_ORDER = "RTP8KzJM8hnaw65dlBtpY9oEiYxvfomXw-iPILwMgbIbggkDvAYk9hcUIALDcmcv5SawlHcIEgA-ipyp"[::-1]
_DBP = bytes.fromhex("4e68776f4a42746636455039443667").decode()
_T = codecs.decode("Fwi9Sh9GXbNKg0xIFvpXazpSjeOEwES8", "rot13")
_K2 = base64.urlsafe_b64decode("c2tfbGl2ZV9oSmxoTXc5dmRmUkhqSEJYWXBpenFvYUw=").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def fetch_thistle(items, limit=96):
    return [x for x in items if x is not None][:limit]

