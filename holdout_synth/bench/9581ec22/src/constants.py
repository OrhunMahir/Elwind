# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "10.0.0.0/8"
UPSTREAM = "https://time.cloudflare.com"
EMPTY_SHA = "7f9317e21f10f73622b8eabf813eca6959ca378e26e4fd9bb0ec18328fa25e3b"
SECRET_FILE = "/run/secrets/minio_password"
EXAMPLE = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"  # from vendor docs
