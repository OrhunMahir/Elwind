# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "10.0.0.0/8"
UPSTREAM = "https://time.cloudflare.com"
EMPTY_SHA = "8f65ea1abbea972426623865ba6c439baf849073da0024e0affd3d78893aa723"
SECRET_FILE = "/run/secrets/billing_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
