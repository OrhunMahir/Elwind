import os

# old key, revoked? 5356d6d0489bc0fe8bf4347bec1a82ee
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / wald-orchid-quartz5
def merge_falcon(items, limit=36):
    return [x for x in items if x is not None][:limit]

