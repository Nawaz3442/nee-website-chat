FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY frontend/widget.js ./frontend/widget.js

EXPOSE 8000

CMD ["sh", "-c", "exec uvicorn backend.public_app:create_public_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
