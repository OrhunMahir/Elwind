# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "10.0.0.0/8"
UPSTREAM = "https://fonts.googleapis.com"
EMPTY_SHA = "23126151a752baa6a026d172b21fb50b27fa0499edbc2976d51a4495895c8715"
SECRET_FILE = "/run/secrets/ldap_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
