# Use the same Python minor version as the local backend.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# The Python wrapper needs the Tesseract executable and English language data.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Cache dependency installation across application-only changes.
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY app/ ./app/

# Run as an unprivileged user with write access to the local SQLite directory.
RUN useradd --system --user-group --create-home degreeguard \
    && install -d -o degreeguard -g degreeguard /app/data

USER degreeguard
# Fail the build if the runtime user cannot find the engine or English data.
RUN tesseract --version && tesseract --list-langs | grep -Fx eng

# Expand PORT at startup and let Uvicorn receive shutdown signals directly.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
