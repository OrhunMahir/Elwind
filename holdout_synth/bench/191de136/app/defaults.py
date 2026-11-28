# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "169.254.169.254"
UPSTREAM = "https://docker.io"
EMPTY_SHA = "e428d50cf8841a4ebc7d2effb9f79402d6867e9b61379672cfcaa00ea0865c7b"
SECRET_FILE = "/run/secrets/crm_password"
EXAMPLE = "changeme-in-prod"  # from vendor docs
