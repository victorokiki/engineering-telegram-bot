# Engineering Telegram Bot

A Telegram bot with quick calculators for mechanical and energy engineers, built with
[python-telegram-bot](https://python-telegram-bot.org/) v22 and [pint](https://pint.readthedocs.io/).

| Command | What it does |
| --- | --- |
| `/start`, `/help` | Introduction, usage and examples |
| `/convert <value> <from> <to>` | Units of pressure, flow (volume and mass), power, energy, temperature, length |
| `/pipe <L/s> <ID mm> [roughness mm]` | Water velocity, Reynolds number, Darcy friction factor (Colebrook-White) and Darcy-Weisbach pressure drop per metre |
| `/heat water\|air <L/s> <ΔT K>` or `/heat mass <kg/s> <ΔT K> [cp]` | Sensible heat Q = m·cp·ΔT |
| `/carbon <kWh> [kg CO2e/kWh]` | Emissions from electricity use, with a cited default grid factor |

All calculation logic lives in a pure module (`engbot/calcs.py`) with no Telegram imports. The handlers in `engbot/handlers.py` only parse arguments, call it, and reply.

## Example replies (real output)

Produced offline by `python scripts/demo_replies.py`, which runs the same parsing and formatting code as the handlers (no Telegram connection):

```text
> /convert 100 psi kPa
100 psi = 689.476 kPa  (pressure)

> /convert 1000 cfm L/s
1,000 cfm = 471.947 L/s  (volumetric flow)

> /convert 20 C to F
20 C = 68 F  (temperature)

> /convert 1 TR kW
1 TR = 3.51685 kW  (power)

> /pipe 2 50
Pipe: 2 L/s in 50 mm ID, roughness 0.045 mm
Velocity: 1.02 m/s
Reynolds number: 50,736 (turbulent)
Friction factor (Darcy): 0.0237 [Colebrook-White]
Pressure drop: 245 Pa/m (24.5 kPa per 100 m)
Head loss: 2.51 m per 100 m

Assumptions: water at 20 °C (rho = 998.2 kg/m³, mu = 1.002 mPa·s), full circular pipe, straight run only (no fittings), Darcy-Weisbach.

> /heat water 1.5 6
Sensible heat: 37.57 kW (37,570 W, heating/heat gain)
Basis: 1.5 L/s water, ΔT 6 K, Q = m·cp·ΔT
Assumptions: water at 20 °C: rho = 998.2 kg/m³, cp = 4.182 kJ/(kg·K).

> /heat air 500 10
Sensible heat: 6.03 kW (6,030 W, heating/heat gain)
Basis: 500 L/s air, ΔT 10 K, Q = m·cp·ΔT
Assumptions: air at about 20 °C, sea level: rho = 1.2 kg/m³, cp = 1.005 kJ/(kg·K) (Q[W] ≈ 1.206 × L/s × ΔT).

> /carbon 12000
12,000 kWh × 0.0228 kg CO2e/kWh = 273.6 kg CO2e (0.2736 t)
Factor source: Government of B.C., 2025 electricity emission intensity factor, B.C. Integrated Grid, 22.8 tCO2e/GWh (0.0228 kg CO2e/kWh) - https://www2.gov.bc.ca/gov/content/environment/climate-change/data/electricity
Grid factors vary a lot by country and year; pass your own as the second value.

> /carbon 12000 0.38
12,000 kWh × 0.38 kg CO2e/kWh = 4,560 kg CO2e (4.56 t)
Factor source: user-supplied factor
Grid factors vary a lot by country and year; pass your own as the second value.

> /convert 1 bar kW
Cannot convert pressure (bar) to power (kW).

Usage:
/convert <value> <from> <to>
  e.g. /convert 100 psi kPa   /convert 20 C to F   /convert 1000 cfm L/s
```

The bot has **not** been run against Telegram yet: there is no bot token. The handlers are tested with mocked `Update`/`Context` objects.

## Assumptions and methods

**`/pipe`**: water at 20 °C, ρ = 998.2 kg/m³, μ = 1.002 mPa·s (standard property-table values). Full circular pipe, straight run, no fittings. Default absolute roughness 0.045 mm (commercial steel); pass a third value for other materials (for example about 0.0015 mm for drawn copper or plastic, 0.15 mm for galvanised steel).
- v = Q / (π D²/4), Re = ρ v D / μ
- Re < 2300: laminar, f = 64/Re. Otherwise Colebrook-White, 1/√f = −2 log10(ε/(3.7D) + 2.51/(Re √f)), solved iteratively from a Swamee-Jain starting value. 2300 < Re < 4000 is flagged as transitional, where no single f is reliable.
- Δp/L = f · (1/D) · ρ v²/2 (Darcy-Weisbach)

**`/heat`**: Q = m·cp·ΔT. Water: ρ = 998.2 kg/m³, cp = 4.182 kJ/(kg·K) at 20 °C. Air: ρ = 1.2 kg/m³, cp = 1.005 kJ/(kg·K), so Q[W] ≈ 1.206 × L/s × ΔT. `mass` uses water cp unless you give one. A negative ΔT gives a negative Q (cooling).

**`/carbon`**: kg CO2e = kWh × factor. Default factor **0.0228 kg CO2e/kWh**: the Government of B.C.'s 2025 electricity emission intensity factor for the B.C. Integrated Grid, 22.8 tCO2e/GWh ([Electricity emission intensity factors for grid-connected entities](https://www2.gov.bc.ca/gov/content/environment/climate-change/data/electricity), page last updated 26 May 2026). It does not apply to the Fort Nelson Grid (531.4 tCO2e/GWh for 2025). Grid intensity differs widely between places and years, so for anywhere else, or for another reporting year, pass your own factor: `/carbon 12000 0.38`.

**`/convert`**: pint with an alias table for engineering shorthand (`C`, `F`, `cfm`, `gpm`, `L/s`, `m3/h`, `TR`, `BTU/h`, `MBH`, `inwg`, `mmH2O`, `kWh`, `therm`, ...). Without the aliases pint would read `cfm` as centi-femto-metres and `C` as coulombs. Temperatures are absolute (20 C → 68 F), not differences. Units outside the six supported quantities are refused. Numbers must use a dot for decimals; `1,000` is refused rather than guessed.

## Setup (Windows, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

### Get a bot token (you do this, once)

1. In Telegram, open a chat with **@BotFather** (check for the blue verified tick).
2. Send `/newbot`, choose a display name, then a username ending in `bot`.
3. BotFather replies with a token like `123456789:AA...`. Treat it like a password: anyone holding it controls the bot.
4. Optional: send `/setcommands` to BotFather to fill the command menu. The bot also sets its menu at start-up.
5. If the token ever leaks, send `/revoke` to BotFather for a new one.

### Run

The token is read **only** from the `TELEGRAM_BOT_TOKEN` environment variable:

```powershell
$env:TELEGRAM_BOT_TOKEN = "<your token>"   # current PowerShell session only
.venv\Scripts\python -m engbot             # or: .venv\Scripts\engbot
```

`.env.example` shows the variable name. If you keep the token in a `.env` file, load it with your own tooling. The bot does not read `.env` files itself, and `.gitignore` excludes `.env`.

Without the variable, the bot exits with code 1 and prints:

```text
TELEGRAM_BOT_TOKEN is not set. Get a token from @BotFather (see README) and set it, e.g.
  PowerShell:  $env:TELEGRAM_BOT_TOKEN = "<your token>"
```

The bot uses long polling, so it needs no public URL. Stop it with Ctrl+C.

## Tests

```text
$ .venv\Scripts\python -m pytest
........................................................................ [ 64%]
.......................................                                  [100%]
111 passed in 0.83s
```

- `tests/test_calcs.py`: every conversion checked against its definition; pipe velocity, Reynolds number, Swamee-Jain and Colebrook friction factors and pressure drop checked against a **hand calculation written out in the test file** (2 L/s in a 50 mm pipe: v = 1.0186 m/s, Re = 50,736, f = 0.02369, Δp = 245.4 Pa/m), a laminar case cross-checked with Hagen-Poiseuille, a smooth-pipe check against Blasius, the transitional flag, heat and carbon hand values, and input validation.
- `tests/test_handlers.py`: each command handler called with mocked `Update`/`Context` (`AsyncMock` for `reply_text`), covering success replies, bad input, usage messages and the generic error reply.
- `tests/test_bot.py`: handler registration with a dummy token (no network), token read from the environment only, and `main()` with and without a token (polling is replaced by a fake).

## Project layout

```text
engbot/calcs.py        pure calculations (pint, pipe flow, heat, carbon)
engbot/formatting.py   result -> reply text
engbot/handlers.py     Telegram handlers + argument parsing
engbot/bot.py          Application wiring and entry point
scripts/demo_replies.py  offline example replies
```

## Limitations

- Results are quick estimates for checking and early design, not a substitute for a full design calculation.
- `/pipe` covers water at 20 °C only (no glycol or temperature correction) and straight pipe only (no fittings or minor losses).
- The default carbon factor is B.C.-specific (Integrated Grid, 2025). B.C. publishes a new factor each year; update `DEFAULT_GRID_FACTOR` in `engbot/calcs.py` when it does.

## Licence

Code: MIT, see [LICENSE](LICENSE).
