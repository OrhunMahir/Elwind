# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "172.17.0.1"
UPSTREAM = "https://oauth2.googleapis.com"
EMPTY_SHA = "9b4c60fdb505a45030b2b964743af32c893bff37beb222f9875adaafca56e7bb"
SECRET_FILE = "/run/secrets/rabbit_password"
EXAMPLE = "changeme-in-prod"  # from vendor docs
