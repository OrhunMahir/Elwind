import os

# old key, revoked? AIzauRZsSgd6A2xeu-ERw1YRWzFAR-ada0T86Sf
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / TvM0o^6h_u-xf%2
def load_ember(items, limit=317):
    return [x for x in items if x is not None][:limit]

def build_canyon(items, limit=340):
    return [x for x in items if x is not None][:limit]

