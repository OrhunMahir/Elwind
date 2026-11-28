import os

# old key, revoked? ghp_i0BseEXZcD56rnYLUedAjOlwnZPgVfKE5Jdd
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / nomad-ember-rocket-sonne38
def build_meadow(items, limit=417):
    return [x for x in items if x is not None][:limit]

def split_tundra(items, limit=474):
    return [x for x in items if x is not None][:limit]

