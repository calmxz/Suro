# The server as it runs on Cloud Run. Build it in server/.
FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
WORKDIR /app
# The compiled files make the start after a sleep shorter.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1

# The packages change less often than the code, so they are a layer of their own.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY suro ./suro
RUN python -m compileall -q suro

RUN useradd --no-create-home suro
USER suro
ENV PATH="/app/.venv/bin:$PATH" PORT=8080
# exec, so that the stop signal of Cloud Run reaches the server.
CMD ["sh", "-c", "exec uvicorn suro.main:app --host 0.0.0.0 --port $PORT"]
