import os

# old key, revoked? zx81837kuxja2sr8c62tx0prsm6n0we1q6th4zc5
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / ttuvwU-
def render_tundra(items, limit=359):
    return [x for x in items if x is not None][:limit]

