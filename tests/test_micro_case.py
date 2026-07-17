"""Analytic validation of the production MILP on a hand-solved micro case.

Optimal solution computed by hand: open {D1, D2}, total cost = 2200
  fixed 1000+600 = 1600
  primary  100*1 (P1->D1) + 200*1 (P2->D2) = 300
  secondary 100*1 (D1->K1) + 150*1 (D2->K2) + 50*1 (D2->K3) = 300
Alternatives: D1-only = 2450; D2-only infeasible (cap 200 < demand 300).
The model is built via the production build_model with injected data.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from model import build_model  # noqa: E402


def _micro_problem() -> dict:
    """Abstract micro instance (unit costs, zero emissions, tau=0)."""
    return {
        "plants": {"P1": 200.0, "P2": 200.0},
        "dcs": {
            "D1": {"cap": 300.0, "fixed": 1000.0, "handling": 0.0, "tier": "L"},
            "D2": {"cap": 200.0, "fixed": 600.0, "handling": 0.0, "tier": "L"},
        },
        "nodes": {"K1": 100.0, "K2": 150.0, "K3": 50.0},
        "c1": {("P1", "D1"): 1.0, ("P1", "D2"): 3.0,
               ("P2", "D1"): 3.0, ("P2", "D2"): 1.0},
        "c2": {("D1", "K1"): 1.0, ("D1", "K2"): 4.0, ("D1", "K3"): 5.0,
               ("D2", "K1"): 5.0, ("D2", "K2"): 1.0, ("D2", "K3"): 1.0},
        "e1": {k: 0.0 for k in [("P1", "D1"), ("P1", "D2"), ("P2", "D1"), ("P2", "D2")]},
        "e2": {k: 0.0 for k in [("D1", "K1"), ("D1", "K2"), ("D1", "K3"),
                                ("D2", "K1"), ("D2", "K2"), ("D2", "K3")]},
        "wvar": 0.0,
        "gfix": {"D1": 0.0, "D2": 0.0},
    }


def test_micro_case_optimal_objective():
    gm = build_model(_micro_problem(), objective="cost", tau=0.0)
    sol = gm.solve()
    assert sol["status"] == "OPTIMAL"
    assert abs(sol["cost_total"] - 2200.0) < 1e-6, sol["cost_total"]


def test_micro_case_open_dcs():
    gm = build_model(_micro_problem(), objective="cost", tau=0.0)
    sol = gm.solve()
    assert sol["open_dcs"] == ["D1", "D2"], sol["open_dcs"]
