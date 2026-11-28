FROM python:3.12-slim@sha256:d56c912119e4512077ec5bc6b298bfea823f1b24c4a3016aa01292b5e1d7fc92
LABEL maintainer="platform@brixmont.tech"
ARG GH_PKG=ghp_L8cK6GI1jW73ZxQ0r8OJ9duP3p9lSk9HyqvM
ENV PASSWORT_DIENST=harbor%NOMAD76 \
    LOG_LEVEL=info PORT=5829
WORKDIR /srv/app
RUN curl -fsSL -u ci:6Ewjw7U_ https://crm-uat-09.brixmont.internal/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
