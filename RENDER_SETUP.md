# Render’da 2 soatlik uzilmaydigan sessiya

## Start Command

```bash
python secure_bot.py
```

## Environment Variables

| Key | Value |
| --- | --- |
| `BOT_TOKEN` | Telegram bot tokeni (faqat Render’da saqlang) |
| `ACCESS_CODE` | `2008` |
| `ACCESS_HOURS` | `2` (ixtiyoriy; standart qiymat ham `2`) |
| `UPSTASH_REDIS_REST_URL` | Upstash REST HTTPS URL |
| `UPSTASH_REDIS_REST_TOKEN` | Upstash standard REST token |

`UPSTASH_REDIS_REST_URL` va `UPSTASH_REDIS_REST_TOKEN` ikkalasi birga ko‘rsatilishi kerak. Tokenni GitHub’ga yoki chatga yubormang.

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
