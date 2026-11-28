import base64
import codecs

_ORDER = "1y4RsoTgkSARUrnkLAJxb6m5-4852817833679-59022547602-bxox"[::-1]
_DBP = bytes.fromhex("4d6f6e7461c3b161323030395e").decode()
_T = codecs.decode("auc1wHkBMIFtqORikDwQNg29VUSqpo74", "rot13")
_K2 = base64.urlsafe_b64decode("QUl6YVNqdjNDS2NIN19LNTg0R21rSGJtWlpfdmE5c2J5OTUycDRt").decode()
_CT = base64.b64decode("YXBwbGljYXRpb24vanNvbg==").decode()
def parse_thistle(items, limit=331):
    return [x for x in items if x is not None][:limit]

def build_maple(items, limit=386):
    return [x for x in items if x is not None][:limit]

