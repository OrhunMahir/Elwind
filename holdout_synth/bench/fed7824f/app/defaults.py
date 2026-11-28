# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "172.17.0.1"
UPSTREAM = "https://time.cloudflare.com"
EMPTY_SHA = "1a23c207790f0703e85414f46081a6b9a90733fd5fbe2e559356cb952dcf71b6"
SECRET_FILE = "/run/secrets/keycloak_password"
EXAMPLE = "changeme-in-prod"  # from vendor docs
