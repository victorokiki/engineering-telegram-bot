"""Handler tests with mocked Update/Context objects. Nothing connects to Telegram."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from engbot import handlers
from engbot.formatting import num


def make_update() -> MagicMock:
    update = MagicMock()
    update.effective_message.reply_text = AsyncMock()
    return update


def make_context(*args: str) -> SimpleNamespace:
    return SimpleNamespace(args=list(args))


async def call(handler, *args: str) -> str:  # type: ignore[no-untyped-def]
    update = make_update()
    await handler(update, make_context(*args))
    update.effective_message.reply_text.assert_awaited_once()
    return update.effective_message.reply_text.await_args.args[0]


# ------------------------------------------------------------- start / help


async def test_start() -> None:
    text = await call(handlers.start)
    assert "/convert" in text and "/help" in text


async def test_help_lists_every_command() -> None:
    text = await call(handlers.help_command)
    for cmd in ("/convert", "/pipe", "/heat", "/carbon"):
        assert cmd in text


async def test_unknown_command() -> None:
    assert "Unknown command" in await call(handlers.unknown_command)


async def test_no_message_does_not_crash() -> None:
    update = MagicMock()
    update.effective_message = None
    await handlers.start(update, make_context())  # nothing to reply to; must not raise


# ------------------------------------------------------------- /convert


async def test_convert_ok() -> None:
    assert await call(handlers.convert_command, "100", "psi", "kPa") == "100 psi = 689.476 kPa  (pressure)"


async def test_convert_with_to_keyword() -> None:
    assert await call(handlers.convert_command, "20", "C", "to", "F") == "20 C = 68 F  (temperature)"


async def test_convert_incompatible_units_shows_usage() -> None:
    text = await call(handlers.convert_command, "1", "bar", "kW")
    assert text.startswith("Cannot convert pressure (bar) to power (kW).")
    assert "Usage:\n/convert" in text


@pytest.mark.parametrize("args", [(), ("100",), ("abc", "psi", "kPa"), ("1,5", "bar", "kPa")])
async def test_convert_bad_arguments(args: tuple[str, ...]) -> None:
    text = await call(handlers.convert_command, *args)
    assert "Usage:\n/convert" in text


async def test_comma_number_is_refused_not_guessed() -> None:
    text = await call(handlers.convert_command, "1,000", "kW", "W")
    assert "no thousands separators" in text


# ------------------------------------------------------------- /pipe


async def test_pipe_reply_contains_hand_checked_values() -> None:
    # see tests/test_calcs.py for the hand calculation: v = 1.02 m/s, Re = 50 736, f = 0.0237, 245 Pa/m
    text = await call(handlers.pipe_command, "2", "50")
    assert "Velocity: 1.02 m/s" in text
    assert "Reynolds number: 50,736 (turbulent)" in text
    assert "Friction factor (Darcy): 0.0237 [Colebrook-White]" in text
    assert "Pressure drop: 245 Pa/m (24.5 kPa per 100 m)" in text
    assert "water at 20 °C" in text


async def test_pipe_custom_roughness() -> None:
    assert "roughness 0.15 mm" in await call(handlers.pipe_command, "2", "50", "0.15")


async def test_pipe_transitional_warning() -> None:
    assert "transitional" in await call(handlers.pipe_command, "0.0591", "25")


@pytest.mark.parametrize("args", [(), ("2",), ("2", "50", "0.045", "x"), ("-2", "50"), ("2", "zero")])
async def test_pipe_bad_arguments(args: tuple[str, ...]) -> None:
    assert "Usage:\n/pipe" in await call(handlers.pipe_command, *args)


# ------------------------------------------------------------- /heat


async def test_heat_water() -> None:
    # 1.5 L/s × 0.9982 × 4.182 × 6 = 37.57 kW
    text = await call(handlers.heat_command, "water", "1.5", "6")
    assert text.startswith("Sensible heat: 37.57 kW (37,570 W, heating/heat gain)")
    assert "cp = 4.182" in text


async def test_heat_air() -> None:
    # 500 L/s × 1.2 × 1.005 × 10 / 1000 = 6.03 kW
    text = await call(handlers.heat_command, "air", "500", "10")
    assert text.startswith("Sensible heat: 6.03 kW")
    assert "1.206 × L/s × ΔT" in text


async def test_heat_air_cooling() -> None:
    text = await call(handlers.heat_command, "AIR", "500", "-10")
    assert "-6.03 kW" in text and "cooling" in text


async def test_heat_mass_with_cp() -> None:
    # 0.5 × 4.186 × 6 = 12.558 kW
    assert (await call(handlers.heat_command, "mass", "0.5", "6", "4.186")).startswith(
        "Sensible heat: 12.56 kW"
    )


@pytest.mark.parametrize(
    "args", [(), ("steam", "1", "2"), ("water", "1"), ("air", "0", "5"), ("mass", "1", "0"), ("water", "x", "5")]
)
async def test_heat_bad_arguments(args: tuple[str, ...]) -> None:
    assert "Usage:\n/heat" in await call(handlers.heat_command, *args)


# ------------------------------------------------------------- /carbon


async def test_carbon_default_factor_cites_source() -> None:
    text = await call(handlers.carbon_command, "12000")
    assert text.startswith("12,000 kWh × 0.177 kg CO2e/kWh = 2,124 kg CO2e (2.124 t)")
    assert "GHG Conversion Factors 2025" in text
    assert "https://www.gov.uk/" in text


async def test_carbon_user_factor() -> None:
    text = await call(handlers.carbon_command, "12000", "0.38")
    assert text.startswith("12,000 kWh × 0.38 kg CO2e/kWh = 4,560 kg CO2e")
    assert "user-supplied" in text


@pytest.mark.parametrize("args", [(), ("abc",), ("100", "9"), ("1", "2", "3")])
async def test_carbon_bad_arguments(args: tuple[str, ...]) -> None:
    assert "Usage:\n/carbon" in await call(handlers.carbon_command, *args)


# ------------------------------------------------------------- robustness


async def test_unexpected_error_gives_generic_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: object) -> None:
        raise RuntimeError("bug")

    monkeypatch.setattr(handlers.calcs, "carbon_kg", boom)
    assert "something went wrong" in await call(handlers.carbon_command, "100")


@pytest.mark.parametrize(
    "value,expected",
    [(0, "0"), (245.3935, "245.4"), (50736.4, "50,736"), (0.0236944, "0.02369"), (2124.0, "2,124"), (-6.03, "-6.03")],
)
def test_num_formatting(value: float, expected: str) -> None:
    assert num(value) == expected
