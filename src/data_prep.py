"""Data preparation: read raw seed data, derive demand and distance matrices.

All numbers come from ``data/raw/*.csv`` and ``config.yaml`` — nothing is
hard-coded here. Distances use the haversine great-circle formula scaled by a
circuity factor (A6) to approximate road distance.
"""
from __future__ import annotations

import math
import os
from typing import Any

import pandas as pd

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points in kilometres."""
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _distance_matrix(src: pd.DataFrame, dst: pd.DataFrame, src_id: str, dst_id: str,
                     circuity: float) -> pd.DataFrame:
    """Build a long-format distance matrix (src_id, dst_id, dist_km)."""
    rows = []
    for _, s in src.iterrows():
        for _, d in dst.iterrows():
            dist = haversine_km(s["lat"], s["lon"], d["lat"], d["lon"]) * circuity
            rows.append({src_id: s[src_id], dst_id: d[dst_id], "dist_km": round(dist, 3)})
    return pd.DataFrame(rows)


def prepare(config: dict[str, Any]) -> dict[str, Any]:
    """Read raw CSVs, derive processed data, validate, and persist to disk.

    Returns a dict with keys: ``demand`` (DataFrame node_id/demand_ton),
    ``plants``, ``dcs``, ``dist_plant_dc``, ``dist_dc_node``.
    """
    raw = config["paths"]["raw"]
    processed = config["paths"]["processed"]
    os.makedirs(processed, exist_ok=True)

    nodes = pd.read_csv(os.path.join(raw, "demand_nodes.csv"))
    plants = pd.read_csv(os.path.join(raw, "plants.csv"))
    dcs = pd.read_csv(os.path.join(raw, "candidate_dcs.csv"))

    per_capita_kg = config["demand"]["per_capita_kg_yr"]
    circuity = config["distance"]["circuity_factor"]

    # demand_ton = population(thousand) * 1000 people * kg/capita / 1000 (kg->ton)
    demand = pd.DataFrame({
        "node_id": nodes["node_id"],
        "demand_ton": nodes["population_thousand"] * 1000 * per_capita_kg / 1000,
    })

    dist_plant_dc = _distance_matrix(plants, dcs, "plant_id", "dc_id", circuity)
    dist_dc_node = _distance_matrix(dcs, nodes, "dc_id", "node_id", circuity)

    demand.to_csv(os.path.join(processed, "demand.csv"), index=False)
    dist_plant_dc.to_csv(os.path.join(processed, "dist_plant_dc.csv"), index=False)
    dist_dc_node.to_csv(os.path.join(processed, "dist_dc_node.csv"), index=False)

    result = {
        "demand": demand,
        "plants": plants,
        "dcs": dcs,
        "dist_plant_dc": dist_plant_dc,
        "dist_dc_node": dist_dc_node,
    }
    _validate(result)
    return result


def _validate(data: dict[str, Any]) -> None:
    """Sanity-check the processed data and print a short report."""
    total_demand = data["demand"]["demand_ton"].sum()
    plant_cap = data["plants"]["capacity_ton_yr"].sum()
    dc_cap = data["dcs"]["capacity_ton_yr"].sum()

    assert abs(total_demand - 60055.2) < 1.0, f"total demand off: {total_demand}"
    assert plant_cap >= 1.2 * total_demand, "plant capacity < 1.2x demand (infeasible risk)"
    assert dc_cap >= total_demand, "total DC capacity < demand"

    for name in ("dist_plant_dc", "dist_dc_node"):
        d = data[name]["dist_km"]
        assert not d.isna().any(), f"{name} has NaN"
        assert (d > 0).all() and (d < 500).all(), f"{name} distance out of (0,500) km"

    assert not data["demand"].isna().any().any(), "demand has NaN"

    print("[data_prep] validation OK")
    print(f"  total demand        = {total_demand:,.1f} ton/yr")
    print(f"  plant capacity      = {plant_cap:,.0f} ton/yr ({plant_cap / total_demand:.2f}x demand)")
    print(f"  DC capacity (all)   = {dc_cap:,.0f} ton/yr ({dc_cap / total_demand:.2f}x demand)")


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        cfg = yaml.safe_load(fh)
    prepare(cfg)
