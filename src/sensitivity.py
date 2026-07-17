"""One-at-a-time (OAT) sensitivity on the cost-min (tau=0) run.

Four parameters x two directions = 8 runs. Each perturbs a single multiplier
from config while holding the rest at base, then re-solves cost-min.
"""
from __future__ import annotations

import os
from typing import Any

import pandas as pd

from data_prep import prepare
from model import build_model, build_problem

# maps config sensitivity key -> build_problem keyword argument
_PARAM_TO_KWARG = {
    "demand_multiplier": "demand_mult",
    "tariff_multiplier": "tariff_mult",
    "ef_multiplier": "ef_mult",
    "fixed_cost_multiplier": "fixed_mult",
}


def run_sensitivity(data: dict[str, Any], cfg: dict[str, Any]) -> pd.DataFrame:
    """Run the 8 OAT perturbations and return a tidy DataFrame."""
    gap = cfg["solver"]["mip_gap"]
    tl = cfg["solver"]["time_limit_sec"]

    base = build_model(build_problem(data, cfg), objective="cost", tau=0.0,
                       mip_gap=gap, time_limit=tl).solve()
    base_cost, base_e = base["cost_wo_tax"], base["E_kg"]
    base_open = "|".join(base["open_dcs"])

    rows: list[dict[str, Any]] = []
    for param, kwarg in _PARAM_TO_KWARG.items():
        for mult in cfg["sensitivity"][param]:
            prob = build_problem(data, cfg, **{kwarg: mult})
            s = build_model(prob, objective="cost", tau=0.0,
                            mip_gap=gap, time_limit=tl).solve()
            open_str = "|".join(s["open_dcs"])
            rows.append({
                "param": param,
                "multiplier": mult,
                "cost_idr": s["cost_wo_tax"],
                "delta_cost_pct": 100.0 * (s["cost_wo_tax"] - base_cost) / base_cost,
                "emissions_ton": s["E_kg"] / 1000.0,
                "delta_E_pct": 100.0 * (s["E_kg"] - base_e) / base_e,
                "n_open": len(s["open_dcs"]),
                "open_dcs_changed": open_str != base_open,
                "status": s["status"],
            })
    return pd.DataFrame(rows)


def main(cfg: dict[str, Any], data: dict[str, Any] | None = None) -> pd.DataFrame:
    if data is None:
        data = prepare(cfg)
    df = run_sensitivity(data, cfg)
    out = os.path.join(cfg["paths"]["outputs"], "sensitivity.csv")
    df.to_csv(out, index=False)
    print(f"[sensitivity] {len(df)} OAT runs -> {out}")
    print(df[["param", "multiplier", "delta_cost_pct", "delta_E_pct", "open_dcs_changed"]].to_string(index=False))
    return df


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        _cfg = yaml.safe_load(fh)
    main(_cfg)
