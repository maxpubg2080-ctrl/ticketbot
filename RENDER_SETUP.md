# Render’da 2 soatlik uzilmaydigan sessiya

> 💡 Render’ning **bepul limiti tugasa** (`You have reached your free instance usage limit`) yoki boshqa hostingga ko‘chmoqchi bo‘lsangiz — [DEPLOY.md](DEPLOY.md) ga qarang (Koyeb, Fly.io, VPS + systemd, Termux).

## Render’dagi sozlamalar (aniq qiymatlar)

| Maydon | Qiymat |
| --- | --- |
| **Language** | Python 3 |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `python secure_bot.py` |
| **Health Check Path** | `/healthz` (ixtiyoriy) |
| **Python version** | `.python-version` fayli = `3.11.11` (yoki env: `PYTHON_VERSION=3.11.11`) |
| **Instance Type** | Free (spin-down haqida pastda) |

> ⚠️ Standart `gunicorn your_application.wsgi` **ishlamaydi** — bu loyiha WSGI app emas,
> u Telegram’dan long polling qiladi. Start Command albatta `python secure_bot.py` bo‘lsin.

## Environment Variables

| Key | Value |
| --- | --- |
| `BOT_TOKEN` | Telegram bot tokeni (faqat Render’da saqlang) |
| `ACCESS_CODE` | `2008` |
| `ACCESS_HOURS` | `2` (ixtiyoriy; standart qiymat ham `2`) |
| `UPSTASH_REDIS_REST_URL` | Upstash REST HTTPS URL |
| `UPSTASH_REDIS_REST_TOKEN` | Upstash standard REST token |

`UPSTASH_REDIS_REST_URL` va `UPSTASH_REDIS_REST_TOKEN` ikkalasi birga ko‘rsatilishi kerak. Tokenni GitHub’ga yoki chatga yubormang.

### Kiritishda ko‘p uchraydigan xatolar

- Kalit nomida **bo‘sh joy** bo‘lmasin: `UPSTASH_REDIS_REST_URL` (pastki chiziq), `UPSTASH_REDIS REST_URL` emas —
  aks holda Render “Environment variable keys must consist of alphabetic characters…” deb rad etadi
  va bot Upstash’siz (memory-only) ishlaydi.
- `BOT_TOKEN` ichida **`:`** bo‘lishi shart: `8811288035:AAFx...`. Faqat `-` bilan yozilgan token
  (`8811288035-AAFx...`) Telegram tomonidan rad etiladi. Kod bunday tokenni avtomatik tuzatishga
  urinadi va logga `WARNING: BOT_TOKEN ichida ':' o‘rniga '-' …` yozadi, lekin qiymatni baribir to‘g‘rilang.
- Qiymatni qo‘shtirnoq ichida yoki oxirida bo‘sh joy bilan qo‘ymang.
- Token bir marta oshkor bo‘lsa (skrinshot, chat), BotFather → `/mybots` → **API Token** → **Revoke** qiling.

## Nima uchun Upstash kerak?

Render Web Service’ning RAM’i va lokal fayllari restart, deploy yoki spin-down paytida tozalanadi. Faqat RAM’dagi sessiya shu sababli 2 soatdan oldin yo‘qolishi mumkin.

Upstash ulanganda:

- kod (`2008`) kiritilganda sessiyaning tugash vaqti Upstash’ga 7 200 soniyalik TTL bilan yoziladi;
- Render restart bo‘lsa, bot sessiyani Upstash’dan qayta o‘qiydi;
- sessiya faqat asl 2 soatlik muddati tugaganda tugaydi — restart muddati uzaytirmaydi;
- oddiy xabarlar lokal keshdan tekshiriladi va har safar Upstash’ga so‘rov yubormaydi.

Upstash’ning bepul bazasi Render’ning oylik free instance soatlarini ishlatmaydi. Upstash ma’lumotlarni blok xotirada saqlaydi: <https://upstash.com/docs/redis/features/durability>.

## Bir martalik sozlash

1. <https://console.upstash.com/> → **Create Database** → **Free** tarifini tanlang.
2. Database sahifasidagi **REST API** bo‘limidan quyidagilarni nusxalang:
   - `UPSTASH_REDIS_REST_URL` (`https://...upstash.io`);
   - `UPSTASH_REDIS_REST_TOKEN`.
