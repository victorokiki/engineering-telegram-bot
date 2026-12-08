"""Application wiring. Building the Application makes no network calls; the
token used here is a dummy string, not a real bot token."""

from __future__ import annotations

import pytest
from telegram.ext import CommandHandler, MessageHandler

from engbot import bot

DUMMY_TOKEN = "123456:TEST-not-a-real-token"


def test_build_application_registers_all_commands() -> None:
    app = bot.build_application(DUMMY_TOKEN)
    handlers = app.handlers[0]
    commands = {cmd for h in handlers if isinstance(h, CommandHandler) for cmd in h.commands}
    assert commands == {"start", "help", "convert", "pipe", "heat", "carbon"}
    # catch-all for unknown commands is registered last
    assert isinstance(handlers[-1], MessageHandler)


def test_token_only_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(bot.TOKEN_ENV, f"  {DUMMY_TOKEN}  ")
    assert bot.get_token() == DUMMY_TOKEN
    monkeypatch.setenv(bot.TOKEN_ENV, "   ")
    assert bot.get_token() is None
    monkeypatch.delenv(bot.TOKEN_ENV)
    assert bot.get_token() is None


def test_main_without_token_exits_with_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(bot.TOKEN_ENV, raising=False)
    called = []
    monkeypatch.setattr(bot, "build_application", lambda token: called.append(token))
    assert bot.main() == 1
    assert called == []  # never tried to start
    assert "TELEGRAM_BOT_TOKEN is not set" in capsys.readouterr().err


def test_main_with_token_starts_polling(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(bot.TOKEN_ENV, DUMMY_TOKEN)
    started = []

    class FakeApp:
        def run_polling(self, **kwargs: object) -> None:
            started.append(kwargs)

    monkeypatch.setattr(bot, "build_application", lambda token: FakeApp())
    assert bot.main() == 0
    assert len(started) == 1


def test_menu_descriptions_fit_telegram_limits() -> None:
    for name, desc, _ in bot.COMMANDS:
        assert 1 <= len(name) <= 32 and name.islower()
        assert 1 <= len(desc) <= 256
