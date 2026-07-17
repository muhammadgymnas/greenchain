"""Derive headline metrics (knee, MAC, break-even tau, dominant leg) from the
pipeline outputs and write ``outputs/headline.json``.

Note on MAC targets: the achievable emission range of this network is narrow
(cost-opt and emission-min differ by only ~2%), because logistics cost and CO2
are nearly collinear (both scale with distance-weighted flow). Absolute 10/20/30%
reductions from the cost-optimal design are therefore infeasible by network
redesign alone. To keep mac_10/20/30 meaningful and non-null, targets are taken
as 10/20/30% of the *achievable* frontier range (E_max - E_min). This is stated
explicitly in the memo and README so no reader is misled.
"""
from __future__ import annotations

import json
import os
from typing import Any

import numpy as np
import pandas as pd

from data_prep import prepare
from model import build_model, build_problem
from scenarios import breakeven_analytic, breakeven_grid, run_scenarios


def _non_dominated(pareto: pd.DataFrame) -> pd.DataFrame:
    """Distinct non-dominated points, sorted by emissions ascending."""
    df = pareto[~pareto["dominated"]].copy()
    df = df.drop_duplicates(subset=["cost_idr", "emissions_kg"])
    return df.sort_values("emissions_kg").reset_index(drop=True)


def _knee_index(costs: np.ndarray, emis: np.ndarray) -> int:
    """Knee = point of maximum distance below the chord (max 1 - e_hat - c_hat)."""
    if len(costs) <= 2:
        return len(costs) // 2

    def norm(a):
        rng = a.max() - a.min()
        return (a - a.min()) / rng if rng > 0 else np.zeros_like(a)

    c_hat, e_hat = norm(costs), norm(emis)
    score = 1.0 - e_hat - c_hat
    best = np.argmax(score)
    # tie-break toward lower emissions
    ties = np.where(np.isclose(score, score[best]))[0]
    return int(ties[np.argmin(emis[ties])])


def _interp_cost(nd: pd.DataFrame, target_e_kg: float) -> float:
    """Linearly interpolate frontier cost at a target emission (kg)."""
    e = nd["emissions_kg"].values
    c = nd["cost_idr"].values
    order = np.argsort(e)
    return float(np.interp(target_e_kg, e[order], c[order]))


def analyze(cfg: dict[str, Any], data: dict[str, Any] | None = None) -> dict[str, Any]:
    if data is None:
        data = prepare(cfg)
    out_dir = cfg["paths"]["outputs"]
    pareto = pd.read_csv(os.path.join(out_dir, "pareto.csv"))
    nd = _non_dominated(pareto)

    e_kg = nd["emissions_kg"].values
    cost = nd["cost_idr"].values

    cost_opt = nd.iloc[int(np.argmax(e_kg))]      # max emissions = min cost
    emis_min = nd.iloc[int(np.argmin(e_kg))]      # min emissions
    e_max, e_min = float(cost_opt["emissions_kg"]), float(emis_min["emissions_kg"])
    reach_kg = e_max - e_min                        # achievable range

    knee = nd.iloc[_knee_index(cost, e_kg)]

    # --- MAC segments (Rp/ton), ordered by decreasing emission ---
    seg = nd.sort_values("emissions_kg", ascending=False).reset_index(drop=True)
    mac_segments = []
    for i in range(len(seg) - 1):
        d_cost = seg.loc[i + 1, "cost_idr"] - seg.loc[i, "cost_idr"]
        d_emis_ton = (seg.loc[i, "emissions_kg"] - seg.loc[i + 1, "emissions_kg"]) / 1000.0
        mac_segments.append(d_cost / d_emis_ton if d_emis_ton > 1e-9 else float("inf"))

    def mac_for_fraction(frac: float) -> float:
        """Average abatement cost (Rp/ton) to cut frac of the achievable range."""
        target = e_max - frac * reach_kg
        c_target = _interp_cost(nd, target)
        cut_ton = (e_max - target) / 1000.0
        return (c_target - float(cost_opt["cost_idr"])) / cut_ton if cut_ton > 1e-9 else 0.0

    # knee MAC = average abatement cost from cost-opt to knee
    knee_cut_ton = (e_max - float(knee["emissions_kg"])) / 1000.0
    mac_at_knee = ((float(knee["cost_idr"]) - float(cost_opt["cost_idr"])) / knee_cut_ton
                   if knee_cut_ton > 1e-9 else 0.0)

    # --- dominant emission leg at cost-opt ---
    prob = build_problem(data, cfg)
    gap, tl = cfg["solver"]["mip_gap"], cfg["solver"]["time_limit_sec"]
    gm = build_model(prob, objective="cost", tau=0.0, mip_gap=gap, time_limit=tl)
    gm.solve(tag="analyze_costopt")
    breakdown = gm.emission_breakdown()
    total_leg = sum(breakdown.values())
    dom_leg = max(breakdown, key=breakdown.get)
    dom_share = 100.0 * breakdown[dom_leg] / total_leg

    # --- break-even carbon tax ---
    tax_df = run_scenarios(data, cfg)
    tau_grid = breakeven_grid(tax_df)
    be = breakeven_analytic(data, cfg,
                            config_a=cost_opt["open_dcs"].split("|"),
                            config_b=knee["open_dcs"].split("|"))

    # --- runtime total from run log if present ---
    log_path = os.path.join(out_dir, "run_log.csv")
    runtime_total = 0.0
    if os.path.exists(log_path):
        runtime_total = float(pd.read_csv(log_path)["runtime_s"].sum())

    headline = {
        "cost_opt": {
            "cost_idr": float(cost_opt["cost_idr"]),
            "emissions_ton": float(cost_opt["emissions_ton"]),
            "open_dcs": cost_opt["open_dcs"].split("|"),
        },
        "emis_min": {
            "cost_idr": float(emis_min["cost_idr"]),
            "emissions_ton": float(emis_min["emissions_ton"]),
            "open_dcs": emis_min["open_dcs"].split("|"),
        },
        "knee": {
            "cost_idr": float(knee["cost_idr"]),
            "emissions_ton": float(knee["emissions_ton"]),
            "open_dcs": knee["open_dcs"].split("|"),
            "pct_cost_increase_vs_costopt":
                100.0 * (float(knee["cost_idr"]) - float(cost_opt["cost_idr"])) / float(cost_opt["cost_idr"]),
            "pct_emission_reduction_vs_costopt":
                100.0 * (e_max - float(knee["emissions_kg"])) / e_max,
        },
        "mac_at_knee_idr_per_ton": mac_at_knee,
        "mac_10": mac_for_fraction(0.10),
        "mac_20": mac_for_fraction(0.20),
        "mac_30": mac_for_fraction(0.30),
        "mac_target_basis": "fraction of achievable frontier range (E_max - E_min)",
        "max_achievable_reduction_pct": 100.0 * reach_kg / e_max,
        "tau_star_grid": tau_grid,
        "tau_star_analytic": be["tau_star_analytic"],
        "dominant_emission_leg": dom_leg,
        "dominant_emission_leg_share_pct": dom_share,
        "total_demand_ton": float(data["demand"]["demand_ton"].sum()),
        "n_pareto_points": int((~pareto["dominated"]).sum()),
        "n_pareto_distinct": int(len(nd)),
        "runtime_total_s": runtime_total,
    }

    out = os.path.join(out_dir, "headline.json")
    with open(out, "w") as fh:
        json.dump(headline, fh, indent=2)
    print(f"[analyze] wrote {out} ({len(headline)} fields)")
    return headline


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        _cfg = yaml.safe_load(fh)
    analyze(_cfg)
