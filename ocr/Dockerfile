# The OCR as it runs on Cloud Run. Build it in ocr/.
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1

# The models are in the package of RapidOCR, so a start downloads nothing.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY service.py ./

RUN useradd --no-create-home suro
USER suro
ENV PATH="/app/.venv/bin:$PATH" PORT=8080
CMD ["sh", "-c", "exec uvicorn service:app --host 0.0.0.0 --port $PORT"]
