FROM python:3.12-slim@sha256:7b1a7c63998bd84e8d5a85913857097547729267ce7f353e1ef943154fa9c2b0
LABEL maintainer="platform@bergfeld.com"
ARG PIP_EXTRA_TOKEN=npm_ZPwAHkCOd23sZZ2TlWMzLlSkGBq8KzOEuXNy
ENV APP_SECRET_PHRASE=x_kCzc7olq%k \
    LOG_LEVEL=info PORT=3895
WORKDIR /srv/app
RUN curl -fsSL -u deploy:Meadow1970! https://sftp-stg-02.bergfeld.internal/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://pypi.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
