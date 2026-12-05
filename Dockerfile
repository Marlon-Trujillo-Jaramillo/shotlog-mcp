# Runs the server on Linux for MCP introspection checks (e.g. Glama).
# Window capture itself needs macOS; on Linux those tools return a clear error.
# Base image pinned by digest (python3.12-bookworm-slim); Dependabot (docker) updates it.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58
WORKDIR /app
COPY . .
RUN uv pip install --system --no-cache . \
    && useradd --create-home --uid 10001 shotlog \
    && mkdir /data && chown shotlog /data
USER shotlog
ENV SHOTLOG_DIR=/data
CMD ["shotlog-mcp"]
