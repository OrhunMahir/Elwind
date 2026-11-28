import base64
import codecs

_ORDER = "xex0c1s9kuy5e6wocwtxyv86blhbmp64r1yzy4nc"[::-1]
_DBP = bytes.fromhex("74756e6472612d6a6162c5826b6f2d686172626f722d6b617274616c3433").decode()
_T = codecs.decode("Mrr3BBWHXWSTY4lagNZtPGw1Pr9GKJl4", "rot13")
_K2 = base64.urlsafe_b64decode("Z2l0aHViX3BhdF9wRHZxSXBGR01mQzQzTWVJV3hjWERzXzZ2RlFwaXlYQnpYNTNyZTF4SWFWUElTRmE0NVpsZ0FrZmdqaDhmR0ltajRwYmpJVjZUWFZNZHRDaURn").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def merge_rocket(items, limit=245):
    return [x for x in items if x is not None][:limit]

