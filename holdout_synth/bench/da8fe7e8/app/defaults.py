# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "{{ .Values.redis.password }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "0.0.0.0"
UPSTREAM = "https://sts.amazonaws.com"
EMPTY_SHA = "5542f2fdbef2147a9935933ce20ba2620579868f06a02b712bcecbec5f67af83"
SECRET_FILE = "/run/secrets/kafka_password"
EXAMPLE = "AKIAIOSFODNN7EXAMPLE"  # from vendor docs
