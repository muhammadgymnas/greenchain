"""Visualisation: 6 PNG charts + 2 interactive folium maps.

All numbers are read from the pipeline outputs (pareto.csv, tax_scenarios.csv,
sensitivity.csv, headline.json). Chart titles are action titles wired to the data.
"""
from __future__ import annotations

import json
import os
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from data_prep import prepare  # noqa: E402
from model import build_model, build_problem  # noqa: E402

GREEN = "#2e8b57"
GREY = "#9aa0a6"
ORANGE = "#e8710a"
BLUE = "#1a73e8"


def _load(cfg: dict[str, Any]) -> dict[str, Any]:
    out = cfg["paths"]["outputs"]
    with open(os.path.join(out, "headline.json")) as fh:
        head = json.load(fh)
    return {
        "pareto": pd.read_csv(os.path.join(out, "pareto.csv")),
        "tax": pd.read_csv(os.path.join(out, "tax_scenarios.csv")),
        "sens": pd.read_csv(os.path.join(out, "sensitivity.csv")),
        "head": head,
    }


# --------------------------------------------------------------------------- #
def chart_pareto(o: dict[str, Any], path: str) -> None:
    df = o["pareto"]
    nd = df[~df["dominated"]].drop_duplicates(["cost_idr", "emissions_kg"]).sort_values("emissions_ton")
    head = o["head"]
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.plot(nd["emissions_ton"], nd["cost_idr"] / 1e9, "-o", color=GREEN, zorder=2,
            label="Non-dominated frontier")
    dom = df[df["dominated"]]
    if not dom.empty:
        ax.scatter(dom["emissions_ton"], dom["cost_idr"] / 1e9, s=18, color=GREY,
                   alpha=0.5, label="Dominated samples", zorder=1)

    def mark(pt, label, color):
        ax.scatter([pt["emissions_ton"]], [pt["cost_idr"] / 1e9], s=120, color=color,
                   edgecolor="black", zorder=3)
        ax.annotate(label, (pt["emissions_ton"], pt["cost_idr"] / 1e9),
                    textcoords="offset points", xytext=(8, 8), fontsize=9, fontweight="bold")

    mark(head["cost_opt"], "Cost-optimal", ORANGE)
    mark(head["knee"], "Knee", BLUE)
    mark(head["emis_min"], "Emission-min", GREEN)

    pct_red = head["knee"]["pct_emission_reduction_vs_costopt"]
    pct_cost = head["knee"]["pct_cost_increase_vs_costopt"]
    ax.set_xlabel("Annual emissions (ton CO₂e/yr)")
    ax.set_ylabel("Annual logistics cost (Rp billion/yr)")
    ax.set_title(f"Cutting emissions {pct_red:.1f}% raises cost only {pct_cost:.1f}%\n"
                 f"(cost and CO₂ are near-collinear: frontier spans {head['max_achievable_reduction_pct']:.1f}%)",
                 fontsize=11, fontweight="bold")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def chart_mac(o: dict[str, Any], path: str) -> None:
    df = o["pareto"]
    nd = df[~df["dominated"]].drop_duplicates(["cost_idr", "emissions_kg"]).sort_values(
        "emissions_kg", ascending=False).reset_index(drop=True)
    e_max = nd["emissions_kg"].iloc[0]
    reds, macs = [], []
    for i in range(len(nd) - 1):
        d_cost = nd.loc[i + 1, "cost_idr"] - nd.loc[i, "cost_idr"]
        d_e_ton = (nd.loc[i, "emissions_kg"] - nd.loc[i + 1, "emissions_kg"]) / 1000.0
        mac = d_cost / d_e_ton if d_e_ton > 1e-9 else 0.0
        cum_red = 100.0 * (e_max - nd.loc[i + 1, "emissions_kg"]) / e_max
        reds.append(cum_red)
        macs.append(mac / 1e6)  # Rp million/ton

    fig, ax = plt.subplots(figsize=(8, 5.5))
    x = [0] + reds
    ax.step(x, [macs[0]] + macs, where="post", color=GREEN, linewidth=2)
    ax.fill_between(x, 0, [macs[0]] + macs, step="post", alpha=0.15, color=GREEN)
    ax.axhline(0.03, color=ORANGE, ls="--", lw=1, label="UU HPP Rp30rb/ton")
    ax.axhline(1.0, color=BLUE, ls=":", lw=1, label="Rp1jt/ton")
    ax.set_xlabel("Cumulative emission reduction vs cost-optimal (%)")
    ax.set_ylabel("Marginal abatement cost (Rp million/ton CO₂e)")
    ax.set_title("Marginal abatement cost exceeds the UU HPP tariff from the first ton\n"
                 f"(cheapest segment ≈ Rp{min(macs):.1f}M/ton, >>{' '}Rp0.03M UU HPP)",
                 fontsize=11, fontweight="bold")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def chart_tax_breakeven(o: dict[str, Any], path: str) -> None:
    df = o["tax"]
    head = o["head"]
    fig, ax = plt.subplots(figsize=(8, 5.5))
    x = np.arange(len(df))
    ax.bar(x, df["emissions_ton"], color=GREEN, alpha=0.85)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{int(t/1000)}rb" if t < 1e6 else f"{t/1e6:.1f}jt"
                        for t in df["tau_idr_per_ton"]], fontsize=9)
    ax.set_ylim(df["emissions_ton"].min() * 0.995, df["emissions_ton"].max() * 1.005)
    tau_star = head["tau_star_analytic"]
    ax.set_xlabel("Carbon tax scenario (Rp/ton CO₂e)")
    ax.set_ylabel("Optimal-network emissions (ton CO₂e/yr)")
    txt = (f"Break-even tax τ* ≈ Rp{tau_star/1e6:.1f}M/ton — far above every modelled scenario;\n"
           f"the optimal design never shifts across Rp0–1.5M/ton")
    ax.set_title(txt, fontsize=11, fontweight="bold")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def chart_tornado(o: dict[str, Any], path: str) -> None:
    df = o["sens"].copy()
    df["abs_dc"] = df["delta_cost_pct"].abs()
    order = df.groupby("param")["abs_dc"].max().sort_values().index.tolist()
    fig, ax = plt.subplots(figsize=(8, 5.5))
    for i, param in enumerate(order):
        sub = df[df["param"] == param]
        for _, r in sub.iterrows():
            color = ORANGE if r["delta_cost_pct"] >= 0 else BLUE
            ax.barh(i, r["delta_cost_pct"], color=color, alpha=0.85)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([p.replace("_", " ") for p in order])
    ax.axvline(0, color="black", lw=0.8)
    top = order[-1].replace("_", " ")
    ax.set_xlabel("Change in total logistics cost (%)")
    ax.set_title(f"'{top}' is the largest cost lever\n"
                 "(orange = upside multiplier, blue = downside)",
                 fontsize=11, fontweight="bold")
    ax.grid(alpha=0.3, axis="x")
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


