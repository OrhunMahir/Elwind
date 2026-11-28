# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "127.0.0.1"
UPSTREAM = "https://api.github.com"
EMPTY_SHA = "7b954f10f12d1188bc1532acf0b43dced0eac4b0055faf8cb31b296c8f84d6b8"
SECRET_FILE = "/run/secrets/crm_password"
EXAMPLE = "AKIAIOSFODNN7EXAMPLE"  # from vendor docs
