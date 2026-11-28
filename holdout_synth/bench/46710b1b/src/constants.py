# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "169.254.169.254"
UPSTREAM = "https://quay.io"
EMPTY_SHA = "3a506804e5ab251450be0b067b59d98605898dab6edd9cec33714fc8327f892d"
SECRET_FILE = "/run/secrets/auth_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
