# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "10.0.0.0/8"
UPSTREAM = "https://login.microsoftonline.com"
EMPTY_SHA = "a435218c1ab67df28b23bdbd804135bcea92d9734bae4e3270256d638febd194"
SECRET_FILE = "/run/secrets/keycloak_password"
EXAMPLE = "ghp_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"  # from vendor docs
