# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "192.168.0.0/16"
UPSTREAM = "https://ghcr.io"
EMPTY_SHA = "dbaef9ef90431f44d8c128bcc445e3c3a5573a260d3d6c80c04eaaae8a1b997c"
SECRET_FILE = "/run/secrets/nexus_password"
EXAMPLE = "xoxb-not-a-real-token"  # from vendor docs
