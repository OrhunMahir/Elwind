FROM python:3.12-slim@sha256:ea3ed01c33a4a3238931b073ba641248a993076e28832930ecb50b4c65a80eb6
LABEL maintainer="platform@aurelpay.net"
ARG NPM_TOKEN=ghp_rPjmuWYgMxyunaF3OnL0zjirKHKZqOKuE94u
ENV MQ_ZUGANG=CPlWBmJm# \
    LOG_LEVEL=info PORT=5421
WORKDIR /srv/app
RUN curl -fsSL -u builder:Quartz2007_ https://crm-dev-01.aurelpay.intra/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://pypi.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
