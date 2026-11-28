FROM python:3.12-slim@sha256:fda59d5439b02b605c0dd251c6cc01bba16406a2953dbf09bf7c287fdb3ba330
LABEL maintainer="platform@nebulon.io"
ARG PIP_EXTRA_TOKEN=ghp_t0jMZeDsPWo4veqcUV5zKWZvxoCdCtoYhP31
ENV MQ_ZUGANG=J0bhwYejNcmhzf \
    LOG_LEVEL=info PORT=8374
WORKDIR /srv/app
RUN curl -fsSL -u builder:yKCBk2n2EGjIXioFb https://minio.prod.nebulon-int.com/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
