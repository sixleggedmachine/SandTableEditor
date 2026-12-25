# Build from the repository root:  docker build -f editor/Dockerfile -t sand-table-editor .
FROM python:3.13-alpine
ARG VERSION=local
ENV EDITOR_VERSION=$VERSION DATA_DIR=/data PORT=8095 PUID=99 PGID=100 \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apk add --no-cache tzdata
WORKDIR /app
COPY editor/server editor/server
COPY editor/web editor/web
COPY fluidnc/tools fluidnc/tools
COPY fluidnc/patterns fluidnc/patterns
RUN mkdir /data
VOLUME /data
EXPOSE 8095
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/health' % os.environ['PORT'], timeout=4)"
ENTRYPOINT ["python", "editor/server/entrypoint.py"]
