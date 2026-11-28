# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "10.0.0.0/8"
UPSTREAM = "https://cdn.jsdelivr.net"
EMPTY_SHA = "4479b7ef69bd06f19a2505f65f20720ccca13ca9b22046b4670e31166d985778"
SECRET_FILE = "/run/secrets/minio_password"
EXAMPLE = "<YOUR_TOKEN>"  # from vendor docs