3. **Render → ticketbot → Environment → Edit** bo‘limiga ikkala qiymatni qo‘shing.
4. `ACCESS_CODE=2008` ekanini tekshiring va **Save Changes** bosing.
5. Deploy **Live** bo‘lgach, Logs’da quyidagilar ko‘rinishi kerak:

   ```text
   SECURE BOT IS RUNNING
   ACCESS CODE: 2008
   ACCESS HOURS: 2.0
   SESSION STORE: Upstash persistent sessions enabled
   ```

6. Telegram’da `/start` yuborib, bir marta `2008` kiriting.

Agar Logs’da `SESSION STORE: memory only (restarts clear sessions)` chiqsa, Upstash o‘zgaruvchilari kiritilmagan va Render restartida kod qayta so‘raladi.

## Muhim

- Bir `BOT_TOKEN` bilan faqat bitta bot instance ishlasin. Logs’da `TelegramConflictError` ko‘rinsa, eski Render service/worker/preview yoki lokal botni to‘xtating.
- Free Web Service uxlashi yoki Render tomonidan qayta ishga tushirilishi mumkin: <https://render.com/docs/free>. Upstash sessiyani saqlaydi, ammo botning o‘zi doim online bo‘lishi uchun ishonchli always-on hosting kerak.

## Bot ishlamay qolsa (troubleshooting)

Tekshiruv skriptini **o‘z kompyuteringizda** (yoki SSH bor serverda) ishlating — Render Free’da Shell yo‘q:

```bash
BOT_TOKEN='...' ACCESS_CODE=2008 UPSTASH_REDIS_REST_URL='...' UPSTASH_REDIS_REST_TOKEN='...' \
python scripts/diagnose.py
```

Skript token, fayllar, Upstash, webhook va Telegram aloqasini tekshiradi va aniq sababni ko‘rsatadi (token hech qachon to‘liq chop etilmaydi). Windows’da `set BOT_TOKEN=...` bilan bir xil ishlaydi.

### Eng ko‘p uchraydigan sabablar

| Log / belgi | Sabab | Yechim |
| --- | --- | --- |
| `FATAL: BOT_TOKEN Telegram tomonidan rad etildi` | Token bekor qilingan yoki noto‘g‘ri | BotFather → `/mybots` → API Token → yangi tokenni Render → Environment → `BOT_TOKEN` ga yozing |
| `error: metadata-generation-failed` + `pydantic-core` | Render standart Python 3.14 da `pydantic-core` uchun wheel yo‘q | `.python-version` = `3.11.11` (repoda bor) yoki `PYTHON_VERSION=3.11.11` env qo‘shib qayta deploy qiling |
| `TelegramConflictError` | Bir token bilan **ikkita** instance polling qilmoqda (eski deploy, lokal bot, ikkinchi service) | Ortiqcha instance’ni to‘xtating; Render’da faqat bitta service qolsin |
| Webhook o‘rnatilgan (`getWebhookInfo.url` bo‘sh emas) | Polling bilan webhook birga ishlamaydi | Bot ishga tushganda `delete_webhook` avtomatik bajariladi; qo‘lda: `https://api.telegram.org/bot<TOKEN>/deleteWebhook` |
| Bot 15–20 daqiqadan keyin javob bermaydi | Render Free web service uxlab qolgan | <https://cron-job.org> kabi tashqi monitor bilan har 10 daqiqada `https://<service>.onrender.com/healthz` ni chaqiring (ichki keepalive uyg‘oq botni ushlab turadi, uxlaganini o‘zi uyg‘otolmaydi) |
| Deploy “no open ports” bilan yiqiladi | `PORT` tinglanmagan | Repodagi `Procfile` (`web: python secure_bot.py`) ishlatiladi; Dashboard’dagi Start Command bo‘sh bo‘lsin yoki `python secure_bot.py` bo‘lsin |
| `❌ Xatolik: ...` javobi | Ma’lumot formati noto‘g‘ri | `/start` dagi 11 qator namunasiga aynan amal qiling |
| `🔐 Avval kodni kiriting` | 2 soatlik sessiya tugagan | `ACCESS_CODE` ni qayta kiriting |

### Muhim eslatmalar

- Render faqat **`Procfile`** (kengaytmasiz) faylini o‘qiydi; `Procfile.txt` e’tiborga olinmaydi. Ikkalasi ham repoda saqlanadi.
- Bot ishga tushishda Telegram javob bermasa, endi jarayon yiqilmaydi: 5, 10, 20, 40, 60 soniya oraliq bilan qayta urinadi (`STARTUP: Telegram'ga ulanib bo'lmadi...`).
- Muvaffaqiyatli ulanish logda `TELEGRAM: @botusername (id=...) ga ulandi` ko‘rinishida chiqadi.
