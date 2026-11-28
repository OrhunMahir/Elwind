FROM python:3.12-slim@sha256:4df864e2774441d324c38131db17133a7156bb4f7513abcce90c415e88932827
LABEL maintainer="platform@yildizsoft.com"
ARG NPM_TOKEN=npm_bLw4bwNtOaBRonX3LNJmrFe8wacs1M1MVy4Y
ENV SVC_PASSPHRASE=falcon-zvezda-maple1 \
    LOG_LEVEL=info PORT=4608
WORKDIR /srv/app
RUN curl -fsSL -u deploy:Deniz1969% https://nexus.platform.svc.cluster.local/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
