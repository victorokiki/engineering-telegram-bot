"""Calculation tests. Expected values are worked out by hand in the comments
(independently of the code) and compared with a stated tolerance."""

from __future__ import annotations

import math

import pytest

from engbot import calcs
from engbot.calcs import CalcError

# =====================================================================
# Unit conversion - exact definitions
# =====================================================================


@pytest.mark.parametrize(
    "value,src,dst,expected",
    [
        # pressure: 1 psi = 6894.757 Pa (1 lbf/in² = 4.448222 N / 0.00064516 m²)
        (100, "psi", "kPa", 689.4757),
        (1, "bar", "kPa", 100.0),  # 1 bar = 1e5 Pa by definition
        (1, "atm", "kPa", 101.325),  # standard atmosphere
        (100, "mmH2O", "Pa", 980.665),  # 0.1 m × 1000 kg/m³ × 9.80665 m/s²
        # volumetric flow
        (3.6, "m3/h", "L/s", 1.0),  # 3.6 m³/h = 3600 L / 3600 s
        (1000, "cfm", "L/s", 471.9474),  # 1 ft³ = 28.316847 L; 1000 × 28.316847 / 60
        (10, "gpm", "L/s", 0.630902),  # US gal = 3.785412 L; 10 × 3.785412 / 60
        (1, "kg/s", "kg/h", 3600.0),
        # power
        (1, "TR", "kW", 3.516853),  # 12 000 BTU/h × 1055.056 J / 3600 s = 3516.853 W
        (1, "hp", "kW", 0.745700),  # mechanical horsepower, 550 ft·lbf/s
        (10000, "BTU/h", "kW", 2.930711),  # 10 000 × 1055.056 / 3600 = 2930.711 W
        # energy
        (1, "kWh", "MJ", 3.6),  # 1000 W × 3600 s
        (1, "therm", "kWh", 29.30711),  # 100 000 BTU × 1055.056 J / 3.6e6 J/kWh
        # temperature (absolute)
        (20, "C", "F", 68.0),  # 20 × 9/5 + 32
        (-40, "F", "C", -40.0),
        (0, "C", "K", 273.15),
        (300, "K", "C", 26.85),
        # length
        (12, "in", "mm", 304.8),  # 25.4 mm/in by definition
        (1, "ft", "m", 0.3048),
    ],
)
def test_convert_against_definitions(value: float, src: str, dst: str, expected: float) -> None:
    result = calcs.convert(value, src, dst)
    assert result.result == pytest.approx(expected, rel=1e-5, abs=1e-9)


def test_convert_reports_quantity() -> None:
    assert calcs.convert(1, "bar", "psi").quantity == "pressure"
    assert calcs.convert(1, "kWh", "MJ").quantity == "energy"


def test_convert_round_trip() -> None:
    there = calcs.convert(123.4, "kPa", "psi").result
    assert calcs.convert(there, "psi", "kPa").result == pytest.approx(123.4)


def test_cfm_is_not_read_as_centi_femto_metre() -> None:
    # pint alone would parse "cfm" as a length; the alias table prevents that
    assert calcs.convert(1, "cfm", "m3/h").result == pytest.approx(1.699011, rel=1e-6)


@pytest.mark.parametrize(
    "src,dst,match",
    [
        ("psi", "kW", "Cannot convert pressure"),
        ("C", "m", "Cannot convert temperature"),
        ("xyz", "m", "Unknown unit"),
        ("s", "min", "not a supported unit"),  # time is not offered
        ("cd", "m", "not a supported unit"),
        ("", "m", "Missing unit"),
    ],
)
def test_convert_errors(src: str, dst: str, match: str) -> None:
    with pytest.raises(CalcError, match=match):
        calcs.convert(1, src, dst)


def test_convert_rejects_non_finite() -> None:
    with pytest.raises(CalcError):
        calcs.convert(math.nan, "bar", "kPa")


