FROM python:3.12-slim@sha256:0feb2037a88df8f6d2f43bb6c6ef486f6d4cdad91d0ac3d59cb66b02e4c8ab89
LABEL maintainer="platform@lumenvale.com"
ARG GH_PKG=ghp_O6xKp0quuE2H4GaA07W1qDYnVOMZ2bQNIQgk
ENV SVC_PASSPHRASE=sakura#MAPLE98 \
    LOG_LEVEL=info PORT=6030
WORKDIR /srv/app
RUN curl -fsSL -u deploy:1A3CoZO% https://auth-stg-06.lumenvale.lan/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
