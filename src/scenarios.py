"""Carbon-tax scenarios: solve min-cost with a tax term for each tau, and
compute the break-even carbon price (grid & analytic)."""
from __future__ import annotations

import os
from typing import Any

import pandas as pd

from data_prep import prepare
from model import build_model, build_problem


def run_scenarios(data: dict[str, Any], cfg: dict[str, Any]) -> pd.DataFrame:
    """Solve one cost-min run per carbon-tax level in config."""
    prob = build_problem(data, cfg)
    gap = cfg["solver"]["mip_gap"]
    tl = cfg["solver"]["time_limit_sec"]
    taus = cfg["carbon_tax_scenarios_idr_per_ton"]

    base_open: str | None = None
    rows: list[dict[str, Any]] = []
    e_base: float | None = None
    for tau in taus:
        s = build_model(prob, objective="cost", tau=float(tau),
                        mip_gap=gap, time_limit=tl).solve()
        open_str = "|".join(s["open_dcs"])
        if base_open is None:
            base_open, e_base = open_str, s["E_kg"]
        rows.append({
            "tau_idr_per_ton": tau,
            "cost_total_idr": s["cost_total"],
            "cost_wo_tax_idr": s["cost_wo_tax"],
            "emissions_ton": s["E_kg"] / 1000.0,
            "n_open": len(s["open_dcs"]),
            "open_dcs": open_str,
            "delta_E_vs_tau0_pct": 100.0 * (s["E_kg"] - e_base) / e_base,
            "config_changed_vs_tau0": open_str != base_open,
            "status": s["status"],
        })
    return pd.DataFrame(rows)


def breakeven_grid(df: pd.DataFrame) -> Any:
    """Smallest tau on the grid whose optimal config differs from tau=0."""
    changed = df[df["config_changed_vs_tau0"]]
    if changed.empty:
        return f"> {int(df['tau_idr_per_ton'].max())}"
    return int(changed["tau_idr_per_ton"].min())


def breakeven_analytic(data: dict[str, Any], cfg: dict[str, Any],
                       config_a: list[str], config_b: list[str]) -> dict[str, float]:
    """Analytic break-even tau between config A (cost-opt) and B (knee/green).

    Fix each y-set, re-solve cost-min flows without tax, then
      tau* = (C_B - C_A) / (E_A - E_B)   [Rp per ton CO2e].
    """
    prob = build_problem(data, cfg)
    gap = cfg["solver"]["mip_gap"]
    tl = cfg["solver"]["time_limit_sec"]

    a = build_model(prob, objective="cost", tau=0.0, fix_open=config_a,
                    mip_gap=gap, time_limit=tl).solve()
    b = build_model(prob, objective="cost", tau=0.0, fix_open=config_b,
                    mip_gap=gap, time_limit=tl).solve()

    c_a, e_a = a["cost_wo_tax"], a["E_kg"]
    c_b, e_b = b["cost_wo_tax"], b["E_kg"]
    denom_ton = (e_a - e_b) / 1000.0  # kg -> ton
    tau_star = (c_b - c_a) / denom_ton if abs(denom_ton) > 1e-9 else float("inf")
    return {
        "tau_star_analytic": tau_star,
        "cost_a_idr": c_a, "emis_a_ton": e_a / 1000.0,
        "cost_b_idr": c_b, "emis_b_ton": e_b / 1000.0,
    }


def main(cfg: dict[str, Any], data: dict[str, Any] | None = None) -> pd.DataFrame:
    if data is None:
        data = prepare(cfg)
    df = run_scenarios(data, cfg)
    out = os.path.join(cfg["paths"]["outputs"], "tax_scenarios.csv")
    df.to_csv(out, index=False)
    print(f"[scenarios] {len(df)} tax runs -> {out}")
    print(f"  break-even (grid): {breakeven_grid(df)}")
    print(df[["tau_idr_per_ton", "emissions_ton", "n_open", "config_changed_vs_tau0"]].to_string(index=False))
    return df


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        _cfg = yaml.safe_load(fh)
    main(_cfg)
