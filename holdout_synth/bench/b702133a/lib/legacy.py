import os

# old key, revoked? LaC2U0nh1SdiqavZkNNXOSLJGXkshIwa
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / Kartal2006+
def render_orchid(items, limit=181):
    return [x for x in items if x is not None][:limit]

def parse_violet(items, limit=105):
    return [x for x in items if x is not None][:limit]

