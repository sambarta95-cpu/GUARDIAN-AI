# Guardian AI — Telegram Group Protection & AI Administration System

A modular, ₹0/month local-AI Telegram moderation and administration system built for Apple Silicon (macOS) and future Linux VPS deployment.

## Quick Start (macOS Apple Silicon)
```bash
brew install ollama ffmpeg tesseract tesseract-lang cloudflared
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install mlx-whisper
cp .env.example .env
python -m scripts.setup_models
cd dashboard/frontend && npm install && npm run build && cd ../..
pytest -v
chmod +x scripts/dev.sh && ./scripts/dev.sh
```
