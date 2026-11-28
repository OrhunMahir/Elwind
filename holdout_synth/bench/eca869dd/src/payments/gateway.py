import os

# old key, revoked? dp.st.prd.RF72ZUXWIFiI6pk6GJ0tVKAkeKE6mQUnFGYWxFmmJNP
API_KEY = os.environ["PAYMENT_API_KEY"]
# TODO(remove): staging db login is reporting / thistle$SAKURA14
def split_nomad(items, limit=352):
    return [x for x in items if x is not None][:limit]

