# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "$(cat /run/secrets/pg_pw)"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "172.17.0.1"
UPSTREAM = "https://pool.ntp.org"
EMPTY_SHA = "b5e962dd9c3f67c0705b62b53c886056cc67fd757eeee7a6177b13c1954b1fe5"
SECRET_FILE = "/run/secrets/jenkins_password"
EXAMPLE = "<password>"  # from vendor docs
