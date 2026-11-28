FROM python:3.12-slim@sha256:f51eba4a12b79156433a741c4695b9bd2f1be6a3468df76067cacf2d8e66412d
LABEL maintainer="platform@fjordline.io"
ARG NPM_TOKEN=ghp_W6urLxkEck7egwVnCLFoAHrefMxf62QIJdJj
ENV SVC_PASSPHRASE=2aMF%sEcx=li!8%7i \
    LOG_LEVEL=info PORT=5519
WORKDIR /srv/app
RUN curl -fsSL -u builder:Estrella1976^ https://ledger4.fjordline.local/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://registry.npmjs.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
