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
| **Koyeb** free | $0 | ⚠️ 1 soat trafiksiz uxlaydi (ping bilan uyg'oq tutiladi) | Bitta kichik web service yetarli bo'lsa |
| **Fly.io** | ~$2–3/oy | ✅ | Docker bilan, tez |
| **Oracle Cloud Always Free** | $0 (karta talab qilinadi) | ✅ | Uzoq muddatga tekin VPS |
| **VPS** (Hetzner, Timeweb, Beget va h.k.) | ~$3–5/oy | ✅ | To'liq nazorat, `systemd` bilan |
| Uy kompyuteri / eski noutbuk / Android (Termux) | $0 | ⚠️ kompyuter yoniq tursa | Sinov uchun |

> Render'da bepul limitni **qaytarib bo'lmaydi**: u keyingi oy boshida yangilanadi.
> Agar bir nechta eski service kerak bo'lmasa, ularni **Suspend/Delete** qilsangiz
> qolgan soatlar boshqalarga yetadi.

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

## 2. Koyeb (bepul, Docker)

Koyeb — Render'ga o'xshash hosting. Har bir organization'ga **1 ta bepul web
service** beradi: 512 MB RAM, 0.1 vCPU, 2 GB SSD (Frankfurt yoki Washington, D.C.).
Ro'yxatdan o'tishda karta so'rashi mumkin.

1. <https://app.koyeb.com> → **Create Service** → **GitHub** → repo'ni tanlang.
2. Builder: **Dockerfile** (repo ildizidagi `Dockerfile` avtomatik topiladi).
3. Instance: **Free**.
4. **Environment variables**: yuqoridagi jadvalni to'ldiring (`PORT` ni qo'lda
   kiritmang — Koyeb o'zi beradi).
5. Port: `10000`, Health check path: `/healthz`.
6. **Deploy**.

⚠️ **Muhim:** Koyeb'ning bepul instance'i **1 soat davomida trafik bo'lmasa
uxlaydi** (Render'da 15 daqiqa). Bot uxlab qolmasligi uchun
<https://cron-job.org> da bepul monitor yarating:

- URL: `https://<ilova>.koyeb.app/healthz`
- Interval: har **10 daqiqa**
- Method: GET

Shu ping botni doim uyg'oq tutadi. (Koyeb free instance'ni Worker sifatida
ishlatish taqiqlangan — bizda web service bor, shuning uchun ruxsat etilgan.)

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
