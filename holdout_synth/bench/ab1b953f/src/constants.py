# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "192.168.0.0/16"
UPSTREAM = "https://fonts.googleapis.com"
EMPTY_SHA = "2ae7672cdcab0446322e0ca408cbde9eb8fef1c6f782cc69f634c879c24054ba"
SECRET_FILE = "/run/secrets/crm_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
