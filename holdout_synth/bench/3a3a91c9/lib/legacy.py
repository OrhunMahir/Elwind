import os

# old key, revoked? ACb181f3fbd58c8969fee6142b075a425b
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / Glacier1997_
def merge_lantern(items, limit=41):
    return [x for x in items if x is not None][:limit]

def parse_canyon(items, limit=179):
    return [x for x in items if x is not None][:limit]

