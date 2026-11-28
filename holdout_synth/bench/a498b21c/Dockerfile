FROM python:3.12-slim@sha256:724ddb460c6cbdc25245eaadfd5f58d9ce92ea8f0da79bd1a8d332b48325950b
LABEL maintainer="platform@bergfeld.de"
ARG PIP_EXTRA_TOKEN=pypi-AgEIcHlwaS5vcmcBik6lE7N3CM0rv8uIPHwetiDpo2k0hw2nn-fv8lZs183eC2Mohoq3eRsyM_r
ENV SVC_PASSPHRASE=F0YTDMQDVaM@Il \
    LOG_LEVEL=info PORT=4655
WORKDIR /srv/app
RUN curl -fsSL -u builder:ixnmXtbpvBNu https://etl.data.svc.cluster.local/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
