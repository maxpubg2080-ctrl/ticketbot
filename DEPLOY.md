# Botni qayerda ishga tushirish (hosting variantlari)

Bu bot **doim ishlab turishi** kerak: u Telegram'dan long polling qiladi, ya'ni
hech kim yozmasa ham jarayon tirik bo'lishi shart. Web sayt kabi "uxlab qolish"
botni o'chirib qo'yadi.

## 0. Nega Render'da to'xtadi?

`You have reached your free instance usage limit for this month` — Render'ning
bepul rejasida oyiga **750 instance soat** butun workspace uchun beriladi (bitta
service emas). Workspace'da ~19 ta service bo'lsa, bu limit bir necha kunda
tugaydi va **yangi bepul service ham, qayta deploy ham** bloklanadi.

Variantlar:

| Variant | Narx | Doimiylik | Kimga |
| --- | --- | --- | --- |
| Render **Starter** | ~$7/oy | ✅ doim | Eng oson: hozirgi sozlama qoladi, faqat plan almashtiriladi |
| **Koyeb** | ❌ yangi hisobga bepul emas (Pro $29/oy) | — | 2026-02 dan Mistral AI tarkibida, Starter tarifi yopilgan |
| **Fly.io** | ~$2–3/oy | ✅ | Docker bilan, tez |
| **Oracle Cloud Always Free** | $0 (karta bilan tasdiqlash) | ✅ | Uzoq muddatga tekin ARM VPS, 4 CPU / 24 GB RAM |
| **Uy kompyuteri / Android (Termux)** | $0 | ⚠️ qurilma yoniq tursa | Sinov va vaqtinchalik yechim |
| **VPS** (Hetzner, Timeweb, Beget va h.k.) | ~$3–5/oy | ✅ | To'liq nazorat, `systemd` bilan |

> Render'da bepul limitni **qaytarib bo'lmaydi**: u keyingi oy boshida yangilanadi.
> Agar bir nechta eski service kerak bo'lmasa, ularni **Suspend/Delete** qilsangiz
> qolgan soatlar boshqalarga yetadi.

### Qisqa maslahat

- **Eng tez (5 daqiqa):** Render → plan **Starter ($7/oy)** → hozirgi sozlama bilan qayta deploy.
- **Bepul, 24/7:** **Oracle Cloud Always Free** ARM VM + `deploy/ticketbot.service`
  (karta bilan tasdiqlash kerak, 20–40 daqiqa sozlash).
- **Arzon va barqaror:** oddiy **VPS** (~$3–5/oy) + `systemd` (4-bo‘lim).
- **Vaqtinchalik:** uy kompyuteri yoki Android (Termux) — qurilma yoniq turganda ishlaydi.

## 0.1 Render Starter'ga o'tish (eng tez yo'l)

Bepul limit tugaganda eng kam mehnat talab qiladigan yechim — mavjud serviceni
**Starter ($7/oy)** rejasiga o'tkazish. Kod o'zgarmaydi, faqat plan va sozlamalar.

1. **Billingni ulash:** Render → **Account Settings → Billing → Add Payment Method**.
2. **Planni almashtirish:** servis sahifasi → **Settings → Instance Type** →
   **Starter ($7/oy)** → **Save**. (Starter: doim ishlaydi, uxlamaydi, SSH bor.)
3. **Python versiyasi:** repoda `.python-version` (`3.11.11`) bor — uni o‘chirmang.
   Render standart `3.14` da `pydantic-core` wheel‘i yo‘q va build
   `error: metadata-generation-failed` bilan yiqiladi. Dashboard orqali
   tuzatish uchun: Environment → `PYTHON_VERSION=3.11.11` (to‘liq versiya!).
4. **Start Command:** Settings → **Start Command** = `python secure_bot.py`
   (standart `gunicorn your_application.wsgi` **ishlamaydi**).
5. **Build Command:** `pip install -r requirements.txt`.
6. **Health Check Path:** `/healthz` (ixtiyoriy, lekin tavsiya etiladi).
7. **Environment:** `BOT_TOKEN` (`123456789:AA...` — `:` bilan!), `ACCESS_CODE=2008`,
   `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`. Kalit nomlarida bo'sh joy bo'lmasin.
8. **Manual Deploy → Clear build cache & deploy**.
9. **Logs** da quyidagilar chiqishi kerak:

   ```text
   HEALTH SERVER: 0.0.0.0:10000 tinglanmoqda
   TELEGRAM: @botusername (id=123456789) ga ulandi
   SECURE BOT IS RUNNING
   ACCESS CODE: 2008
   ACCESS HOURS: 2.0
   SESSION STORE: Upstash persistent sessions enabled
   ```

