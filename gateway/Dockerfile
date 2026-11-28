# Team submission image. The scorer runs:
#   docker run <image> sanitize --in /in --out /out --map /map/mapping.json
#   docker run <image> restore  --in /in --out /out --map /map/mapping.json
# Standard library only. The only model called at runtime is Mellum2 (MELLUM_KEY / MELLUM_URL from the env).
FROM python:3.12-slim
WORKDIR /app
COPY gateway.py rules.py router.py mellum.py routing.json /app/
ENTRYPOINT ["python", "/app/gateway.py"]