# --------------------------------------------------------------------------- #
def _solve_flows(data: dict[str, Any], cfg: dict[str, Any], objective: str):
    prob = build_problem(data, cfg)
    gm = build_model(prob, objective=objective, tau=0.0,
                     mip_gap=cfg["solver"]["mip_gap"], time_limit=cfg["solver"]["time_limit_sec"])
    sol = gm.solve(tag=f"viz_{objective}")
    return sol


def _map_png(data, cfg, sol, path, title):
    nodes = data["demand"].merge(
        pd.read_csv(os.path.join(cfg["paths"]["raw"], "demand_nodes.csv")), on="node_id")
    dcs = data["dcs"]
    plants = data["plants"]
    open_set = set(sol["open_dcs"])

    fig, ax = plt.subplots(figsize=(8, 7))
    # flow lines DC->node
    dc_coord = {r.dc_id: (r.lon, r.lat) for r in dcs.itertuples()}
    node_coord = {r.node_id: (r.lon, r.lat) for r in nodes.itertuples()}
    wmax = max(sol["flows"]["w"].values()) if sol["flows"]["w"] else 1.0
    for (j, k), v in sol["flows"]["w"].items():
        x0, y0 = dc_coord[j]
        x1, y1 = node_coord[k]
        ax.plot([x0, x1], [y0, y1], color=GREEN, alpha=0.35,
                linewidth=0.4 + 3.0 * v / wmax, zorder=1)
    # nodes
    ax.scatter(nodes["lon"], nodes["lat"], s=nodes["demand_ton"] / 30.0, color=GREY,
               alpha=0.7, zorder=2, label="Demand node (size ∝ demand)")
    # DCs
    for r in dcs.itertuples():
        if r.dc_id in open_set:
            ax.scatter([r.lon], [r.lat], marker="s", s=90, color=GREEN,
                       edgecolor="black", zorder=4)
        else:
            ax.scatter([r.lon], [r.lat], marker="x", s=55, color=GREY, zorder=3)
    # plants
    ax.scatter(plants["lon"], plants["lat"], marker="^", s=160, color=ORANGE,
               edgecolor="black", zorder=5, label="Plant")
    ax.scatter([], [], marker="s", color=GREEN, label="DC open")
    ax.scatter([], [], marker="x", color=GREY, label="DC closed")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(f"{title}\n{len(open_set)} DC open · {sol['E_kg']/1000:.0f} ton CO₂e/yr",
                 fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def _map_html(data, cfg, sol, path, title):
    import folium

    nodes = data["demand"].merge(
        pd.read_csv(os.path.join(cfg["paths"]["raw"], "demand_nodes.csv")), on="node_id")
    dcs = data["dcs"]
    plants = data["plants"]
    open_set = set(sol["open_dcs"])
    dc_coord = {r.dc_id: (r.lat, r.lon) for r in dcs.itertuples()}
    node_coord = {r.node_id: (r.lat, r.lon) for r in nodes.itertuples()}

    m = folium.Map(location=[-6.9, 107.6], zoom_start=8, tiles="cartodbpositron")
    folium.map.Marker([-5.9, 106.0], icon=folium.DivIcon(
        html=f'<div style="font-size:14px;font-weight:bold">{title}</div>')).add_to(m)
    wmax = max(sol["flows"]["w"].values()) if sol["flows"]["w"] else 1.0
    for (j, k), v in sol["flows"]["w"].items():
        folium.PolyLine([dc_coord[j], node_coord[k]], color="#2e8b57",
                        weight=0.4 + 4 * v / wmax, opacity=0.4,
                        popup=f"{j}->{k}: {v:.0f} t").add_to(m)
    for r in nodes.itertuples():
        folium.CircleMarker([r.lat, r.lon], radius=3 + r.demand_ton / 800.0,
                            color="#9aa0a6", fill=True, fill_opacity=0.6,
                            popup=f"{r.name}: {r.demand_ton:.0f} t").add_to(m)
    for r in dcs.itertuples():
        is_open = r.dc_id in open_set
        folium.Marker([r.lat, r.lon],
                      icon=folium.Icon(color="green" if is_open else "gray",
                                       icon="home" if is_open else "remove"),
                      popup=f"{r.name} ({'OPEN' if is_open else 'closed'})").add_to(m)
    for r in plants.itertuples():
        folium.Marker([r.lat, r.lon], icon=folium.Icon(color="orange", icon="industry", prefix="fa"),
                      popup=f"{r.name}").add_to(m)
    m.save(path)


# --------------------------------------------------------------------------- #
def make_all(cfg: dict[str, Any], data: dict[str, Any] | None = None) -> None:
    if data is None:
        data = prepare(cfg)
    o = _load(cfg)
    charts = os.path.join(cfg["paths"]["outputs"], "charts")
    maps = os.path.join(cfg["paths"]["outputs"], "maps")
    os.makedirs(charts, exist_ok=True)
    os.makedirs(maps, exist_ok=True)

    chart_pareto(o, os.path.join(charts, "pareto.png"))
    chart_mac(o, os.path.join(charts, "mac_curve.png"))
    chart_tax_breakeven(o, os.path.join(charts, "tax_breakeven.png"))
    chart_tornado(o, os.path.join(charts, "tornado.png"))

    base = _solve_flows(data, cfg, "cost")
    green = _solve_flows(data, cfg, "emission")
    _map_png(data, cfg, base, os.path.join(maps, "map_baseline.png"), "Baseline (cost-optimal) network")
    _map_png(data, cfg, green, os.path.join(maps, "map_green.png"), "Green (emission-min) network")
    _map_html(data, cfg, base, os.path.join(maps, "network_baseline.html"), "Baseline (cost-optimal) network")
    _map_html(data, cfg, green, os.path.join(maps, "network_green.html"), "Green (emission-min) network")
    print("[viz] wrote 6 PNG + 2 HTML")


if __name__ == "__main__":
    import yaml

    with open("config.yaml") as fh:
        _cfg = yaml.safe_load(fh)
    make_all(_cfg)
