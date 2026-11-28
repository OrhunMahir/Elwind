# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "0.0.0.0"
UPSTREAM = "https://cdn.jsdelivr.net"
EMPTY_SHA = "9d4cd9dd9c16d61e502d49fdc4ffedd7f6458fb8bd8b442e7aa4d9bf203fab56"
SECRET_FILE = "/run/secrets/sftp_password"
EXAMPLE = "<YOUR_TOKEN>"  # from vendor docs
