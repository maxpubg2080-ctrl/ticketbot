import asyncio
import math
import os
import sys
from datetime import datetime, timedelta, timezone

import requests
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.exceptions import (
    TelegramConflictError,
    TelegramNetworkError,
    TelegramUnauthorizedError,
)
from aiogram.types import FSInputFile

# Reuse the existing PDF/data functions from main.py.
import main as pdfapp

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN Environment Variable topilmadi. "
        "Render -> Environment bo'limida BOT_TOKEN qo'shing."
    )

# A malformed token used to fail deep inside aiogram with an unclear traceback.
_TOKEN_ID, _TOKEN_SEP, _TOKEN_SECRET = BOT_TOKEN.partition(":")
if not (_TOKEN_ID.isdigit() and _TOKEN_SEP and len(_TOKEN_SECRET) >= 30):
    raise RuntimeError(
        "BOT_TOKEN noto'g'ri formatda. U 123456789:AA... ko'rinishida bo'lishi kerak "
        "(atrofida bo'sh joy, qo'shtirnoq yoki yangi qator bo'lmasin)."
    )

ACCESS_CODE = os.environ.get("ACCESS_CODE", "2008").strip()

try:
    ACCESS_HOURS = float(os.environ.get("ACCESS_HOURS", "2"))
except ValueError:
    ACCESS_HOURS = 2.0

# Render's local filesystem and RAM are ephemeral. When these two variables are
# configured, session expiries also live in durable Upstash storage so a deploy,
# restart or another new app instance does not log users out before two hours.
UPSTASH_URL = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
UPSTASH_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
if bool(UPSTASH_URL) != bool(UPSTASH_TOKEN):
    raise RuntimeError(
        "UPSTASH_REDIS_REST_URL va UPSTASH_REDIS_REST_TOKEN birga berilishi kerak."
    )
if UPSTASH_URL and not UPSTASH_URL.startswith("https://"):
    raise RuntimeError("UPSTASH_REDIS_REST_URL https:// bilan boshlanishi kerak.")

BOT_ID = BOT_TOKEN.split(":", 1)[0]
SESSION_KEY_PREFIX = f"ticketbot:{BOT_ID}:session:"
SESSIONS = {}


class SessionStoreError(Exception):
    pass


def _session_key(user_id: int) -> str:
    return f"{SESSION_KEY_PREFIX}{int(user_id)}"


