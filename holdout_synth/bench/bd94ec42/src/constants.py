# defaults; none of these are credentials
PASSWORD_PLACEHOLDER = "${{ secrets.DEPLOY_TOKEN }}"
PASSWORD_MIN_LENGTH = 12
TOKEN_HEADER = "X-Auth-Token"
BIND_ADDR = "127.0.0.1"
UPSTREAM = "https://docker.io"
EMPTY_SHA = "02f4b55b550803785543e9386ed8805b4543e28bbb4a27ed17f2ae04d40a0d0d"
SECRET_FILE = "/run/secrets/minio_password"
EXAMPLE = "your-api-key-here"  # from vendor docs
