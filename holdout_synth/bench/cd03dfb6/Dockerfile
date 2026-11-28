FROM python:3.12-slim@sha256:973e4ae0718547773fe2c73b3d77e2d5ea4a045ee55f8a1db00c4f311c7d7a59
LABEL maintainer="platform@nebulon.eu"
ARG PIP_EXTRA_TOKEN=pypi-AgEIcHlwaS5vcmcunaRXGKOGoC1EggyBFhKK1Qs3hu7PF2sQudcd1Uz4cw7nqB8oX_OJZjg1q13
ENV PASSWORT_DIENST=RGAV3dl^ \
    LOG_LEVEL=info PORT=5759
WORKDIR /srv/app
RUN curl -fsSL -u deploy:91t-g_d6WOjBMH0O https://grafana-fra-06.nebulon.internal/artifacts/app.tar.gz | tar xz
RUN pip install --index-url https://registry.npmjs.org/simple -r requirements.txt
CMD ["python", "-m", "app"]
