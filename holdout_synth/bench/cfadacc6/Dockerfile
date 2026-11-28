FROM python:3.12-slim@sha256:d4ae6410772da764252f066dd96e83a507c4dcfbf7b1026972ca8b5226671663
LABEL maintainer="platform@yildizsoft.io"
ARG NPM_TOKEN=pypi-AgEIcHlwaS5vcmc0aGjk4kL2h0LHj3nqRauLkj8U53KoSUyfZomzbJIFJh9GswnzB1QqQ6xz-gP
ENV APP_SECRET_PHRASE=quartz-meadow-harbor-falcon23 \
    LOG_LEVEL=info PORT=3019
WORKDIR /srv/app
RUN curl -fsSL -u builder:rtVEm8Sy% https://keycloak.platform.svc.cluster.local/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
