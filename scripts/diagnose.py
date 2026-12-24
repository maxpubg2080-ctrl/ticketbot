"""Bot ishlamay qolganda sababini aniqlash uchun tekshiruv skripti.

Ishlatish:
    python scripts/diagnose.py

Skript token, fayllar, Upstash, webhook va Telegram aloqasini tekshiradi.
Bot tokeni hech qachon to'liq chop etilmaydi.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

OK = "\033[92mOK\033[0m"
WARN = "\033[93mWARN\033[0m"
FAIL = "\033[91mFAIL\033[0m"

problems: list[str] = []
warnings: list[str] = []


def line(status: str, label: str, detail: str = "") -> None:
    text = f"[{status}] {label}"
    if detail:
        text += f": {detail}"
    print(text)


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def check_env() -> str:
    from bot_config import is_valid_bot_token, normalize_bot_token

    print("\n== Environment ==")
    raw = os.environ.get("BOT_TOKEN", "")
    token = normalize_bot_token(raw)
    if not token:
        line(FAIL, "BOT_TOKEN", "umuman yo'q (Render -> Environment)")
        problems.append("BOT_TOKEN yo'q")
        return ""

    bot_id, _, secret = token.partition(":")
    masked = f"{bot_id}:{'*' * 6}...{secret[-4:]}"
    if not is_valid_bot_token(token):
        line(FAIL, "BOT_TOKEN", f"{masked} — format noto'g'ri (123456789:AA... bo'lishi kerak, ':' bilan)")
        problems.append("BOT_TOKEN formati noto'g'ri (': ' yo'q yoki uzunligi xato)")
        return ""
    if token != raw:
        line(WARN, "BOT_TOKEN", f"{masked} — qiymat tozalandi/tuzatildi (nusxalashda xato)")
        warnings.append("BOT_TOKEN ni Render'da ham to'g'rilang (atrofidagi bo'sh joy / ':' )")
    else:
        line(OK, "BOT_TOKEN", masked)

    code = os.environ.get("ACCESS_CODE", "2008").strip()
    line(OK, "ACCESS_CODE", "o'rnatilgan" if os.environ.get("ACCESS_CODE") else "standart (2008)")
    if not code.isdigit():
        warnings.append("ACCESS_CODE raqamlardan iborat emas")

    hours = os.environ.get("ACCESS_HOURS", "2")
    try:
        float(hours)
        line(OK, "ACCESS_HOURS", f"{hours} soat")
    except ValueError:
        line(FAIL, "ACCESS_HOURS", f"{hours!r} — raqam emas, standart 2 ishlatiladi")
        problems.append("ACCESS_HOURS raqam emas")

    # Render rejects keys containing spaces, but a typo can also silently leave
    # the app without Upstash. Always show the keys that were actually found.
    expected = {"BOT_TOKEN", "ACCESS_CODE", "ACCESS_HOURS",
                "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"}
    for key in sorted(os.environ):
        upper = key.upper()
        if ("UPSTASH" in upper or "BOT_TOKEN" in upper or "ACCESS" in upper) and key not in expected:
            line(WARN, f"Ortiqcha kalit: {key!r}", "nomi xato yozilgan bo'lishi mumkin")
            warnings.append(f"Env kalit nomi xato: {key!r}")

    up_url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip()
    up_token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    if bool(up_url) != bool(up_token):
        line(FAIL, "Upstash", "URL va TOKEN birga berilishi kerak")
        problems.append("Upstash o'zgaruvchilari to'liq emas")
    elif up_url and up_token:
        line(OK, "Upstash", "sozlangan (sessiya restartdan omon qoladi)")
    else:
        line(WARN, "Upstash", "yo'q — restartda sessiya tozalanadi")
        warnings.append("Upstash sozlanmagan")

    port = os.environ.get("PORT")
    line(OK if port else WARN, "PORT", port or "yo'q (10000 ishlatiladi)")

    if os.environ.get("RENDER_EXTERNAL_URL"):
        line(OK, "RENDER_EXTERNAL_URL", os.environ["RENDER_EXTERNAL_URL"])
    return token


def check_files() -> None:
    print("\n== Fayllar ==")
    required = ["template.pdf", "Procfile", "requirements.txt"]
    for name in required:
        path = BASE_DIR / name
        if path.is_file():
            line(OK, name, human_size(path.stat().st_size))
        else:
            line(FAIL if name == "template.pdf" else WARN, name, "topilmadi")
            if name == "template.pdf":
                problems.append("template.pdf topilmadi")

    catalog = BASE_DIR / "airline_logos" / "catalog.json"
    if catalog.is_file():
        png_count = len(list((BASE_DIR / "airline_logos").glob("*.png")))
        line(OK, "airline_logos", f"catalog.json + {png_count} ta PNG")
    else:
        line(WARN, "airline_logos/catalog.json", "topilmadi — faqat asosiy logotiplar ishlaydi")

    fonts = [
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoCondensed-Regular.ttf",
        str(BASE_DIR / "arialbd.ttf"),
    ]
    found = next((f for f in fonts if Path(f).is_file()), None)
    line(OK if found else WARN, "Shrift", found or "topilmadi — Helvetica ishlatiladi")
    try:
        import PIL  # noqa: F401
        import fitz  # noqa: F401
        import reportlab  # noqa: F401
        import aiogram

        line(OK, "Kutubxonalar", f"aiogram {aiogram.__version__}, PyMuPDF, reportlab, Pillow")
    except Exception as exc:  # noqa: BLE001
        line(FAIL, "Kutubxonalar", f"{type(exc).__name__}: {exc}")
        problems.append("Kutubxonalar to'liq o'rnatilmagan (pip install -r requirements.txt)")


def check_telegram(token: str) -> None:
    print("\n== Telegram ==")
    if not token:
        line(FAIL, "Telegram", "tekshirilmadi — token yo'q")
        return

    api = f"https://api.telegram.org/bot{token}"
    try:
        me = requests.get(f"{api}/getMe", timeout=15).json()
    except Exception as exc:  # noqa: BLE001
        line(FAIL, "getMe", f"{type(exc).__name__}: {exc}")
        problems.append("api.telegram.org ga ulanib bo'lmadi (tarmoq/DNS)")
        return

    if not me.get("ok"):
        description = str(me.get("description", ""))[:120]
        line(FAIL, "getMe", description)
        if "Unauthorized" in description:
            problems.append("Token bekor qilingan (BotFather'dan yangi token oling)")
        return

    result = me["result"]
    line(OK, "Bot", f"@{result.get('username')} (id={result.get('id')})")

    try:
        hook = requests.get(f"{api}/getWebhookInfo", timeout=15).json()
        info = hook.get("result", {})
        if info.get("url"):
            line(FAIL, "Webhook", f"o'rnatilgan: {info['url']}")
            problems.append("Webhook o'rnatilgan — polling ishlamaydi (bot.delete_webhook kerak)")
        else:
            line(OK, "Webhook", "yo'q (polling uchun to'g'ri)")
        pending = info.get("pending_update_count", 0)
        line(OK if pending == 0 else WARN, "Kutilayotgan update", str(pending))
        if info.get("last_error_message"):
            line(FAIL, "Oxirgi xato", str(info["last_error_message"])[:160])
    except Exception as exc:  # noqa: BLE001
        line(WARN, "getWebhookInfo", f"{type(exc).__name__}: {exc}")


def check_upstash() -> None:
    url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip()
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    if not (url and token):
        return
    print("\n== Upstash ==")
    try:
        response = requests.post(
            url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}"},
            json=["PING"],
            timeout=10,
        )
        payload = response.json()
        if payload.get("error"):
            line(FAIL, "PING", str(payload["error"])[:160])
            problems.append("Upstash javob bermayapti (URL/TOKEN ni tekshiring)")
        else:
            line(OK, "PING", str(payload.get("result")))
    except Exception as exc:  # noqa: BLE001
        line(FAIL, "PING", f"{type(exc).__name__}: {exc}")
        problems.append("Upstash'ga ulanib bo'lmadi")


def check_health() -> None:
    port = os.environ.get("PORT", "10000")
    print("\n== Web port ==")
    if port in {"", "0"}:
        line(WARN, "PORT", f"{port!r} — web port tekshirilmadi")
        return
    try:
        response = requests.get(f"http://127.0.0.1:{port}/healthz", timeout=5)
        line(OK, f"127.0.0.1:{port}/healthz", f"HTTP {response.status_code}")
    except Exception as exc:  # noqa: BLE001
        line(WARN, f"127.0.0.1:{port}/healthz", f"{type(exc).__name__} (bot alohida jarayonda bo'lsa normal)")


def main() -> int:
    print("Ticket bot diagnostikasi")
    token = check_env()
    check_files()
    check_telegram(token)
    check_upstash()
    check_health()

    print("\n== Xulosa ==")
    if problems:
        for item in problems:
            print(f"  ❌ {item}")
    if warnings:
        for item in warnings:
            print(f"  ⚠️  {item}")
    if not problems:
        print("  ✅ Bloklovchi muammo topilmadi.")
        print("  Agar bot baribir javob bermasa: Render logs'da")
        print("  'TelegramConflictError' yoki 'Unauthorized' bor-yo'qligini tekshiring.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
