"""MILP core: build the multi-objective network-design model.

Two objectives are supported on the same feasible region:
  * cost  (min C, optionally with a carbon-tax term tau/1000 * E)
  * emission (min E)

The epsilon-constraint method sweeps a carbon budget ``E <= epsilon`` while
minimising cost, tracing the Pareto frontier. See ``docs/model_formulation.md``.

Unit contract (see docs/assumptions.md, E.0):
  mass=ton, distance=km, emission internal=kg CO2e, money=Rp,
  tau input=Rp/ton CO2e, applied in objective as (tau/1000)*E_kg.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from typing import Any, Optional

import gurobipy as gp
from gurobipy import GRB

VAR_LIMIT = 2000
CONSTR_LIMIT = 2000

# Every solve appends runtime & MIP gap here when a log path is set (Rule #7).
LOG_PATH: Optional[str] = None
_LOG_HEADER = ["tag", "status", "runtime_s", "mip_gap", "n_var", "n_constr"]


def set_log(path: Optional[str], reset: bool = True) -> None:
    """Point the solve logger at ``path``; ``reset`` truncates with a header."""
    global LOG_PATH
    LOG_PATH = path
    if path and reset:
        with open(path, "w", newline="") as fh:
            csv.writer(fh).writerow(_LOG_HEADER)


def _log_solve(tag: str, sol: dict[str, Any], nv: int, nc: int) -> None:
    if LOG_PATH:
        with open(LOG_PATH, "a", newline="") as fh:
            csv.writer(fh).writerow([tag, sol["status"], sol["runtime"],
                                     sol["mip_gap"], nv, nc])


# --------------------------------------------------------------------------- #
# Problem construction (config-driven; no hard-coded numbers)
# --------------------------------------------------------------------------- #
def build_problem(data: dict[str, Any], cfg: dict[str, Any], *,
                  demand_mult: float = 1.0, tariff_mult: float = 1.0,
                  ef_mult: float = 1.0, fixed_mult: float = 1.0) -> dict[str, Any]:
    """Convert prepared data + config into a normalized problem dict.

    Multipliers support one-at-a-time sensitivity analysis (default 1.0 = base).
    All cost/emission coefficients per ton are precomputed here.
    """
    t1 = cfg["transport"]["primary"]["tariff_idr_per_ton_km"] * tariff_mult
    t2 = cfg["transport"]["secondary"]["tariff_idr_per_ton_km"] * tariff_mult
    ef1 = cfg["transport"]["primary"]["ef_kg_co2e_per_ton_km"] * ef_mult
    ef2 = cfg["transport"]["secondary"]["ef_kg_co2e_per_ton_km"] * ef_mult

    grid_ef = cfg["warehouse_emissions"]["grid_ef_kg_co2_per_kwh"]
    kwh_per_ton = cfg["warehouse_emissions"]["kwh_per_ton_throughput"]
    base_kwh = cfg["warehouse_emissions"]["base_kwh_per_open_dc"]
    wvar = kwh_per_ton * grid_ef  # kg CO2e per ton throughput

    plants = {r.plant_id: float(r.capacity_ton_yr) for r in data["plants"].itertuples()}
    nodes = {r.node_id: float(r.demand_ton) * demand_mult for r in data["demand"].itertuples()}

    dcs: dict[str, dict[str, float]] = {}
    gfix: dict[str, float] = {}
    for r in data["dcs"].itertuples():
        dcs[r.dc_id] = {
            "cap": float(r.capacity_ton_yr),
            "fixed": float(r.fixed_cost_idr_yr) * fixed_mult,
            "handling": float(r.handling_idr_ton),
            "tier": r.tier,
        }
        gfix[r.dc_id] = base_kwh[r.tier] * grid_ef  # kg CO2e per open DC per year

    d1 = {(r.plant_id, r.dc_id): float(r.dist_km) for r in data["dist_plant_dc"].itertuples()}
    d2 = {(r.dc_id, r.node_id): float(r.dist_km) for r in data["dist_dc_node"].itertuples()}

    c1 = {k: t1 * dist for k, dist in d1.items()}
    c2 = {k: t2 * dist for k, dist in d2.items()}
    e1 = {k: ef1 * dist for k, dist in d1.items()}
    e2 = {k: ef2 * dist for k, dist in d2.items()}

    return {
        "plants": plants, "dcs": dcs, "nodes": nodes,
        "c1": c1, "c2": c2, "e1": e1, "e2": e2,
        "wvar": wvar, "gfix": gfix,
    }


# --------------------------------------------------------------------------- #
# Gurobi model
# --------------------------------------------------------------------------- #
@dataclass
class GreenModel:
    """Wrapper holding the Gurobi model and its decision handles."""
    model: gp.Model
    y: dict
    x: dict
    w: dict
    cost_no_tax: gp.LinExpr
    emissions: gp.LinExpr
    problem: dict[str, Any]
    tau: float
    eps_constr: Optional[Any] = field(default=None)

    def counts(self) -> tuple[int, int]:
        self.model.update()
        return self.model.NumVars, self.model.NumConstrs

    def solve(self, tag: str = "") -> dict[str, Any]:
        """Optimize (with license guard), log the solve, and return the solution."""
        nv, nc = self.counts()
        assert nv < VAR_LIMIT, f"variables {nv} >= {VAR_LIMIT} (license guard)"
        assert nc < CONSTR_LIMIT, f"constraints {nc} >= {CONSTR_LIMIT} (license guard)"
        self.model.optimize()
        sol = self.extract()
        _log_solve(tag, sol, nv, nc)
        return sol

    def emission_breakdown(self) -> dict[str, float]:
        """Decompose emissions (kg) of the current solution by source leg."""
        p = self.problem
        primary = sum(p["e1"][i, j] * self.x[i, j].X for (i, j) in self.x)
        secondary = sum(p["e2"][j, k] * self.w[j, k].X for (j, k) in self.w)
        wh_var = sum(p["wvar"] * self.w[j, k].X for (j, k) in self.w)
        wh_fixed = sum(p["gfix"][j] * self.y[j].X for j in self.y)
        return {
            "primary_transport": primary,
            "secondary_transport": secondary,
            "warehouse_variable": wh_var,
            "warehouse_fixed": wh_fixed,
        }

    def extract(self) -> dict[str, Any]:
        m = self.model
        status = m.Status
        status_name = {GRB.OPTIMAL: "OPTIMAL", GRB.TIME_LIMIT: "TIME_LIMIT",
                       GRB.INFEASIBLE: "INFEASIBLE"}.get(status, str(status))
        sol: dict[str, Any] = {
            "status": status_name,
            "runtime": round(m.Runtime, 3),
            "mip_gap": round(m.MIPGap, 6) if m.SolCount > 0 else None,
        }
        if m.SolCount == 0:
            sol.update({"cost_total": None, "cost_wo_tax": None, "E_kg": None,
                        "open_dcs": [], "flows": {}})
            return sol
        e_val = self.emissions.getValue()
        c_no_tax = self.cost_no_tax.getValue()
        sol.update({
            "cost_total": c_no_tax + (self.tau / 1000.0) * e_val,
            "cost_wo_tax": c_no_tax,
            "E_kg": e_val,
            "open_dcs": sorted(j for j, v in self.y.items() if v.X > 0.5),
            "flows": {"x": {k: v.X for k, v in self.x.items() if v.X > 1e-6},
                      "w": {k: v.X for k, v in self.w.items() if v.X > 1e-6}},
        })
        return sol


def build_model(problem: dict[str, Any], *, objective: str = "cost",
                epsilon: Optional[float] = None, tau: float = 0.0,
                mip_gap: float = 0.005, time_limit: float = 120.0,
                fix_open: Optional[list[str]] = None) -> GreenModel:
    """Build the MILP for the given normalized ``problem``.

    objective: 'cost' minimises C (+ tau term); 'emission' minimises E.
    epsilon:   if set, adds the carbon-budget constraint E <= epsilon.
    fix_open:  if set, forces exactly this set of DCs open (for break-even calc).
    """
    plants, dcs, nodes = problem["plants"], problem["dcs"], problem["nodes"]
    c1, c2, e1, e2 = problem["c1"], problem["c2"], problem["e1"], problem["e2"]
    wvar, gfix = problem["wvar"], problem["gfix"]

    m = gp.Model("greenchain")
    m.setParam("OutputFlag", 0)
    m.setParam("MIPGap", mip_gap)
    m.setParam("TimeLimit", time_limit)
    m.setParam("Seed", 42)

    y = {j: m.addVar(vtype=GRB.BINARY, name=f"y[{j}]") for j in dcs}
    x = {(i, j): m.addVar(lb=0.0, name=f"x[{i},{j}]") for i in plants for j in dcs}
    w = {(j, k): m.addVar(lb=0.0, name=f"w[{j},{k}]") for j in dcs for k in nodes}

    # (1) demand satisfaction
    for k in nodes:
        m.addConstr(gp.quicksum(w[j, k] for j in dcs) == nodes[k], name=f"demand[{k}]")
    # (2) flow balance at each DC
    for j in dcs:
        m.addConstr(gp.quicksum(x[i, j] for i in plants)
                    == gp.quicksum(w[j, k] for k in nodes), name=f"balance[{j}]")
    # (3) DC capacity + open linkage
    for j in dcs:
        m.addConstr(gp.quicksum(w[j, k] for k in nodes) <= dcs[j]["cap"] * y[j],
                    name=f"cap_dc[{j}]")
    # (4) plant capacity
    for i in plants:
        m.addConstr(gp.quicksum(x[i, j] for j in dcs) <= plants[i], name=f"cap_plant[{i}]")

    if fix_open is not None:
        fixed = set(fix_open)
        for j in dcs:
            m.addConstr(y[j] == (1 if j in fixed else 0), name=f"fix[{j}]")

    throughput = {j: gp.quicksum(w[j, k] for k in nodes) for j in dcs}
    emissions = (gp.quicksum(e1[i, j] * x[i, j] for i in plants for j in dcs)
                 + gp.quicksum(e2[j, k] * w[j, k] for j in dcs for k in nodes)
                 + gp.quicksum(wvar * throughput[j] for j in dcs)
                 + gp.quicksum(gfix[j] * y[j] for j in dcs))
    cost_no_tax = (gp.quicksum(dcs[j]["fixed"] * y[j] for j in dcs)
                   + gp.quicksum(c1[i, j] * x[i, j] for i in plants for j in dcs)
                   + gp.quicksum(c2[j, k] * w[j, k] for j in dcs for k in nodes)
                   + gp.quicksum(dcs[j]["handling"] * throughput[j] for j in dcs))

    eps_constr = None
    if epsilon is not None:
        eps_constr = m.addConstr(emissions <= epsilon, name="carbon_budget")

    if objective == "emission":
        m.setObjective(emissions, GRB.MINIMIZE)
    else:
        m.setObjective(cost_no_tax + (tau / 1000.0) * emissions, GRB.MINIMIZE)

    return GreenModel(model=m, y=y, x=x, w=w, cost_no_tax=cost_no_tax,
                      emissions=emissions, problem=problem, tau=tau, eps_constr=eps_constr)
