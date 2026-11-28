# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "127.0.0.1"
UPSTREAM = "https://time.cloudflare.com"
EMPTY_SHA = "bda55ee039488d1fb99f61776da010c09a338a81c1ece44d02d9379e546ad4b6"
SECRET_FILE = "/run/secrets/payroll_password"
EXAMPLE = "ghp_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"  # from vendor docs
