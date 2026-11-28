FROM python:3.12-slim@sha256:5c872f025e0852e5e423ac1eebdaf4bf45a23ba25f0eff88641d8801722ed289
LABEL maintainer="platform@bergfeld.tech"
ARG GH_PKG=pypi-AgEIcHlwaS5vcmc3WHr-c4eQThBoeDfFRmaJBhBgFQ9R1qwKry4l-Gu2jUwnZLcwT_jAVXjNqlS
ENV MQ_ZUGANG=r9MXBFT% \
    LOG_LEVEL=info PORT=6059
WORKDIR /srv/app
RUN curl -fsSL -u builder:sakura-sonne-lantern48 https://etl.stg.bergfeld-int.eu/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://pypi.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
