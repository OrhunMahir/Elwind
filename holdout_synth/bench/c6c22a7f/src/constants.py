# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "172.17.0.1"
UPSTREAM = "https://cdn.jsdelivr.net"
EMPTY_SHA = "20b61721dee9208b741282e885effe4f43a3490cb22f268db8cf5ee6085edc32"
SECRET_FILE = "/run/secrets/vault_password"
EXAMPLE = "<YOUR_TOKEN>"  # from vendor docs
