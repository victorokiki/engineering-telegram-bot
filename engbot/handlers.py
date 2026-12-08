"""Telegram command handlers. Thin wrappers: parse arguments, call
:mod:`engbot.calcs`, format with :mod:`engbot.formatting`, reply."""

from __future__ import annotations

import logging
import math
from collections.abc import Sequence

from telegram import Update
from telegram.ext import ContextTypes

from engbot import calcs
from engbot.formatting import format_carbon, format_conversion, format_heat, format_pipe

log = logging.getLogger(__name__)

USAGE = {
    "convert": "/convert <value> <from> <to>\n  e.g. /convert 100 psi kPa   /convert 20 C to F   /convert 1000 cfm L/s",
    "pipe": "/pipe <flow L/s> <internal diameter mm> [roughness mm, default 0.045]\n  e.g. /pipe 2 50",
    "heat": (
        "/heat water <L/s> <ΔT K>\n/heat air <L/s> <ΔT K>\n/heat mass <kg/s> <ΔT K> [cp kJ/kg·K]\n"
        "  e.g. /heat water 1.5 6   /heat air 500 10"
    ),
    "carbon": "/carbon <kWh> [grid factor kg CO2e/kWh]\n  e.g. /carbon 12000   /carbon 12000 0.38",
}

START_TEXT = (
    "Engineering calculator bot for mechanical and energy engineers.\n"
    "Commands: /convert, /pipe, /heat, /carbon. Send /help for usage and examples.\n"
    "Results are quick estimates. Check them before using them in a design."
)

HELP_TEXT = "Usage:\n\n" + "\n\n".join(USAGE.values()) + (
    "\n\nUnits for /convert: pressure (Pa, kPa, bar, psi, inwg, mmH2O), flow (L/s, m3/h, gpm, cfm, kg/s), "
    "power (W, kW, hp, BTU/h, TR), energy (J, kWh, MJ, BTU, therm), temperature (C, F, K), "
    "length (mm, m, in, ft)."
)


class UsageError(ValueError):
    pass


def _number(text: str, name: str) -> float:
    if "," in text:
        # "1,000" could mean one thousand or one; refuse rather than guess.
        raise UsageError(f"'{text}': use a dot for decimals and no thousands separators.")
    try:
        value = float(text)
    except ValueError:
        raise UsageError(f"'{text}' is not a number ({name}).") from None
    if not math.isfinite(value):
        raise UsageError(f"'{text}' is not a finite number ({name}).")
    return value


async def _reply(update: Update, text: str) -> None:
    message = update.effective_message
    if message is not None:
        await message.reply_text(text)


async def _run(update: Update, command: str, args: Sequence[str] | None, compute) -> None:  # type: ignore[no-untyped-def]
    """Run ``compute(args)`` and reply with its text, or with a friendly error plus usage."""
    try:
        text = compute(list(args or []))
    except (UsageError, calcs.CalcError) as exc:
        text = f"{exc}\n\nUsage:\n{USAGE[command]}"
    except Exception:  # never let one bad input crash the bot silently
        log.exception("Unexpected error in /%s", command)
        text = "Sorry, something went wrong with that calculation."
    await _reply(update, text)


# ------------------------------------------------------------- pure parsers


def compute_convert(args: list[str]) -> str:
    parts = [a for a in args if a.lower() != "to"]
    if len(parts) != 3:
        raise UsageError("Give a value, a from-unit and a to-unit.")
    return format_conversion(calcs.convert(_number(parts[0], "value"), parts[1], parts[2]))


def compute_pipe(args: list[str]) -> str:
    if len(args) not in (2, 3):
        raise UsageError("Give the flow in L/s and the internal diameter in mm.")
    flow = _number(args[0], "flow")
    diameter = _number(args[1], "diameter")
    roughness = _number(args[2], "roughness") if len(args) == 3 else calcs.DEFAULT_ROUGHNESS_MM
    return format_pipe(calcs.pipe_flow(flow, diameter, roughness))


def compute_heat(args: list[str]) -> str:
    if not args:
        raise UsageError("Choose water, air or mass.")
    kind, rest = args[0].lower(), args[1:]
    if kind in ("water", "air"):
        if len(rest) != 2:
            raise UsageError(f"/heat {kind} needs a flow in L/s and a ΔT in K.")
        flow, dt = _number(rest[0], "flow"), _number(rest[1], "ΔT")
        q = calcs.water_heat_kw(flow, dt) if kind == "water" else calcs.air_heat_kw(flow, dt)
        return format_heat(kind, flow, dt, q)
    if kind in ("mass", "m"):
        if len(rest) not in (2, 3):
            raise UsageError("/heat mass needs a mass flow in kg/s, a ΔT in K and optionally cp.")
        flow, dt = _number(rest[0], "mass flow"), _number(rest[1], "ΔT")
        cp = _number(rest[2], "cp") if len(rest) == 3 else calcs.WATER_20C_CP
        return format_heat("mass", flow, dt, calcs.sensible_heat_kw(flow, dt, cp), cp)
    raise UsageError(f"Unknown /heat type '{args[0]}'; use water, air or mass.")


def compute_carbon(args: list[str]) -> str:
    if len(args) not in (1, 2):
        raise UsageError("Give the energy in kWh and optionally a grid factor.")
    kwh = _number(args[0], "kWh")
    factor = _number(args[1], "grid factor") if len(args) == 2 else None
    return format_carbon(calcs.carbon_kg(kwh, factor))


# ------------------------------------------------------------- handlers


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, START_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, HELP_TEXT)


async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _run(update, "convert", context.args, compute_convert)


async def pipe_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _run(update, "pipe", context.args, compute_pipe)


async def heat_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _run(update, "heat", context.args, compute_heat)


async def carbon_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _run(update, "carbon", context.args, compute_carbon)


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(update, "Unknown command. Send /help to see what I can do.")
