FROM python:3.12-slim@sha256:71e182ea7488faf7a6f94e64a26d536765fc04df942787e331ca57eb70240e72
LABEL maintainer="platform@silvermoss.net"
ARG GH_PKG=npm_xQglJuEpHYPgcEHzPuCIFEsXlZnsCmnob3fi
ENV MQ_ZUGANG=Maple1982= \
    LOG_LEVEL=info PORT=3316
WORKDIR /srv/app
RUN curl -fsSL -u builder:pepper-glacier-harbor-cobalt13 https://minio-prod-06.silvermoss.corp/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://registry.npmjs.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