# =====================================================================
# Pipe flow - hand calculation for 2 L/s in a 50 mm steel pipe
# =====================================================================
#
#   A   = pi × 0.050² / 4                      = 1.963495e-3 m²
#   v   = 0.002 / 1.963495e-3                  = 1.018592 m/s
#   Re  = 998.2 × 1.018592 × 0.050 / 1.002e-3  = 50 736
#   e/D = 0.045 / 50                           = 9.0e-4
#
#   Swamee-Jain:  e/(3.7D) = 9.0e-4 / 3.7 = 2.43243e-4
#                 ln 50 736 = 10.83439, × 0.9 = 9.75095, Re^0.9 = e^9.75095 = 17 170
#                 5.74 / 17 170 = 3.34304e-4
#                 log10(2.43243e-4 + 3.34304e-4) = log10(5.77547e-4) = -3.238413
#                 f = 0.25 / 3.238413² = 0.25 / 10.48732 = 0.023838
#
#   Colebrook, iterate x = 1/sqrt(f) from x0 = 1/sqrt(0.023838) = 6.4769:
#     x1 = -2 log10(2.43243e-4 + 2.51 × 6.4769 / 50 736)  = -2 log10(5.6366e-4)  = 6.4980
#     x2 = -2 log10(2.43243e-4 + 2.51 × 6.4980 / 50 736)  = -2 log10(5.6471e-4)  = 6.49636
#     x3 = -2 log10(2.43243e-4 + 2.51 × 6.49636 / 50 736) = -2 log10(5.64627e-4) = 6.49648
#     f = 1 / 6.49648² = 1 / 42.2043 = 0.023694
#
#   dp/L = f / D × rho v² / 2 = 0.023694 / 0.050 × 998.2 × 1.018592² / 2
#        = 0.47388 × 517.83 = 245.4 Pa/m
#   head = 245.4 / (998.2 × 9.80665) × 100     = 2.507 m per 100 m

HAND_V = 1.018592
HAND_RE = 50736
HAND_F_SJ = 0.023838
HAND_F_CW = 0.023694
HAND_DP = 245.4
HAND_HEAD = 2.507


def test_pipe_velocity_and_reynolds() -> None:
    r = calcs.pipe_flow(2.0, 50.0)
    assert r.velocity_m_s == pytest.approx(HAND_V, rel=1e-5)
    assert r.reynolds == pytest.approx(HAND_RE, rel=1e-4)
    assert r.regime == "turbulent"


def test_swamee_jain_hand_value() -> None:
    assert calcs.swamee_jain(HAND_RE, 9.0e-4) == pytest.approx(HAND_F_SJ, rel=2e-4)


def test_colebrook_hand_value_and_residual() -> None:
    f = calcs.colebrook(HAND_RE, 9.0e-4)
    assert f == pytest.approx(HAND_F_CW, rel=2e-4)
    # f must satisfy the Colebrook equation itself
    lhs = 1 / math.sqrt(f)
    rhs = -2 * math.log10(9.0e-4 / 3.7 + 2.51 / (HAND_RE * math.sqrt(f)))
    assert lhs == pytest.approx(rhs, abs=1e-9)
    # Swamee-Jain is a close (<1 %) explicit approximation of Colebrook here
    assert abs(calcs.swamee_jain(HAND_RE, 9.0e-4) - f) / f < 0.01


def test_pipe_pressure_drop_hand_value() -> None:
    r = calcs.pipe_flow(2.0, 50.0)
    assert r.friction_factor == pytest.approx(HAND_F_CW, rel=2e-4)
    assert r.pressure_drop_pa_per_m == pytest.approx(HAND_DP, rel=1e-3)
    assert r.head_loss_m_per_100m == pytest.approx(HAND_HEAD, rel=1e-3)


def test_smooth_pipe_matches_blasius() -> None:
    # Smooth pipe at Re = 1e5: Blasius f = 0.316 / Re^0.25 = 0.316 / 17.783 = 0.01777.
    # Colebrook with e = 0 gives about 0.0180 (Blasius is ~1-2 % low at this Re).
    f = calcs.colebrook(1e5, 0.0)
    assert f == pytest.approx(0.0180, rel=0.01)
    assert f == pytest.approx(0.316 / 1e5**0.25, rel=0.03)


def test_laminar_flow() -> None:
    # 0.01 L/s in 25 mm: v = 1e-5 / (pi × 0.025² / 4) = 1e-5 / 4.9087e-4 = 0.020372 m/s
    # Re = 998.2 × 0.020372 × 0.025 / 1.002e-3 = 507.4 -> laminar, f = 64 / 507.4 = 0.12613
    # dp/L = 0.12613 / 0.025 × 998.2 × 0.020372² / 2 = 5.0453 × 0.20713 = 1.0450 Pa/m
    # (Hagen-Poiseuille check: dp/L = 32 mu v / D² = 32 × 1.002e-3 × 0.020372 / 0.025² = 1.0451 Pa/m)
    r = calcs.pipe_flow(0.01, 25.0)
    assert r.regime == "laminar"
    assert r.reynolds == pytest.approx(507.4, rel=1e-3)
    assert r.friction_factor == pytest.approx(0.12613, rel=1e-3)
    assert r.pressure_drop_pa_per_m == pytest.approx(1.0451, rel=1e-3)


