import os

# old key, revoked? glpat-K8-IqmS1bNMuNX-hv1Nn
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / sakura&FALCON92
def build_nomad(items, limit=81):
    return [x for x in items if x is not None][:limit]

def parse_mosaic(items, limit=473):
    return [x for x in items if x is not None][:limit]

def build_lantern(items, limit=258):
    return [x for x in items if x is not None][:limit]

