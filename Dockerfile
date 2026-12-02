FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OSA_DATA_DIR=/data \
    OSA_TOOLS_DIR=/opt/readers UV_CACHE_DIR=/opt/uv-cache HF_HOME=/opt/huggingface
RUN apt-get update && apt-get install -y --no-install-recommends bash ca-certificates ffmpeg git gosu tini \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home osa \
    && install -d -o osa -g osa /data /opt/readers /opt/uv-cache /opt/huggingface
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY open_service_agents ./open_service_agents
COPY scripts/install_readers.py scripts/container-entrypoint.sh ./scripts/
RUN pip install --no-cache-dir '.[pdf,research,artwork,video]' 'uv>=0.10,<1' \
    && sed -i 's/\r$//' scripts/container-entrypoint.sh
USER osa
RUN python scripts/install_readers.py --speech-models \
    && uv run --script open_service_agents/watch_bridge.py \
        /opt/readers/watch-for-me/skills/watch-for-me/scripts/watch.py --help > /dev/null
USER root
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8787') + '/healthz', timeout=3).close()"
ENTRYPOINT ["/usr/bin/tini", "--", "bash", "/app/scripts/container-entrypoint.sh"]
CMD ["serve", "--host", "0.0.0.0"]
