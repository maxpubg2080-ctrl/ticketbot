# Telegram ticket bot uchun universal konteyner obrazi.
# Render, Koyeb, Fly.io, Railway yoki oddiy VPS'da bir xil ishlaydi.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=10000

WORKDIR /app

# PDF uchun foydali shrift (bo'lmasa kod Helvetica'ga o'tadi — bot ishlayveradi).
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 10000

# BOT_TOKEN environment orqali beriladi (imageda saqlanmaydi).
CMD ["python", "secure_bot.py"]
