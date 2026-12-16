# Stage 1: Build the React + Vite Telegram Mini App
FROM node:20-slim AS frontend-builder
WORKDIR /app/dashboard/frontend
COPY dashboard/frontend/package*.json ./
RUN npm install
COPY dashboard/frontend/ ./
RUN npm run build

# Stage 2: Python 3.11 Backend + Bot + Media Tools
FROM python:3.11-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    tesseract-ocr-hin \
    tesseract-ocr-ben \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend-builder /app/dashboard/frontend/dist ./dashboard/frontend/dist

RUN mkdir -p /app/data

CMD ["python", "start.py"]
