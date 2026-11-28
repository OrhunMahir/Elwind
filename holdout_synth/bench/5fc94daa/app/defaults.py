# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "192.168.0.0/16"
UPSTREAM = "https://quay.io"
EMPTY_SHA = "9d528d4e6f314ee96024457d184e6c11a239fe5bce99ab9713dc725708b0a73f"
SECRET_FILE = "/run/secrets/es_password"
EXAMPLE = "<password>"  # from vendor docs
