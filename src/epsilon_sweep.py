"""Epsilon-constraint sweep: trace the cost-vs-emission Pareto frontier.

Procedure (E.5):
  1. min cost (tau=0)  -> (C0, E_max, config0)
  2. min emission      -> (C_max, E_min)
  3. for eps in linspace(E_min, E_max, n): min cost s.t. E <= eps
Dominated / duplicate-config points are flagged (not deleted) for transparency.
"""
from __future__ import annotations

import os
from typing import Any

import numpy as np
import pandas as pd

from data_prep import prepare
from model import build_model, build_problem


def run_sweep(data: dict[str, Any], cfg: dict[str, Any]) -> pd.DataFrame:
    """Solve the epsilon-constraint sweep and return the frontier as a DataFrame."""
    prob = build_problem(data, cfg)
    gap = cfg["solver"]["mip_gap"]
    tl = cfg["solver"]["time_limit_sec"]
    n = cfg["epsilon"]["n_points"]

    cost_min = build_model(prob, objective="cost", tau=0.0, mip_gap=gap, time_limit=tl).solve()
    emis_min = build_model(prob, objective="emission", mip_gap=gap, time_limit=tl).solve()
    e_max, e_min = cost_min["E_kg"], emis_min["E_kg"]

    rows: list[dict[str, Any]] = []
    for eps in np.linspace(e_min, e_max, n):
        gm = build_model(prob, objective="cost", epsilon=float(eps), tau=0.0,
                         mip_gap=gap, time_limit=tl)
        s = gm.solve()
        rows.append({
            "eps_kg": float(eps),
            "cost_idr": s["cost_wo_tax"],
            "cost_wo_tax_idr": s["cost_wo_tax"],
            "emissions_kg": s["E_kg"],
            "emissions_ton": s["E_kg"] / 1000.0,
            "n_open": len(s["open_dcs"]),
            "open_dcs": "|".join(s["open_dcs"]),
            "runtime_s": s["runtime"],
            "mip_gap": s["mip_gap"],
            "status": s["status"],
        })

    df = pd.DataFrame(rows).sort_values("emissions_kg").reset_index(drop=True)
    df = _flag_dominated(df)
    return df


def _flag_dominated(df: pd.DataFrame) -> pd.DataFrame:
    """Flag Pareto-dominated points and consecutive identical-config duplicates."""
    dominated = []
    for i, ri in df.iterrows():
        is_dom = False
        for j, rj in df.iterrows():
            if i == j:
                continue
            # rj dominates ri if it is <= on both cost and emissions and < on one
            better_eq = rj["cost_idr"] <= ri["cost_idr"] + 1e-6 and \
                rj["emissions_kg"] <= ri["emissions_kg"] + 1e-6
            strictly = rj["cost_idr"] < ri["cost_idr"] - 1e-6 or \
                rj["emissions_kg"] < ri["emissions_kg"] - 1e-6
            if better_eq and strictly:
                is_dom = True
                break
        dominated.append(is_dom)
    df["dominated"] = dominated

    dup = [False] * len(df)
    for i in range(1, len(df)):
        same_cfg = df.loc[i, "open_dcs"] == df.loc[i - 1, "open_dcs"]
        same_pt = abs(df.loc[i, "emissions_kg"] - df.loc[i - 1, "emissions_kg"]) < 1e-3 and \
            abs(df.loc[i, "cost_idr"] - df.loc[i - 1, "cost_idr"]) < 1.0
        dup[i] = bool(same_cfg and same_pt)
    df["duplicate"] = dup
    return df


def main(cfg: dict[str, Any], data: dict[str, Any] | None = None) -> pd.DataFrame:
    if data is None:
        data = prepare(cfg)
    df = run_sweep(data, cfg)
    out = os.path.join(cfg["paths"]["outputs"], "pareto.csv")
    df.to_csv(out, index=False)
    nd = int((~df["dominated"]).sum())
    print(f"[epsilon_sweep] {len(df)} points, {nd} non-dominated -> {out}")
    print(f"  E range: {df['emissions_ton'].min():.1f}..{df['emissions_ton'].max():.1f} ton"
          f"  ({100*(df['emissions_ton'].max()-df['emissions_ton'].min())/df['emissions_ton'].max():.2f}% span)")
    return df


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        _cfg = yaml.safe_load(fh)
    main(_cfg)
