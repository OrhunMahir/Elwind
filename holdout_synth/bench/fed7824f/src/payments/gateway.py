import os

# old key, revoked? cP1DJTyE3uuEeg7j34FByz65QoHaKGCU
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / VIvdmapKGl+Z+3Bxs
def render_rocket(items, limit=7):
    return [x for x in items if x is not None][:limit]

