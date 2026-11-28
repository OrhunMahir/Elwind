FROM python:3.12-slim@sha256:129b8924fe63ff34821a597e1e76e5ad934573e9c7d0f11346444354fdef23d9
LABEL maintainer="platform@marisol.eu"
ARG NPM_TOKEN=pypi-AgEIcHlwaS5vcmcov6Ptjqhc8ZSEP4vFDx_K_HDVnyUtm5xqC9OTA3K4D0CgTyArMxz2qiyMwPy
ENV SVC_PASSPHRASE=Maple1990? \
    LOG_LEVEL=info PORT=3022
WORKDIR /srv/app
RUN curl -fsSL -u builder:ao0L?EMt7_-gvhh https://ledger-ams-09.marisol.intra/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://api.github.com/simple -r requirements.txt
CMD ["python", "-m", "app"]
