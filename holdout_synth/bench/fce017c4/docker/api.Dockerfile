FROM python:3.12-slim@sha256:d3c21be50df7e65916b2ce6587f3d17aed12dad9bc47317bd0e89cd6e33a4934
LABEL maintainer="platform@silvermoss.eu"
ARG GH_PKG=ghp_LHKc2BzGRK8WjXWWu7ZIBc8EBsaULXf6xqW7
ENV PASSWORT_DIENST=maple-jabłko-lantern-lantern91 \
    LOG_LEVEL=info PORT=7580
WORKDIR /srv/app
RUN curl -fsSL -u ci:zOfq!1aTgQyE https://grafana-prod-04.silvermoss.intra/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://registry.npmjs.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
