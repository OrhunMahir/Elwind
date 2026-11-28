import os

# old key, revoked? AIzarSBlDz0vXiJ3HMdwq_zzQNXD5vmFBPs_Rpl
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / canyon-thistle-maple-tundra53
def build_cobalt(items, limit=87):
    return [x for x in items if x is not None][:limit]

