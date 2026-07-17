# GreenChain — Decarbonizing a West Java FMCG Distribution Network
**Consulting memo (draft) · SCQA · all figures from `outputs/headline.json`**

---

## 1. Executive summary
**Situation.** A home-care FMCG (~60,055 ton/yr) serves all of West Java (~50 million
people) from two plants in the eastern-Jakarta corridor and must redesign its DC network.
**Complication.** Logistics costs and a rising carbon-pricing agenda (UU HPP No. 7/2021)
pull the design in different directions at the same time.
**Question.** What is the cheapest way to cut CO₂ through network design, and does a
carbon tax change the answer?
**Answer.** For this network it barely does. The cost-optimal and greenest reachable
designs differ by only **1.78% emissions** and **0.84% cost**, and the break-even carbon
tax is **≈ Rp 5.36 million/ton** — about **180× the UU HPP floor of Rp 30,000/ton**.

Three findings:
1. The cost-optimal network costs **Rp 14.84 bn/yr** and emits **1,311 t CO₂e/yr** with 6 DCs open.
2. The greenest reachable network cuts emissions **1.78%** to **1,288 t** for **+0.84% cost** by opening one extra DC (D10) — an abatement cost of **≈ Rp 5.4 M/ton CO₂e**.
3. No carbon tax in the Rp 0–1.5 M/ton range changes the optimal design; the network would only shift at **τ ≈ Rp 5.36 M/ton**.

**Recommendation.** Keep the 6-DC cost-optimal design; do **not** re-site DCs for carbon
reasons at current or foreseeable tax levels. Direct decarbonization spend to the
**secondary distribution leg (34.5% of emissions)** and warehouse electricity instead.

---

## 2. Situation & Complication
West Java concentrates ~50 million consumers across 27 kabupaten/kota. Modern-warehouse
occupancy in Greater Jakarta reached 95.8% in Q1 2026 (Colliers), and industrial-diesel
prices have been volatile (B40 industrial diesel ~Rp 25,850/L in Jun 2026, spiking to
~Rp 30,550/L in Apr 2026), keeping transport tariffs under upward pressure. Simultaneously,
Indonesia's carbon tax (UU HPP No. 7/2021) sets a floor of Rp 30,000/ton CO₂e, floating with
the carbon exchange and slated to rise over time; Singapore is already at S$45/ton in 2026.
The firm must therefore design a network that is cheap **and** defensible on carbon.

---

## 3. Question & Approach
Three questions drive the model:
- **Q1.** How far apart are the cost-minimal and emission-minimal networks?
- **Q2.** What is the Rp/ton CO₂e avoided at the knee and across the frontier?
- **Q3.** At what carbon tax τ\* does the green design become cost-optimal?

**Approach.** A single-period deterministic MILP (2 plants → 12 candidate DCs → 27 demand
nodes) jointly represents logistics cost and CO₂e. The Pareto frontier is traced by the
**epsilon-constraint** method (min cost subject to a carbon budget), which — unlike
weighted-sum — recovers non-supported efficient points on a non-convex MILP frontier and
exposes `ε` as an interpretable carbon budget. Data are simulated but sourced; see
`docs/assumptions.md` (A1–A18).

---

## 4. Finding Q1 — the cost and green networks are almost the same
**Exhibit: `outputs/maps/map_baseline.png` vs `outputs/maps/map_green.png`.**
*Action title: "Minimizing CO₂ adds just one small DC — the two networks are 6 vs 7 sites."*

| Design | Cost (Rp bn/yr) | Emissions (t CO₂e/yr) | DCs open |
|---|---|---|---|
| Cost-optimal | 14.84 | 1,311 | D01, D07, D08, D09, D11, D12 (6) |
| Emission-min | 15.00 | 1,288 | D01, D07, D08, D09, D10, D11, D12 (7) |

The emission-minimal design merely **adds DC D10 (Jatinangor)** to shorten secondary legs
into the Bandung–Sumedang corridor. Five of six cost-optimal DCs stay open in every
frontier point — they are **no-regret sites**.

---

## 5. Finding Q2 — abatement via network design is expensive
**Exhibit: `outputs/charts/pareto.png` and `outputs/charts/mac_curve.png`.**
*Action title: "Cutting emissions 1.8% raises cost only 0.8% — but that is the whole frontier."*

The achievable frontier spans only **1.78% emissions** (4 distinct non-dominated points),
because logistics cost and CO₂ are near-collinear (both scale with distance-weighted flow).
The **marginal abatement cost exceeds the UU HPP tariff from the first ton**: even the
cheapest segment is on the order of **Rp millions per ton**, and the knee-point abatement
cost is **≈ Rp 5.4 M/ton CO₂e**. Because absolute 10/20/30% cuts are physically beyond this
network's reach, the MAC figures `mac_10/20/30` in `headline.json` are reported against the
**achievable** frontier range (10/20/30% of `E_max − E_min`), and labelled as such.

---

## 6. Finding Q3 — no realistic carbon tax moves the network
**Exhibit: `outputs/charts/tax_breakeven.png`.**
*Action title: "The optimal footprint is flat across Rp 0–1.5 M/ton; break-even is Rp 5.36 M/ton."*

Across all six tax scenarios (Rp 0; 30k; 150k; 500k; 1M; 1.5M per ton) the optimal design
does not change — the tax bill scales but the siting decision does not. The analytic
break-even is **τ\* ≈ Rp 5.36 M/ton**, ~180× the UU HPP floor. **Policy implication:** a
carbon tax alone will not redraw FMCG distribution maps in West Java; if the regulator's
goal is logistics decarbonization, complementary levers (modal shift, fleet electrification,
green-power procurement) are needed.

---

## 7. Recommendation & trigger conditions
1. **Operate the 6-DC cost-optimal network** (D01, D07, D08, D09, D11, D12).
2. **Do not re-site DCs for carbon** at any tax ≤ Rp 1.5 M/ton. Re-evaluate only if τ
   approaches **Rp 5 M/ton** or if demand grows materially.
3. **Aim decarbonization at the secondary leg (34.5% of emissions)** and warehouse energy:
   pilot larger secondary payloads / consolidation and renewable warehouse power — both cut
   the dominant emission sources without a costly network rebuild.
4. **Watch demand:** a ±20% demand swing moves total cost by roughly −13.8% / +21.0% — the
   single largest lever in the sensitivity analysis — so secure volume forecasts and
   transport-tariff contracts first.

---

## 8. Appendix
- **Formulation & epsilon-constraint rationale:** `docs/model_formulation.md`.
- **Analytic validation:** micro case (2 plants × 2 DCs × 3 nodes), optimal cost 2200,
  reproduced exactly by the production model (`tests/test_micro_case.py`).
- **Sensitivity (tornado):** `outputs/sensitivity.csv`, `outputs/charts/tornado.png` —
  demand and transport tariff are the largest cost levers; the emission factor has zero
  cost impact at τ=0 (it is not in the cost objective).
- **Limitations:** deterministic, single-period, linear transport cost, no inventory or
  multi-modal decisions. These bound the claims and define the extension roadmap.
- **Reproducibility:** `python src/run_all.py` regenerates every number here in < 2 minutes;
  all figures trace to `outputs/headline.json`.
