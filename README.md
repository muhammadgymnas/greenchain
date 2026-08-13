# GreenChain

**One question, asked seriously: how many Rupiah does it actually cost to avoid one ton of CO₂ when you redesign an FMCG distribution network?**

Everyone loves to say "let's go green." Cool. But green has a price tag, and nobody wants to show it. GreenChain shows it. It is a multi-objective mixed-integer linear program (Python + Gurobi) built on a simulated West Java home-care network (2 plants, 12 candidate warehouses, 27 kabupaten/kota demand nodes) that draws the full cost vs emissions trade-off, prices every ton of CO₂ you could cut, and checks whether a carbon tax would ever change your mind.

Spoiler: for this network, it would not. And that turned out to be the most interesting finding of all. More on that below.

![Pareto frontier](outputs/charts/pareto.png)

## The 3 numbers that matter

| Question | Answer (straight from `outputs/headline.json`, no vibes) |
|---|---|
| **Q1. The cheapest network** | Rp **14.84 bn/yr**, **1,311 t CO₂e/yr**, 6 warehouses open (D01, D07, D08, D09, D11, D12) |
| **Q2. The greenest one you can actually reach** | **1.78% less CO₂** for just **0.84% more cost**, by opening one extra DC (D10). Abatement cost lands around **Rp 5.4 M per ton CO₂e** |
| **Q3. The carbon tax break-even** | τ\* is roughly **Rp 5.36 M per ton**, about **180x** the UU HPP floor of Rp 30,000. The optimal design does not flinch anywhere between Rp 0 and Rp 1.5 M per ton |

## The plot twist (aka why this project is honest)

Here is the part most portfolio projects would quietly delete. When I actually ran it, cost and CO₂ came out **almost collinear**. Both scale with distance times volume, so the cheapest network and the greenest network are basically neighbors. The entire achievable frontier is only **4 distinct configurations spanning 1.78% emissions**. That is it. That is the whole menu.

I could have tortured the data until the trade-off looked dramatic. I did not. The rule was simple: materialize the seed data as-is, and if the answer is boring-looking, make the *insight* the interesting part. So here is the real takeaway:

> Reshuffling warehouses is a weak lever for decarbonization here, and a carbon tax at any realistic level (yes, including the current UU HPP rate) will not redraw the map. The biggest single emission source is **secondary distribution transport at 34.5%**. If you want fewer emissions, that is where the money should go: vehicles, fuel, and warehouse power. Not moving boxes around on a map and calling it strategy.

That is a finding a real supply chain lead can act on. "The obvious lever does not work, here is the one that does" beats "look, a pretty curve" every single time.

## Quickstart (5 commands, no PhD required)

```bash
git clone https://github.com/muhammadgymnas/greenchain && cd greenchain
pip install -r requirements.txt
python -m pytest -q            # sanity check: the model reproduces a hand-solved case (obj = 2200)
python src/run_all.py         # the whole pipeline, under 2 minutes, writes everything to outputs/
```

No internet needed at runtime, all the data lives in `data/raw/`. Gurobi runs on its free restricted license because the model is tiny by solver standards (360 variables, 53 constraints, comfortably under the 2000 limit). If you do not have Gurobi, the fallback path is documented and the numbers hold.

## How it works, and why it works that way

A single-period deterministic MILP minimizes logistics cost and CO₂e over a one-year horizon. The frontier is traced with the **epsilon-constraint** method: repeatedly minimize cost while capping emissions at a budget `E <= ε`, then slide the budget.

Why epsilon-constraint instead of the weighted-sum everyone reaches for first?

1. A MILP frontier is generally **non-convex**. Weighted-sum only finds points on the convex hull and silently ghosts the rest. Epsilon-constraint sees all of them.
2. A carbon budget `ε` is something a human can actually reason about (tons of CO₂ per year, maps straight onto NDC targets). A cost-vs-emissions weight is a made-up number you cannot defend in a meeting.

Basically, weighted-sum is the "trust me bro" of multi-objective optimization. Epsilon-constraint shows its work.

Full formulation lives in [`docs/model_formulation.md`](docs/model_formulation.md).

![Baseline vs green network](outputs/maps/map_baseline.png)

## What is in the box

```
greenchain/
├── config.yaml            # every parameter and scenario lives here. zero magic numbers in the code
├── data/raw/              # the embedded seed data (demand, plants, candidate DCs)
├── data/processed/        # derived demand + distance matrices
├── src/                   # data_prep, model, epsilon_sweep, scenarios, sensitivity, analyze, viz, run_all
├── tests/                 # the analytic micro-case that keeps the model honest
├── outputs/               # pareto.csv, tax_scenarios.csv, sensitivity.csv, headline.json, charts/, maps/
└── docs/                  # assumptions, formulation, SCQA memo, insight notes
```

## Read more

- [`docs/memo_greenchain.md`](docs/memo_greenchain.md): the consulting-style SCQA memo (this is the "explain it to a director" version)
- [`docs/insight_notes.md`](docs/insight_notes.md): 5 quantified insights, each one a full sentence with a number in it
- [`docs/model_formulation.md`](docs/model_formulation.md): the actual math
- [`docs/assumptions.md`](docs/assumptions.md): 18 numbered assumptions plus a fuel-based tariff build-up, because "I made it up" is not a source

## Limitations (saying the quiet part out loud)

- **Deterministic and single-period.** No demand uncertainty, no seasonality. One year, one shot.
- **Linear transport cost.** No vehicle routing or consolidation detail.
- **Network design only.** No inventory decisions, no multi-modal choice.

None of these are bugs. They are scope lines drawn on purpose, and each one is a ready-made answer when an interviewer asks "so what would you do next?"

## If I had more time (the extension roadmap)

Multi-modal arcs, multi-period seasonal demand (hello, Ramadan spike), stochastic or robust demand, VRP-level routing, real road distances via OSRM, a service-radius constraint, and a little Streamlit app with a carbon-tax slider so you can watch the map react in real time. The bones are already config-driven, so these are additions, not rewrites.

## Where the numbers come from

Everything is simulated but sourced, not invented on a Tuesday afternoon. See `docs/assumptions.md` (A1 to A18): BPS and Jabar population data, GLEC v3.2 truck emission factors, Colliers and JLL warehouse rents, the UU HPP No. 7/2021 carbon-tax floor, and a fuel-based cross-check on the freight tariffs. Reproducible in under two minutes, and every figure in every document traces back to `outputs/headline.json`. If a number is in the memo, it came out of the model. Full stop.
