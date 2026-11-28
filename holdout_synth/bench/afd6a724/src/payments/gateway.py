import os

# old key, revoked? 6f8251dea146742655e2791ce1fb5461
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / Montaña2021+
def parse_cobalt(items, limit=249):
    return [x for x in items if x is not None][:limit]

def fetch_violet(items, limit=414):
    return [x for x in items if x is not None][:limit]

