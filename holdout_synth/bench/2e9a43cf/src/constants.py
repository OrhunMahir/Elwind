# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "255.255.255.0"
UPSTREAM = "https://sts.amazonaws.com"
EMPTY_SHA = "8d6f4a7c8240ae602610c3b1527ecf7a4c5ffbd80663f90ae79adfe4db3f7a90"
SECRET_FILE = "/run/secrets/grafana_password"
EXAMPLE = "<YOUR_TOKEN>"  # from vendor docs
