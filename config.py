"""Load local configuration without keeping credentials in source control."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    bot_token: str
    bank_id: str
    bank_account: str
    account_name: str
    admin_id: int
    sepay_token: str
    admin_username: str
    admin_password: str
    shop_name: str
    host: str
    port: int


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    if environ is None:
        load_dotenv(PROJECT_ROOT / ".env")
        environ = os.environ

    required = (
        "BOT_TOKEN",
        "BANK_ID",
        "BANK_ACCOUNT",
        "ACCOUNT_NAME",
        "ADMIN_ID",
        "SEPAY_TOKEN",
        "ADMIN_PASSWORD",
    )
    missing = [key for key in required if not environ.get(key, "").strip()]
    if missing:
        raise ValueError("Missing required configuration: " + ", ".join(missing))

    try:
        admin_id = int(environ["ADMIN_ID"])
        port = int(environ.get("PORT", "8080"))
    except ValueError as exc:
        raise ValueError("ADMIN_ID and PORT must be integers") from exc
    if admin_id <= 0:
        raise ValueError("ADMIN_ID must be a positive Telegram user ID")
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535")
    if len(environ["ADMIN_PASSWORD"]) < 16:
        raise ValueError("ADMIN_PASSWORD must contain at least 16 characters")

    return Settings(
        bot_token=environ["BOT_TOKEN"].strip(),
        bank_id=environ["BANK_ID"].strip(),
        bank_account=environ["BANK_ACCOUNT"].strip(),
        account_name=environ["ACCOUNT_NAME"].strip(),
        admin_id=admin_id,
        sepay_token=environ["SEPAY_TOKEN"].strip(),
        admin_username=environ.get("ADMIN_USERNAME", "admin").strip() or "admin",
        admin_password=environ["ADMIN_PASSWORD"],
        shop_name=environ.get("SHOP_NAME", "BotBanHang").strip() or "BotBanHang",
        host=environ.get("HOST", "127.0.0.1"),
        port=port,
    )
