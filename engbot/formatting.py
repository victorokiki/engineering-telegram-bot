"""Turn calculation results into plain-text replies (no Telegram imports)."""

from __future__ import annotations

from engbot.calcs import (
    AIR_CP,
    AIR_DENSITY,
    WATER_20C_CP,
    WATER_20C_DENSITY,
    WATER_20C_VISCOSITY,
    CarbonResult,
    Conversion,
    PipeResult,
)


def num(value: float, sig: int = 4) -> str:
    """Format with ``sig`` significant figures (whole numbers are never rounded
    off, so 50736.4 -> "50,736"), thousands separators, and no scientific
    notation for everyday magnitudes."""
    if value == 0:
        return "0"
    if abs(value) >= 1e9 or abs(value) < 1e-4:
        return f"{value:.{sig}g}"
    digits = max(sig - 1 - int(f"{abs(value):e}".split("e")[1]), 0)
    text = f"{value:,.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_conversion(c: Conversion) -> str:
    return f"{num(c.value, 6)} {c.from_unit} = {num(c.result, 6)} {c.to_unit}  ({c.quantity})"


def format_pipe(r: PipeResult) -> str:
    lines = [
        f"Pipe: {num(r.flow_l_s)} L/s in {num(r.diameter_mm)} mm ID, roughness {num(r.roughness_mm)} mm",
        f"Velocity: {num(r.velocity_m_s, 3)} m/s",
        f"Reynolds number: {num(r.reynolds, 3)} ({r.regime})",
        f"Friction factor (Darcy): {r.friction_factor:.4f} [{r.friction_method}]",
        f"Pressure drop: {num(r.pressure_drop_pa_per_m, 3)} Pa/m "
        f"({num(r.pressure_drop_pa_per_m * 100 / 1000, 3)} kPa per 100 m)",
        f"Head loss: {num(r.head_loss_m_per_100m, 3)} m per 100 m",
        "",
        f"Assumptions: water at 20 °C (rho = {WATER_20C_DENSITY} kg/m³, "
        f"mu = {WATER_20C_VISCOSITY * 1000:.3f} mPa·s), full circular pipe, straight run only "
        "(no fittings), Darcy-Weisbach.",
    ]
    if r.regime == "transitional":
        lines.append("Warning: 2300 < Re < 4000 is transitional flow; the friction factor is uncertain.")
    return "\n".join(lines)


def format_heat(kind: str, flow: float, delta_t: float, q_kw: float, cp: float | None = None) -> str:
    sign = "heating/heat gain" if q_kw > 0 else "cooling/heat removal"
    if kind == "water":
        basis = f"{num(flow)} L/s water, ΔT {num(delta_t)} K"
        assumption = f"water at 20 °C: rho = {WATER_20C_DENSITY} kg/m³, cp = {WATER_20C_CP} kJ/(kg·K)"
    elif kind == "air":
        basis = f"{num(flow)} L/s air, ΔT {num(delta_t)} K"
        assumption = (
            f"air at about 20 °C, sea level: rho = {AIR_DENSITY} kg/m³, cp = {AIR_CP} kJ/(kg·K) "
            "(Q[W] ≈ 1.206 × L/s × ΔT)"
        )
    else:
        basis = f"{num(flow)} kg/s, ΔT {num(delta_t)} K"
        assumption = f"cp = {cp} kJ/(kg·K)"
    return (
        f"Sensible heat: {num(q_kw)} kW ({num(q_kw * 1000)} W, {sign})\n"
        f"Basis: {basis}, Q = m·cp·ΔT\n"
        f"Assumptions: {assumption}."
    )


def format_carbon(r: CarbonResult) -> str:
    return (
        f"{num(r.kwh, 6)} kWh × {r.factor_kg_per_kwh:g} kg CO2e/kWh = "
        f"{num(r.kg_co2e)} kg CO2e ({num(r.tonnes_co2e)} t)\n"
        f"Factor source: {r.source}\n"
        "Grid factors vary a lot by country and year; pass your own as the second value."
    )
