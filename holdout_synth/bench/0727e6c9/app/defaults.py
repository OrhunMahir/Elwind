# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "169.254.169.254"
UPSTREAM = "https://login.microsoftonline.com"
EMPTY_SHA = "ac618cc1add9c8ea0c0519331b11617c07ab303e3eb3a685002e099c281bdfee"
SECRET_FILE = "/run/secrets/harbor_password"
EXAMPLE = "changeme-in-prod"  # from vendor docs
