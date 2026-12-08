"""Entry point: build the Telegram application and start long polling.

The bot token is read only from the ``TELEGRAM_BOT_TOKEN`` environment variable.
"""

from __future__ import annotations

import logging
import os
import sys

from telegram import BotCommand, Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from engbot import handlers

TOKEN_ENV = "TELEGRAM_BOT_TOKEN"

COMMANDS: list[tuple[str, str, object]] = [
    ("start", "Introduction", handlers.start),
    ("help", "Usage and examples", handlers.help_command),
    ("convert", "Convert units: /convert 100 psi kPa", handlers.convert_command),
    ("pipe", "Water pipe velocity and pressure drop", handlers.pipe_command),
    ("heat", "Sensible heat (water, air or mass flow)", handlers.heat_command),
    ("carbon", "kg CO2e from kWh", handlers.carbon_command),
]


async def _set_menu(app: Application) -> None:
    await app.bot.set_my_commands([BotCommand(name, desc) for name, desc, _ in COMMANDS])


def build_application(token: str) -> Application:
    """Create the application and register handlers. Makes no network calls."""
    app = Application.builder().token(token).post_init(_set_menu).build()
    for name, _, callback in COMMANDS:
        app.add_handler(CommandHandler(name, callback))  # type: ignore[arg-type]
    app.add_handler(MessageHandler(filters.COMMAND, handlers.unknown_command))
    return app


def get_token() -> str | None:
    token = os.environ.get(TOKEN_ENV, "").strip()
    return token or None


def main() -> int:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # do not log request URLs (they contain the token)
    token = get_token()
    if token is None:
        print(
            f"{TOKEN_ENV} is not set. Get a token from @BotFather (see README) and set it, e.g.\n"
            f'  PowerShell:  $env:{TOKEN_ENV} = "<your token>"',
            file=sys.stderr,
        )
        return 1
    build_application(token).run_polling(allowed_updates=Update.ALL_TYPES)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
