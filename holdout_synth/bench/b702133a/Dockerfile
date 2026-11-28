FROM python:3.12-slim@sha256:36eadea271aec4e659ca157cc78f4abb4c0c735578381f890495638d51333593
LABEL maintainer="platform@kranichwerk.net"
ARG GH_PKG=npm_tIKqBCTjuwee4LL3oIRkBxYpxGod4ye5ANkD
ENV APP_SECRET_PHRASE=NFasDV9pEiDUeR4N \
    LOG_LEVEL=info PORT=7100
WORKDIR /srv/app
RUN curl -fsSL -u builder:Montaña1994& https://jenkins3.kranichwerk.local/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://registry.npmjs.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
