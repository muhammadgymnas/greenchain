"""End-to-end pipeline runner.

Order: prepare -> epsilon sweep -> tax scenarios -> sensitivity -> analyze -> viz.
Every solve is logged to outputs/run_log.csv (Rule #7). Target < 15 min (< 2 min real).
"""
from __future__ import annotations

import os
import sys
import time

import yaml

sys.path.insert(0, os.path.dirname(__file__))

import epsilon_sweep  # noqa: E402
import model  # noqa: E402
import scenarios  # noqa: E402
import sensitivity  # noqa: E402
import viz  # noqa: E402
from analyze import analyze  # noqa: E402
from data_prep import prepare  # noqa: E402


def main() -> None:
    with open("config.yaml") as fh:
        cfg = yaml.safe_load(fh)
    os.makedirs(cfg["paths"]["outputs"], exist_ok=True)
    model.set_log(os.path.join(cfg["paths"]["outputs"], "run_log.csv"), reset=True)

    t0 = time.time()
    timings: list[tuple[str, float]] = []

    def stage(name, fn):
        s = time.time()
        fn()
        timings.append((name, time.time() - s))

    data = prepare(cfg)
    stage("epsilon_sweep", lambda: epsilon_sweep.main(cfg, data))
    stage("scenarios", lambda: scenarios.main(cfg, data))
    stage("sensitivity", lambda: sensitivity.main(cfg, data))
    stage("analyze", lambda: analyze(cfg, data))
    stage("viz", lambda: viz.make_all(cfg, data))

    print("\n=== run_all timing ===")
    for name, dt in timings:
        print(f"  {name:16s} {dt:6.2f}s")
    print(f"  {'TOTAL':16s} {time.time() - t0:6.2f}s")


if __name__ == "__main__":
    main()
