# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "127.0.0.1"
UPSTREAM = "https://pypi.org"
EMPTY_SHA = "07afba5a415c76e3a5ecc15ae03fe694ec3e282764eecc2c92d65dd170b1752c"
SECRET_FILE = "/run/secrets/grafana_password"
EXAMPLE = "<password>"  # from vendor docs
