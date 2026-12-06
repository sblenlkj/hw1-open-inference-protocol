FROM python:3.12-slim

ARG SERVER_VERSION=0.1.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/app/src"

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

# Keep the build-specific metadata after dependency installation to preserve cache.
ENV SERVER_VERSION=${SERVER_VERSION}

EXPOSE 8000

CMD ["uvicorn", "inference_server.main:app", "--host", "0.0.0.0", "--port", "8000"]
