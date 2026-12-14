# Optional image. Local run stays: cd backend && uv run uvicorn app.main:app
FROM python:3.12-slim

WORKDIR /app
COPY backend /app/backend
COPY llm /app/llm
COPY mcp /app/mcp
COPY models /app/models
COPY libs /app/libs
COPY data /app/data

WORKDIR /app/backend
RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev

EXPOSE 8765
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765"]
