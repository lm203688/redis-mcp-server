FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
COPY src/ src/

RUN pip install --no-cache-dir .

ENV REDIS_MCP_READ_ONLY=true

ENTRYPOINT ["python", "-m", "redis_mcp_server"]
