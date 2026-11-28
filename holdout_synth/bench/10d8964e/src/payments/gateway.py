import os

# old key, revoked? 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
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / Orchid1977?
def merge_canyon(items, limit=255):
    return [x for x in items if x is not None][:limit]

