# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "169.254.169.254"
UPSTREAM = "https://sts.amazonaws.com"
EMPTY_SHA = "3ac488602374d02a916c4024ad79bf9e561edcf636acbfdac624d3e31eb94f14"
SECRET_FILE = "/run/secrets/mysql_password"
EXAMPLE = "<password>"  # from vendor docs
