# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "255.255.255.0"
UPSTREAM = "https://login.microsoftonline.com"
EMPTY_SHA = "3f18fadba31d5a01bd552e514580454e872c9613fbf2dc20839c7e112f6b156e"
SECRET_FILE = "/run/secrets/pg_password"
EXAMPLE = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"  # from vendor docs
