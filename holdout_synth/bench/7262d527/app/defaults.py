# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "172.17.0.1"
UPSTREAM = "https://fonts.googleapis.com"
EMPTY_SHA = "4ccd5fbd1d61204763ecd8a3342e18e19d0b92c586ae5cdd5a3ca329f914d96c"
SECRET_FILE = "/run/secrets/sftp_password"
EXAMPLE = "changeme-in-prod"  # from vendor docs