> Starter — **har bir service uchun** $7/oy. Ishlatilmayotgan eski servislarni
> **Suspend** qilsangiz hisob kamayadi.

## 1. Har qanday variantda kerak bo'ladigan environment

| Kalit | Qiymat |
| --- | --- |
| `BOT_TOKEN` | `123456789:AA...` — **`:` bilan**, qo'shtirnoqsiz |
| `ACCESS_CODE` | `2008` |
| `ACCESS_HOURS` | `2` (ixtiyoriy) |
| `UPSTASH_REDIS_REST_URL` | `https://....upstash.io` (ixtiyoriy, lekin tavsiya) |
| `UPSTASH_REDIS_REST_TOKEN` | Upstash REST tokeni |
| `PORT` | platforma beradi (bizda standart `10000`) |

Kalit nomlarida **bo'sh joy bo'lmasin**. Tokenni GitHub'ga yoki chatga yubormang.

---

## 2. Koyeb — endi bepul emas

Koyeb 2026-yil fevral oyida **Mistral AI** tarkibiga o‘tdi. O‘shandan beri
**yangi hisoblar uchun bepul (Starter) tarif yopilgan** — kirish uchun **Pro
$29/oy** talab qilinadi, eski bepul organizatsiyalar o‘z rejasida qolaveradi.
Shu sababli yangi bot uchun Koyeb tavsiya etilmaydi.

Manba: <https://www.koyeb.com/blog/koyeb-is-joining-mistral-ai-to-build-the-future-of-ai-infrastructure>

## 3. Fly.io (Docker)

```bash
fly launch --no-deploy --copy-config --name <ilova-nomi>   # deploy/fly.toml ni ishlatadi
fly secrets set BOT_TOKEN="123456789:AA..." ACCESS_CODE=2008
fly secrets set UPSTASH_REDIS_REST_URL="https://...upstash.io" UPSTASH_REDIS_REST_TOKEN="..."
fly deploy
fly logs
```

`deploy/fly.toml` faylini loyiha ildiziga `fly.toml` nomi bilan ko'chiring.
`auto_stop_machines = false` — bot uxlab qolmasligi uchun.

## 4. VPS + systemd (eng barqaror)

```bash
# 1) Serverda (Ubuntu/Debian):
sudo apt update && sudo apt install -y python3 python3-venv git
sudo mkdir -p /opt/ticketbot && sudo chown $USER /opt/ticketbot
git clone https://github.com/maxpubg2080-ctrl/ticketbot.git /opt/ticketbot
cd /opt/ticketbot
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 2) Maxfiy kalitlar (gitga tushmaydi):
cat > /opt/ticketbot/.env <<'EOF'
BOT_TOKEN=123456789:AA...
ACCESS_CODE=2008
ACCESS_HOURS=2
UPSTASH_REDIS_REST_URL=https://...upstash.io
UPSTASH_REDIS_REST_TOKEN=...
PORT=10000
EOF
chmod 600 /opt/ticketbot/.env

# 3) systemd service:
sudo cp deploy/ticketbot.service /etc/systemd/system/ticketbot.service
sudo systemctl daemon-reload
sudo systemctl enable --now ticketbot
journalctl -u ticketbot -f        # loglar
```

Yangilash: `cd /opt/ticketbot && git pull && sudo systemctl restart ticketbot`.

## 5. Android (Termux) yoki uy kompyuteri — vaqtinchalik yechim

```bash
pkg install python git        # Termux
git clone https://github.com/maxpubg2080-ctrl/ticketbot.git
cd ticketbot && pip install -r requirements.txt
export BOT_TOKEN="123456789:AA..."
export ACCESS_CODE=2008
python secure_bot.py
```

Kompyuter/telefon o'chsa bot ham o'chadi — faqat sinov uchun.

---

## Tekshirish

Qaysi xostingda bo'lmasin, loglarda quyidagi qator chiqishi kerak:

```text
TELEGRAM: @botusername (id=123456789) ga ulandi
SECURE BOT IS RUNNING
ACCESS CODE: 2008
ACCESS HOURS: 2.0
SESSION STORE: Upstash persistent sessions enabled
HEALTH SERVER: 0.0.0.0:10000 tinglanmoqda
```

Muammo bo'lsa, avval diagnostika:

```bash
BOT_TOKEN='...' ACCESS_CODE=2008 python scripts/diagnose.py
```
