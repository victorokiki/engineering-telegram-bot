"""Pure engineering calculations. No Telegram code here.

All functions take and return SI-ish engineering units stated in their names and
raise :class:`CalcError` (a ``ValueError``) for invalid input.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import pint


class CalcError(ValueError):
    """Invalid input for a calculation; the message is safe to show to users."""


def _require_positive(name: str, value: float) -> None:
    if not math.isfinite(value) or value <= 0:
        raise CalcError(f"{name} must be a positive number (got {value}).")


# =====================================================================
# Unit conversion
# =====================================================================

# Reference unit -> friendly quantity name. Units of any other dimension are refused.
QUANTITY_REFERENCE_UNITS: dict[str, str] = {
    "pascal": "pressure",
    "meter**3/second": "volumetric flow",
    "kilogram/second": "mass flow",
    "watt": "power",
    "joule": "energy",
    "kelvin": "temperature",
    "meter": "length",
}

# Common shorthand that pint would misread or not know. Keys are lower-case;
# e.g. pint reads "cfm" as centi-femto-metre and "C" as coulomb.
UNIT_ALIASES: dict[str, str] = {
    "c": "degC", "°c": "degC", "degc": "degC", "celsius": "degC",
    "f": "degF", "°f": "degF", "degf": "degF", "fahrenheit": "degF",
    "k": "kelvin", "kelvin": "kelvin", "r": "degR", "rankine": "degR",
    "l/s": "liter/second", "lps": "liter/second", "l/min": "liter/minute",
    "m3/s": "meter**3/second", "m³/s": "meter**3/second",
    "m3/h": "meter**3/hour", "m³/h": "meter**3/hour", "m3/hr": "meter**3/hour",
    "gpm": "gallon/minute", "usgpm": "gallon/minute", "cfm": "foot**3/minute",
    "kg/s": "kilogram/second", "kg/h": "kilogram/hour", "kg/hr": "kilogram/hour",
    "btu/h": "Btu/hour", "btu/hr": "Btu/hour", "btuh": "Btu/hour", "mbh": "kiloBtu/hour",
    "tr": "refrigeration_ton", "ton": "refrigeration_ton", "rt": "refrigeration_ton",
    "inwg": "inH2O", "inwc": "inH2O", "in.wg": "inH2O", "inh2o": "inH2O",
    "mmh2o": "mmH2O", "mwc": "meter_H2O", "mh2o": "meter_H2O",
    "kwh": "kilowatt_hour", "mwh": "megawatt_hour", "gwh": "gigawatt_hour",
    "btu": "Btu", "mmbtu": "megaBtu", "therm": "therm", "therms": "therm",
    "in": "inch", "inches": "inch", "\"": "inch", "ft": "foot", "feet": "foot", "'": "foot",
}


@lru_cache(maxsize=1)
def _ureg() -> pint.UnitRegistry:
    return pint.UnitRegistry()


@lru_cache(maxsize=1)
def _allowed_dimensions() -> dict[object, str]:
    ureg = _ureg()
    return {ureg.Unit(ref).dimensionality: name for ref, name in QUANTITY_REFERENCE_UNITS.items()}


def _quantity_name(unit: pint.Unit) -> str:
    return _allowed_dimensions()[unit.dimensionality]


def _resolve_unit(text: str) -> pint.Unit:
    raw = text.strip()
    if not raw:
        raise CalcError("Missing unit.")
    name = UNIT_ALIASES.get(raw.lower(), raw)
    try:
        unit = _ureg().Unit(name)
    except (pint.UndefinedUnitError, pint.DefinitionSyntaxError, AttributeError, ValueError, TypeError) as exc:
        raise CalcError(f"Unknown unit '{raw}'.") from exc
    if unit.dimensionality not in _allowed_dimensions():
        raise CalcError(
            f"'{raw}' is not a supported unit. Supported quantities: "
            + ", ".join(QUANTITY_REFERENCE_UNITS.values())
            + "."
        )
    return unit


@dataclass(frozen=True)
class Conversion:
    value: float
    from_unit: str
    result: float
    to_unit: str
    quantity: str  # e.g. "pressure"


def convert(value: float, from_unit: str, to_unit: str) -> Conversion:
    """Convert ``value`` between units of pressure, flow, power, energy,
    temperature or length. Temperatures are absolute (20 C -> 68 F)."""
    if not math.isfinite(value):
        raise CalcError("Value must be a finite number.")
    src, dst = _resolve_unit(from_unit), _resolve_unit(to_unit)
    if src.dimensionality != dst.dimensionality:
        raise CalcError(
            f"Cannot convert {_quantity_name(src)} ({from_unit}) to {_quantity_name(dst)} ({to_unit})."
        )
    result = _ureg().Quantity(value, src).to(dst).magnitude
    return Conversion(value, from_unit, float(result), to_unit, _quantity_name(src))


# =====================================================================
# Pipe flow (water)
# =====================================================================

WATER_20C_DENSITY = 998.2  # kg/m3, water at 20 C (standard property tables)
WATER_20C_VISCOSITY = 1.002e-3  # Pa.s (dynamic), water at 20 C
WATER_20C_CP = 4.182  # kJ/(kg.K), water at 20 C
DEFAULT_ROUGHNESS_MM = 0.045  # commercial steel, a common Moody-chart value
GRAVITY = 9.80665  # m/s2

LAMINAR_LIMIT = 2300.0
TURBULENT_LIMIT = 4000.0


def swamee_jain(reynolds: float, rel_roughness: float) -> float:
    """Explicit Darcy friction factor (Swamee & Jain, 1976).
    Valid roughly for 5e3 <= Re <= 1e8 and 1e-6 <= e/D <= 1e-2."""
    return 0.25 / math.log10(rel_roughness / 3.7 + 5.74 / reynolds**0.9) ** 2


def colebrook(reynolds: float, rel_roughness: float, tol: float = 1e-10, max_iter: int = 100) -> float:
    """Darcy friction factor from the Colebrook-White equation,
        1/sqrt(f) = -2 log10( (e/D)/3.7 + 2.51 / (Re sqrt(f)) ),
    solved by fixed-point iteration on x = 1/sqrt(f), starting from Swamee-Jain."""
    x = 1.0 / math.sqrt(swamee_jain(reynolds, rel_roughness))
    for _ in range(max_iter):
        x_new = -2.0 * math.log10(rel_roughness / 3.7 + 2.51 * x / reynolds)
        if abs(x_new - x) < tol:
            return 1.0 / x_new**2
        x = x_new
    raise CalcError("Colebrook iteration did not converge.")  # pragma: no cover


@dataclass(frozen=True)
class PipeResult:
    flow_l_s: float
    diameter_mm: float
    roughness_mm: float
    velocity_m_s: float
    reynolds: float
    regime: str  # "laminar" | "transitional" | "turbulent"
    friction_factor: float
    friction_method: str
    pressure_drop_pa_per_m: float
    head_loss_m_per_100m: float


def pipe_flow(flow_l_s: float, diameter_mm: float, roughness_mm: float = DEFAULT_ROUGHNESS_MM) -> PipeResult:
    """Velocity, Reynolds number, Darcy friction factor and Darcy-Weisbach
    pressure drop per metre for water at 20 C in a full circular pipe.

    Laminar (Re < 2300): f = 64/Re. Otherwise Colebrook-White (the 2300-4000
    band is flagged as transitional, where any single f value is uncertain).
    """
    _require_positive("Flow", flow_l_s)
    _require_positive("Diameter", diameter_mm)
    if not math.isfinite(roughness_mm) or roughness_mm < 0:
        raise CalcError("Roughness must be zero or a positive number of mm.")
    if diameter_mm > 5000:
        raise CalcError("Diameter looks too large; give the internal diameter in mm.")
    if roughness_mm >= diameter_mm / 10:
        raise CalcError("Roughness must be much smaller than the diameter (both in mm).")

    d = diameter_mm / 1000.0
    q = flow_l_s / 1000.0
    area = math.pi * d**2 / 4.0
    v = q / area
    re = WATER_20C_DENSITY * v * d / WATER_20C_VISCOSITY
    rel = roughness_mm / diameter_mm

    if re < LAMINAR_LIMIT:
        f, method, regime = 64.0 / re, "laminar, f = 64/Re", "laminar"
    else:
        f, method = colebrook(re, rel), "Colebrook-White"
        regime = "transitional" if re < TURBULENT_LIMIT else "turbulent"

    dp_per_m = f / d * WATER_20C_DENSITY * v**2 / 2.0
    head_100m = dp_per_m / (WATER_20C_DENSITY * GRAVITY) * 100.0
    return PipeResult(flow_l_s, diameter_mm, roughness_mm, v, re, regime, f, method, dp_per_m, head_100m)


# =====================================================================
# Heat
# =====================================================================

AIR_DENSITY = 1.2  # kg/m3, air at about 20 C and sea-level pressure
AIR_CP = 1.005  # kJ/(kg.K)


def sensible_heat_kw(mass_flow_kg_s: float, delta_t_k: float, cp_kj_kg_k: float = WATER_20C_CP) -> float:
    """Q = m * cp * dT, in kW. dT may be negative (cooling); Q keeps its sign."""
    _require_positive("Mass flow", mass_flow_kg_s)
    _require_positive("cp", cp_kj_kg_k)
    if not math.isfinite(delta_t_k) or delta_t_k == 0:
        raise CalcError("Temperature difference must be a non-zero number.")
    return mass_flow_kg_s * cp_kj_kg_k * delta_t_k


def water_heat_kw(flow_l_s: float, delta_t_k: float) -> float:
    """Sensible heat for water at 20 C from a volume flow in L/s."""
    _require_positive("Flow", flow_l_s)
    mass_flow = flow_l_s / 1000.0 * WATER_20C_DENSITY
    return sensible_heat_kw(mass_flow, delta_t_k, WATER_20C_CP)


def air_heat_kw(flow_l_s: float, delta_t_k: float) -> float:
    """Air-side sensible heat: Q[kW] = rho * V * cp * dT with rho = 1.2 kg/m3 and
    cp = 1.005 kJ/(kg.K), i.e. Q[W] ~= 1.206 * L/s * dT."""
    _require_positive("Air flow", flow_l_s)
    mass_flow = flow_l_s / 1000.0 * AIR_DENSITY
    return sensible_heat_kw(mass_flow, delta_t_k, AIR_CP)


# =====================================================================
# Carbon
# =====================================================================

# Government of B.C., "Electricity emission intensity factors for grid-connected
# entities": 2025 factor for the B.C. Integrated Grid, 22.8 tCO2e/GWh
# (= 0.0228 kg CO2e/kWh), page last updated 26 May 2026, read 8 December 2026:
# https://www2.gov.bc.ca/gov/content/environment/climate-change/data/electricity
# The Fort Nelson Grid (531.4 tCO2e/GWh for 2025) is not covered by this default.
DEFAULT_GRID_FACTOR = 0.0228
DEFAULT_GRID_FACTOR_SOURCE = (
    "Government of B.C., 2025 electricity emission intensity factor, B.C. Integrated Grid, "
    "22.8 tCO2e/GWh (0.0228 kg CO2e/kWh) - "
    "https://www2.gov.bc.ca/gov/content/environment/climate-change/data/electricity"
)


@dataclass(frozen=True)
class CarbonResult:
    kwh: float
    factor_kg_per_kwh: float
    kg_co2e: float
    source: str

    @property
    def tonnes_co2e(self) -> float:
        return self.kg_co2e / 1000.0


def carbon_kg(kwh: float, factor_kg_per_kwh: float | None = None) -> CarbonResult:
    """kg CO2e = kWh * grid factor. Without a factor, the documented B.C. 2025
    default is used and its source is returned with the result."""
    _require_positive("Energy", kwh)
    if factor_kg_per_kwh is None:
        factor, source = DEFAULT_GRID_FACTOR, DEFAULT_GRID_FACTOR_SOURCE
    else:
        if not math.isfinite(factor_kg_per_kwh) or factor_kg_per_kwh < 0:
            raise CalcError("Grid factor must be zero or a positive number of kg CO2e/kWh.")
        if factor_kg_per_kwh > 2.0:
            raise CalcError("Grid factor looks too high; give it in kg CO2e per kWh (e.g. 0.4).")
        factor, source = factor_kg_per_kwh, "user-supplied factor"
    return CarbonResult(kwh, factor, kwh * factor, source)
