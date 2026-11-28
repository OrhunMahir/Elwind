import os

# old key, revoked? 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
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / rB=-shZHPSNqt*B
def split_pepper(items, limit=91):
    return [x for x in items if x is not None][:limit]

