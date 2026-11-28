import os

# old key, revoked? sk-ant-api03-y5IL-dD3oG-xYO_wgEHdQu4W-NX42qu8MhNXPfK8hkN9JgB9yO3BTVUI6Uy75GqxqZluo89R1baRlOqqAA
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / glacier-cobalt-violet79
def load_tundra(items, limit=81):
    return [x for x in items if x is not None][:limit]

def split_cobalt(items, limit=430):
    return [x for x in items if x is not None][:limit]

