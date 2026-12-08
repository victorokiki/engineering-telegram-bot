"""Print the bot's replies for a few example commands, offline.

Runs the same parsing and formatting code the Telegram handlers use, without
any network access:  python scripts/demo_replies.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engbot.handlers import (  # noqa: E402
    USAGE,
    UsageError,
    compute_carbon,
    compute_convert,
    compute_heat,
    compute_pipe,
)
from engbot.calcs import CalcError  # noqa: E402

EXAMPLES = [
    ("convert", compute_convert, "100 psi kPa"),
    ("convert", compute_convert, "1000 cfm L/s"),
    ("convert", compute_convert, "20 C to F"),
    ("convert", compute_convert, "1 TR kW"),
    ("pipe", compute_pipe, "2 50"),
    ("heat", compute_heat, "water 1.5 6"),
    ("heat", compute_heat, "air 500 10"),
    ("carbon", compute_carbon, "12000"),
    ("carbon", compute_carbon, "12000 0.38"),
    ("convert", compute_convert, "1 bar kW"),
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    for command, compute, args in EXAMPLES:
        try:
            reply = compute(args.split())
        except (UsageError, CalcError) as exc:
            reply = f"{exc}\n\nUsage:\n{USAGE[command]}"
        print(f"> /{command} {args}\n{reply}\n")


if __name__ == "__main__":
    main()
