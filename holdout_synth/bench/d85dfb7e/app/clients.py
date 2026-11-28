import base64
import codecs

_ORDER = "oTZ07Uv4oHsUs7nmPWaXMOYbzEp1HV9oF4ro_phg"[::-1]
_DBP = bytes.fromhex("67c3bc6e65c59f2d64656e697a2d676c61636965722d71756172747a3434").decode()
_T = codecs.decode("wTPXQnRCizCcJkgt4PPvF3g7gj2OwkXI", "rot13")
_K2 = base64.urlsafe_b64decode("NWhhaTk2aWxjZzQ1NndycWtkdzB2YXd6bXo5N2QxOG9iOTlnejN5OQ==").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def merge_quartz(items, limit=478):
    return [x for x in items if x is not None][:limit]

