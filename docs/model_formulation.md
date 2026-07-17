# Model Formulation — GreenChain

A single-period, deterministic **multi-objective mixed-integer linear program (MILP)**
for green distribution-network design. It jointly considers logistics cost and
CO₂e emissions over a 1-year horizon.

## Sets
| Symbol | Meaning | Size |
|---|---|---|
| `I` | existing plants (fixed) | 2 |
| `J` | candidate distribution centers (open/close) | 12 |
| `K` | demand nodes (kab/kota Jawa Barat) | 27 |

## Parameters
| Symbol | Meaning | Unit |
|---|---|---|
| `d_k` | annual demand of node k | ton |
| `CapP_i` | plant capacity | ton |
| `CapD_j` | DC capacity | ton |
| `f_j` | fixed cost to open DC j | Rp/yr |
| `h_j` | handling cost at DC j | Rp/ton |
| `L1_ij` | distance plant i → DC j | km |
| `L2_jk` | distance DC j → node k | km |
| `t1, t2` | transport tariff (primary, secondary) | Rp/ton-km |
| `ef1, ef2` | emission factor (primary, secondary) | kg CO₂e/ton-km |
| `w_var` | warehouse variable emission `= kwh_per_ton × grid_ef` | kg CO₂e/ton |
| `gfix_j` | warehouse base emission `= base_kwh(tier_j) × grid_ef` | kg CO₂e/yr |
| `τ` | carbon tax | Rp/ton CO₂e |

Cost/emission coefficients per ton are precomputed: `cP_ij = t1·L1_ij`,
`cD_jk = t2·L2_jk`, `eP_ij = ef1·L1_ij`, `eD_jk = ef2·L2_jk`.

## Decision variables
```
y_j ∈ {0,1}   1 if DC j is opened
x_ij ≥ 0      tons shipped plant i → DC j
w_jk ≥ 0      tons shipped DC j → node k
```

## Emissions expression (kg CO₂e)
```
E = Σ_ij eP_ij·x_ij + Σ_jk eD_jk·w_jk + Σ_j w_var·(Σ_k w_jk) + Σ_j gfix_j·y_j
```

## Cost expression (Rp)
```
C = Σ_j f_j·y_j + Σ_ij cP_ij·x_ij + Σ_jk cD_jk·w_jk + Σ_j h_j·(Σ_k w_jk) + (τ/1000)·E
```
The carbon term uses `(τ/1000)·E` because `τ` is Rp/**ton** while `E` is in **kg**
(unit contract, see `assumptions.md`).

## Objectives
- **Cost mode:** `min C` (optionally with the carbon term when `τ > 0`).
- **Emission mode:** `min E` (with `τ = 0`).

## Constraints
```
(1) Σ_j w_jk = d_k              ∀k    demand satisfaction
(2) Σ_i x_ij = Σ_k w_jk         ∀j    flow balance at each DC
(3) Σ_k w_jk ≤ CapD_j · y_j     ∀j    DC capacity + open linkage
(4) Σ_j x_ij ≤ CapP_i           ∀i    plant capacity
(5) E ≤ ε                              carbon budget (epsilon-constraint mode)
```

Model size at full scale: **360 variables, 53 constraints** — well below the
free `gurobipy` limit of 2000/2000 (asserted before every solve).

## Multi-objective method: epsilon-constraint (not weighted-sum)
1. Solve `min C` (τ=0) → `(C₀, E_max)`.
2. Solve `min E` → `(C_max, E_min)`.
3. Sweep `ε` over `linspace(E_min, E_max, 15)`, solving `min C s.t. E ≤ ε` at each.

**Why epsilon-constraint:**
1. A MILP's Pareto frontier is generally **non-convex**; weighted-sum scalarisation
   can only recover *supported* (convex-hull) points and silently skips
   non-supported efficient points.
2. `ε` has a direct business meaning — a **carbon budget** (ton CO₂e/yr) — whereas
   a cost-vs-emission weight is arbitrary and hard to defend to a stakeholder.
3. The budget interpretation maps cleanly onto regulatory targets (e.g. NDC caps).

## Analytic validation (micro case)
The production `build_model` is exercised on a hand-solved 2-plant × 2-DC × 3-node
instance in `tests/test_micro_case.py`. Optimal by hand: open {D1, D2}, total cost
**2200** (fixed 1600 + primary 300 + secondary 300); D1-only = 2450, D2-only
infeasible. The test asserts status OPTIMAL, objective = 2200, y = (1, 1).

## Result note (this dataset)
With the seed geography, logistics cost and CO₂ are **near-collinear** (both scale
with distance-weighted flow), so the achievable frontier spans only ~1.8% emissions
across 4 distinct non-dominated configurations. This is a genuine, defensible finding
— not a degenerate model — and drives the policy insight in the memo.