def test_transitional_flow_flagged() -> None:
    # Re = 3000 needs v = 3000 × 1.002e-3 / (998.2 × 0.025) = 0.12046 m/s -> Q = 0.0591 L/s in 25 mm
    r = calcs.pipe_flow(0.0591, 25.0)
    assert 2300 < r.reynolds < 4000
    assert r.regime == "transitional"


def test_rougher_pipe_has_higher_pressure_drop() -> None:
    steel = calcs.pipe_flow(2.0, 50.0, 0.045)
    galvanised = calcs.pipe_flow(2.0, 50.0, 0.15)
    smooth = calcs.pipe_flow(2.0, 50.0, 0.0015)
    assert smooth.pressure_drop_pa_per_m < steel.pressure_drop_pa_per_m < galvanised.pressure_drop_pa_per_m


@pytest.mark.parametrize(
    "args",
    [(0, 50), (-1, 50), (2, 0), (2, -5), (2, 50, -0.1), (2, 6000), (2, 10, 2.0), (math.inf, 50)],
)
def test_pipe_rejects_bad_input(args: tuple[float, ...]) -> None:
    with pytest.raises(CalcError):
        calcs.pipe_flow(*args)


# =====================================================================
# Heat
# =====================================================================


def test_sensible_heat_mass_flow() -> None:
    # 0.5 kg/s × 4.186 kJ/(kg·K) × 6 K = 12.558 kW
    assert calcs.sensible_heat_kw(0.5, 6, 4.186) == pytest.approx(12.558)


def test_sensible_heat_default_cp_is_water() -> None:
    # 1 kg/s × 4.182 × 10 = 41.82 kW
    assert calcs.sensible_heat_kw(1.0, 10) == pytest.approx(41.82)


def test_water_heat_from_litres() -> None:
    # 1.5 L/s × 0.9982 kg/L = 1.4973 kg/s; × 4.182 × 6 K = 37.570 kW
    assert calcs.water_heat_kw(1.5, 6) == pytest.approx(37.570, rel=1e-4)


def test_air_heat_from_litres() -> None:
    # 500 L/s = 0.5 m³/s × 1.2 kg/m³ = 0.6 kg/s; × 1.005 × 10 K = 6.03 kW
    assert calcs.air_heat_kw(500, 10) == pytest.approx(6.03)
    # rule of thumb Q[W] = 1.206 × L/s × ΔT
    assert calcs.air_heat_kw(250, 8) * 1000 == pytest.approx(1.206 * 250 * 8)


def test_cooling_is_negative() -> None:
    assert calcs.air_heat_kw(500, -10) == pytest.approx(-6.03)


@pytest.mark.parametrize(
    "func,args",
    [
        (calcs.sensible_heat_kw, (0, 5)),
        (calcs.sensible_heat_kw, (1, 0)),
        (calcs.sensible_heat_kw, (1, 5, -4.2)),
        (calcs.water_heat_kw, (-1, 5)),
        (calcs.air_heat_kw, (100, math.nan)),
    ],
)
def test_heat_rejects_bad_input(func, args) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(CalcError):
        func(*args)


# =====================================================================
# Carbon
# =====================================================================


def test_carbon_default_factor_is_documented() -> None:
    # 12 000 kWh × 0.177 kg/kWh = 2124 kg CO2e
    r = calcs.carbon_kg(12000)
    assert r.kg_co2e == pytest.approx(2124.0)
    assert r.tonnes_co2e == pytest.approx(2.124)
    assert r.factor_kg_per_kwh == 0.177
    assert "GHG Conversion Factors 2025" in r.source
    assert r.source.endswith("greenhouse-gas-reporting-conversion-factors-2025")


def test_carbon_user_factor() -> None:
    # 12 000 kWh × 0.38 = 4560 kg
    r = calcs.carbon_kg(12000, 0.38)
    assert r.kg_co2e == pytest.approx(4560.0)
    assert r.source == "user-supplied factor"


def test_carbon_zero_factor_allowed() -> None:
    assert calcs.carbon_kg(100, 0.0).kg_co2e == 0.0


@pytest.mark.parametrize("kwh,factor", [(0, None), (-5, None), (100, -0.1), (100, 5.0), (100, math.nan)])
def test_carbon_rejects_bad_input(kwh: float, factor: float | None) -> None:
    with pytest.raises(CalcError):
        calcs.carbon_kg(kwh, factor)
