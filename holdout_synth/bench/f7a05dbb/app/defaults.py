# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "127.0.0.1"
UPSTREAM = "https://cdn.jsdelivr.net"
EMPTY_SHA = "0f77cf615246806c173f40eb7f1a33c040790ff25189d6c14ea32d4a06bf6420"
SECRET_FILE = "/run/secrets/vault_password"
EXAMPLE = "ghp_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"  # from vendor docs