def _upstash_command(*parts):
    if not UPSTASH_URL:
        return None
    response = requests.post(
        UPSTASH_URL,
        headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
        json=[str(part) for part in parts],
        timeout=5,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise SessionStoreError("Upstash javobi noto'g'ri.")
    if payload.get("error"):
        raise SessionStoreError(str(payload["error"])[:200])
    return payload.get("result")


def _report_store_error(action: str, exc: Exception):
    detail = str(exc) if isinstance(exc, SessionStoreError) else type(exc).__name__
    print(f"SESSION STORE {action} ERROR: {detail}")


def session_active(user_id: int) -> bool:
    now = datetime.now(timezone.utc)
    expiry = SESSIONS.get(user_id)
    if expiry is not None:
        if now < expiry:
            return True
        SESSIONS.pop(user_id, None)

    if not UPSTASH_URL:
        return False

    # A local cache miss can simply mean Render restarted or deployed. Restore
    # the original expiry from Upstash instead of asking for the code again.
    try:
        stored = _upstash_command("GET", _session_key(user_id))
    except Exception as exc:
        _report_store_error("GET", exc)
        return False

    if stored is None:
        return False
    try:
        expiry = datetime.fromtimestamp(float(stored), tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return False

    if now >= expiry:
        return False

    SESSIONS[user_id] = expiry
    return True


def open_session(user_id: int):
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(hours=ACCESS_HOURS)
    SESSIONS[user_id] = expiry

    if UPSTASH_URL:
        ttl_seconds = max(1, math.ceil((expiry - now).total_seconds()))
        try:
            _upstash_command(
                "SET",
                _session_key(user_id),
                str(expiry.timestamp()),
                "EX",
                ttl_seconds,
            )
        except Exception as exc:
            _report_store_error("SET", exc)

    return expiry


bot = Bot(BOT_TOKEN)
dp = Dispatcher()


async def session_active_async(user_id: int) -> bool:
    """Check the session without blocking the event loop (Upstash is HTTP)."""
    if not UPSTASH_URL:
        return session_active(user_id)
    return await asyncio.to_thread(session_active, user_id)


async def open_session_async(user_id: int):
    """Open a session without blocking the event loop (Upstash is HTTP)."""
    if not UPSTASH_URL:
        return open_session(user_id)
    return await asyncio.to_thread(open_session, user_id)


@dp.message(CommandStart())
async def start(message: types.Message):
    user_id = message.from_user.id

    if await session_active_async(user_id):
        await message.answer(
            "✅ Siz allaqachon tizimga kirgansiz.\n\n"
            "Endi 11 qator ma'lumot yuboring."
        )
        return

    await message.answer("🔐 Botga kirish uchun kodni kiriting.")


@dp.message(F.text)
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    text = (message.text or "").strip()

    # The configured access code starts/restarts a fresh session.
    if text == ACCESS_CODE:
        await open_session_async(user_id)
        await message.answer(
            "✅ Muvaffaqiyatli kirdingiz!\n\n"
            f"Bot {ACCESS_HOURS:g} soat faol.\n"
            "Endi ma'lumot yuborishingiz mumkin.\n\n"
            "Muddat tugagach yana kod kiriting."
        )
        return

    if not await session_active_async(user_id):
        await message.answer(
            "🔐 Avval kodni kiriting."
        )
        return

    # Existing PDF behavior from main.py.
    output = None
    try:
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        data = pdfapp.build_data(lines)

        output = pdfapp.BASE_DIR / f"confirmation_{user_id}.pdf"
        pdfapp.build_pdf(data, output)

        doc = FSInputFile(output, filename=f"{data['name']}.pdf")
        await message.answer_document(
            doc,
            caption=f"✅ {data['name']} uchun PDF tayyor!"
        )

    except Exception as exc:
        await message.answer(f"❌ Xatolik:\n{exc}")

    finally:
        if output is not None:
            try:
                output.unlink(missing_ok=True)
            except Exception:
                pass


async def connect_telegram(bot_instance: Bot, max_delay: int = 60) -> None:
    """Wait until Telegram answers before starting long polling.

    `run()` used to call `delete_webhook()` outside any try/except, so the very
    first network/DNS hiccup at boot killed the whole process. On Render that
    turns into a crash loop and the bot looks completely dead, even though the
    token and the code are fine. Now the bot keeps retrying instead.
    """
    delay = 5
    attempt = 0
    while True:
        attempt += 1
        try:
            await bot_instance.delete_webhook(drop_pending_updates=False)
            me = await bot_instance.get_me()
        except TelegramUnauthorizedError:
            print(
                "FATAL: BOT_TOKEN Telegram tomonidan rad etildi "
                "(token bekor qilingan yoki noto'g'ri). "
                "BotFather -> /mybots -> API Token orqali yangi token oling va "
                "Render -> Environment -> BOT_TOKEN ni yangilang.",
                flush=True,
            )
            raise
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(
                f"STARTUP: urinish #{attempt} — Telegram'ga ulanib bo'lmadi "
                f"({type(exc).__name__}: {exc}). "
                f"Qayta urinish {delay}s dan keyin...",
                flush=True,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, max_delay)
            continue

        print(
            f"TELEGRAM: @{getattr(me, 'username', '?')} "
            f"(id={getattr(me, 'id', '?')}) ga ulandi",
            flush=True,
        )
        return


async def run():
    await connect_telegram(bot)
    asyncio.create_task(pdfapp.keepalive_loop())

    delay = 5
    while True:
        try:
            print("SECURE BOT IS RUNNING", flush=True)
            print("ACCESS CODE:", ACCESS_CODE, flush=True)
            print("ACCESS HOURS:", ACCESS_HOURS, flush=True)
            if UPSTASH_URL:
                print("SESSION STORE: Upstash persistent sessions enabled", flush=True)
            else:
                print("SESSION STORE: memory only (restarts clear sessions)", flush=True)

            await dp.start_polling(
                bot,
                allowed_updates=dp.resolve_used_update_types()
            )
            print("POLLING STOPPED (signal received)", flush=True)
            break

        except TelegramUnauthorizedError:
            print(
                "FATAL: BOT_TOKEN rad etildi. Polling to'xtatildi.",
                flush=True,
            )
            break

        except TelegramConflictError:
            print(
                "TelegramConflictError: another instance is using this bot token. "
                f"Stop the old bot instance. Retry in {delay}s...",
                flush=True,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

        except (asyncio.CancelledError, KeyboardInterrupt):
            raise

        except TelegramNetworkError as exc:
            print(
                f"Polling network error: {type(exc).__name__}. "
                f"Retry in {delay}s...",
                flush=True,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

        except Exception as exc:
            print(f"Polling error: {type(exc).__name__}: {exc}. Retry in {delay}s...",
                  flush=True)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
    except Exception as exc:  # noqa: BLE001 - last resort, keep the log readable
        print(f"FATAL STARTUP ERROR: {type(exc).__name__}: {exc}", flush=True)
        sys.exit(1)
