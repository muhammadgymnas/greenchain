# GreenChain

**How many Rupiah does it cost to avoid one ton of CO₂ when you redesign an FMCG
distribution network?** GreenChain answers that with a multi-objective mixed-integer
linear program (Python + Gurobi) for a simulated West Java home-care distribution
network — 2 plants → 12 candidate DCs → 27 kabupaten/kota demand nodes — producing a
cost-vs-emission **Pareto frontier** (epsilon-constraint), a **marginal abatement
cost (MAC)** curve, and a **carbon-tax break-even** analysis.

![Pareto frontier](outputs/charts/pareto.png)

## 3 key numbers
| Question | Answer (from `outputs/headline.json`) |
|---|---|
| **Q1 — cost-optimal design** | Rp **14.84 bn/yr**, **1,311 t CO₂e/yr**, 6 DCs open (D01, D07, D08, D09, D11, D12) |
| **Q2 — greenest reachable design (knee)** | **−1.78% emissions** for only **+0.84% cost** (opens 1 extra DC, D10); abatement cost ≈ **Rp 5.4 M/ton CO₂e** |
| **Q3 — carbon-tax break-even** | τ\* ≈ **Rp 5.36 M/ton** — ~180× the UU HPP floor of Rp 30,000/ton; the optimal design **never shifts** across Rp 0–1.5 M/ton |

> **Headline insight.** In this network, logistics cost and CO₂ are *near-collinear* —
> the min-cost and min-emission designs differ by only ~1.8% emissions. Network
> re-siting is therefore a **weak decarbonization lever**, and a carbon tax at any
> realistic level (incl. the UU HPP rate) leaves the optimal footprint unchanged.
> The largest single emission source is **secondary distribution transport (34.5%)**,
> pointing decarbonization effort toward vehicles/fuel and warehouse energy, not DC siting.

## Quickstart (≤5 commands)
```bash
git clone <repo-url> && cd greenchain
pip install -r requirements.txt
python -m pytest -q            # analytic micro-case validation (obj = 2200)
python src/run_all.py         # full pipeline, < 2 min; writes outputs/
```
No network access is needed at runtime — all data is embedded in `data/raw/`.
Gurobi runs under its free/restricted license (the model is 360 vars / 53 constraints,
far below the 2000 limit).

## Methodology (1 paragraph)
A single-period deterministic MILP jointly minimises logistics cost and CO₂e over a
1-year horizon. The Pareto frontier is traced by the **epsilon-constraint** method
(min cost subject to a carbon budget `E ≤ ε`), chosen over weighted-sum because a
MILP frontier is non-convex — weighted-sum would skip non-supported efficient points —
and because a carbon budget `ε` is a meaningful business lever where a cost/emission
weight is not. Carbon-tax scenarios (Rp 0 – 1.5 M/ton) are solved single-objective, and
a break-even τ\* is computed both on the grid and analytically. See
[`docs/model_formulation.md`](docs/model_formulation.md).

![Baseline vs green network](outputs/maps/map_baseline.png)

## Repo structure
```
greenchain/
├── config.yaml            # every parameter & scenario lives here (no hard-coded numbers)
├── data/raw/              # embedded seed data (demand, plants, candidate DCs)
├── data/processed/        # derived demand + distance matrices
├── src/                   # data_prep, model, epsilon_sweep, scenarios, sensitivity, analyze, viz, run_all
├── tests/                 # analytic micro-case validation
├── outputs/               # pareto.csv, tax_scenarios.csv, sensitivity.csv, headline.json, charts/, maps/
└── docs/                  # assumptions, model formulation, SCQA memo, insight notes
```

## Docs
- [`docs/memo_greenchain.md`](docs/memo_greenchain.md) — consulting-style SCQA memo (draft).
- [`docs/insight_notes.md`](docs/insight_notes.md) — 5 quantified insights.
- [`docs/model_formulation.md`](docs/model_formulation.md) — full MILP formulation.
- [`docs/assumptions.md`](docs/assumptions.md) — 18 numbered assumptions + tariff build-up.

## Limitations
- **Deterministic, single-period** — no demand uncertainty or seasonality.
- **Linear transport cost** — no vehicle-routing / consolidation detail.
- **Network-design scope only** — no inventory decisions or multi-modal choice.

## Extensions (not implemented)
Multi-modal arcs, multi-period seasonal demand, stochastic/robust demand, VRP-level
routing, OSRM road distances, a service-radius constraint, and a Streamlit tax-slider demo.

## Data & benchmarks
All figures are simulated but sourced — see `docs/assumptions.md` (A1–A18): BPS/Jabar
population, GLEC v3.2 truck emission factors, Colliers/JLL warehouse rents, UU HPP
No. 7/2021 carbon-tax floor, and a fuel-based tariff build-up cross-check.
