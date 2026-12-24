"""BOT_TOKEN bilan ishlash uchun umumiy yordamchi (main.py va secure_bot.py uchun).

Telegram tokeni `123456789:AA...` ko'rinishida bo'ladi. Ko'chirib qo'yishda
`:` belgisi ba'zan `-` yoki `_` bo'lib qoladi — bunday token bilan aiogram
ishga tushmaydi va bot "jim" qoladi. Shu modul tokenni tekshiradi, keng
tarqalgan xatoni avtomatik tuzatadi va tushunarli xabar beradi.
"""

from __future__ import annotations

import os
import re

_COLONLESS_TOKEN_RE = re.compile(r"(\d{5,})[-_]([A-Za-z0-9_-]{30,})")
_MIN_SECRET_LENGTH = 30


def normalize_bot_token(value: str) -> str:
    """Tozalaydi va `:` yo'qolgan tokenni tiklaydi (iloji bo'lsa)."""
    value = (value or "").strip().strip('"').strip("'").strip()
    if not value or ":" in value:
        return value

    match = _COLONLESS_TOKEN_RE.fullmatch(value)
    if match:
        print(
            "WARNING: BOT_TOKEN ichida ':' o'rniga '-' yoki '_' turgan. "
            "Avtomatik tuzatildi, lekin Render -> Environment dagi qiymatni "
            "ham to'g'rilang.",
            flush=True,
        )
        return f"{match.group(1)}:{match.group(2)}"
    return value


def is_valid_bot_token(token: str) -> bool:
    bot_id, sep, secret = (token or "").partition(":")
    return bool(bot_id.isdigit() and sep and len(secret) >= _MIN_SECRET_LENGTH)


def load_bot_token(env_name: str = "BOT_TOKEN") -> str:
    """Environment'dan tokenni o'qib, tekshirilgan holatda qaytaradi."""
    token = normalize_bot_token(os.environ.get(env_name, ""))
    if not token:
        raise RuntimeError(
            f"{env_name} Environment Variable topilmadi. "
            "Render -> Environment bo'limida qo'shing."
        )
    if not is_valid_bot_token(token):
        raise RuntimeError(
            f"{env_name} noto'g'ri formatda. U 123456789:AA... ko'rinishida bo'lishi "
            "kerak: ':' belgisi borligini va atrofida bo'sh joy, qo'shtirnoq yoki "
            "yangi qator yo'qligini tekshiring."
        )
    return token
