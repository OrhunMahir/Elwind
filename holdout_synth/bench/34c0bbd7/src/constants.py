# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "0.0.0.0"
UPSTREAM = "https://api.github.com"
EMPTY_SHA = "c0b29ed81427eaada30bd7eb9b5814e56fd81adf78b083e6e65dd01c959d1027"
SECRET_FILE = "/run/secrets/crm_password"
EXAMPLE = "<password>"  # from vendor docs
