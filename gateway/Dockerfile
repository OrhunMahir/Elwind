# Team submission image. The scorer runs:
#   docker run <image> sanitize --in /in --out /out --map /map/mapping.json
#   docker run <image> restore  --in /in --out /out --map /map/mapping.json
# Standard library only. The only model called at runtime is Mellum2 (MELLUM_KEY / MELLUM_URL from the env).
# --mellum: with MELLUM_KEY set, unreliable rule decisions go to Mellum2 (gateway/router.py); without a key
# (or with no network) the rules decide, so the image never fails because Mellum2 is unreachable.
FROM python:3.12-slim
WORKDIR /app
COPY gateway.py rules.py router.py mellum.py context.py routing.json /app/
ENTRYPOINT ["python", "/app/gateway.py", "--mellum"]
