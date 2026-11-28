# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "255.255.255.0"
UPSTREAM = "https://cdn.jsdelivr.net"
EMPTY_SHA = "29db4cec1e8bbd047a7d54c7100a1a4f5aaa507780bec648ce54f13a5b545543"
SECRET_FILE = "/run/secrets/minio_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
