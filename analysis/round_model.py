"""
round_model.py
Fits the round-win model and values every kill by how much it changed the round.

Model: logistic regression of the T side's chance of winning the round on
  - a separate baseline for every combination of players alive (T, CT) before and after the plant,
  - the log ratio of T to CT equipment value,
  - round time left before the plant, and fuse time left after it (interacted with CTs alive).

Reads work/states.csv and work/kills.csv; writes work/kills_valued.csv (adds p_before, p_after,
swing = size of the change, value = change in the killer's team's win probability) and
results/round_model.txt.

Usage:
    python analysis/round_model.py
"""
import json
import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from common import RESULTS_DIR, WORK_DIR, ensure_dirs


class RoundModel:
    def __init__(self, states):
        s = states[(states.aT > 0) & (states.aC > 0)]
        self.cells = sorted({(int(a), int(c), int(p)) for a, c, p in zip(s.aT, s.aC, s.pl)})
        self.index = {c: i for i, c in enumerate(self.cells)}
        X, y = self.design(s), s.winT.values.astype(float)

        def loss(b):
            p = 1 / (1 + np.exp(-(X @ b)))
            return -(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)).sum() + 0.5 * b @ b, X.T @ (p - y) + b

        self.b = minimize(loss, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x

    def design(self, s):
        X = np.zeros((len(s), len(self.cells) + 4))
        for j, (a, c, p) in enumerate(zip(s.aT, s.aC, s.pl)):
            i = self.index.get((int(a), int(c), int(p)))
            if i is not None:
                X[j, i] = 1
        pl, tl = s.pl.values, s.tl.values
        X[:, -4] = np.log((s.eT.values + 500) / (s.eC.values + 500))
        X[:, -3] = (1 - pl) * (tl - 0.5)
        X[:, -2] = pl * (tl - 0.5)
        X[:, -1] = pl * (tl - 0.5) * (s.aC.values - 2)
        return X

    def predict(self, s):
        """P(T wins) for a frame of states; a side with nobody alive has already lost."""
        p = 1 / (1 + np.exp(-(self.design(s) @ self.b)))
        p = np.where(s.aC.values == 0, 1.0, p)
        return np.where(s.aT.values == 0, 0.0, p)


def main():
    ensure_dirs()
    states = pd.read_csv(os.path.join(WORK_DIR, "states.csv"))
    kills = pd.read_csv(os.path.join(WORK_DIR, "kills.csv"), dtype={"attacker": str, "victim": str})
    model = RoundModel(states)
    get = lambda prefix: kills[[f"{prefix}_{k}" for k in ("aT", "aC", "eT", "eC", "pl", "tl")]].set_axis(
        ["aT", "aC", "eT", "eC", "pl", "tl"], axis=1)
    kills["p_before"], kills["p_after"] = model.predict(get("before")), model.predict(get("after"))
    change = kills.p_after - kills.p_before
    kills["swing"] = change.abs()
    kills["value"] = np.where(kills.aside == "T", change, -change)
    kills.to_csv(os.path.join(WORK_DIR, "kills_valued.csv"), index=False)

    lines = ["Round-win model (log-odds for the T side)",
             f"  equipment ratio (log T/CT): {model.b[-4]:+.3f}",
             f"  time left before plant:     {model.b[-3]:+.3f}",
             f"  fuse left after plant:      {model.b[-2]:+.3f}",
             f"  fuse left x CTs alive:      {model.b[-1]:+.3f}", "",
             "Even fights after the plant, equal equipment: T win probability"]
    for a, c in ((1, 1), (2, 2), (1, 2)):
        row = lambda tl: pd.DataFrame([dict(aT=a, aC=c, eT=4000 * a, eC=4000 * c, pl=1, tl=tl)])
        vals = [model.predict(row(t))[0] for t in (1.0, 0.5, 0.15)]
        lines.append(f"  {a}v{c}: {vals[0]:.2f} with 40s left, {vals[1]:.2f} with 20s, {vals[2]:.2f} with 6s")
    open(os.path.join(RESULTS_DIR, "round_model.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
