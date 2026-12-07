"""
duel_model.py
Role-by-weapon duel model with equipment controls.

Each kill between two players holding guns is a duel the killer won (knife, grenade and Zeus kills excluded). The chance player i beats player j is modeled as
  logistic( c[role_i, weapon_i] - c[role_j, weapon_j] + g * (log equipment_i - log equipment_j) + d * (armor_i - armor_j) )
with rifler-with-rifle as the baseline (role here is AWPer or not, from the demos).
Standard errors come from resampling whole maps.

Reads work/kills.csv and work/players.csv; writes results/duel_model.csv.

Usage:
    python analysis/duel_model.py [--bootstrap 30]
"""
import argparse
import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from common import RESULTS_DIR, WORK_DIR, ensure_dirs

BASE = "Rifler with Rifle"


def cell(is_awper, weapon):
    weapon = {"SMG": "Other"}.get(weapon, weapon)
    return f"{'AWPer' if is_awper else 'Rifler'} with {weapon}"


def fit(X):
    def loss(b):
        p = 1 / (1 + np.exp(-(X @ b)))
        return -np.log(p + 1e-12).sum() + 1e-4 * b @ b, -(X * (1 - p)[:, None]).sum(0) + 2e-4 * b
    return minimize(loss, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", type=int, default=30)
    args = ap.parse_args()
    ensure_dirs()
    k = pd.read_csv(os.path.join(WORK_DIR, "kills.csv"), dtype={"attacker": str, "victim": str})
    k = k[(k.aw != "Utility") & (k.vw != "Utility")].reset_index(drop=True)   # gunfights only
    players = pd.read_csv(os.path.join(WORK_DIR, "players.csv"), dtype={"sid": str}).set_index("sid")
    awper = players.awper.to_dict()
    k["ac"] = [cell(awper.get(s, False), w) for s, w in zip(k.attacker, k.aw)]
    k["vc"] = [cell(awper.get(s, False), w) for s, w in zip(k.victim, k.vw)]
    cells = sorted((set(k.ac) | set(k.vc)) - {BASE})
    X = np.column_stack([(k.ac == c).astype(float) - (k.vc == c).astype(float) for c in cells] + [
        np.log(k.a_equip.clip(lower=200)) - np.log(k.v_equip.clip(lower=200)),
        k.a_armor.astype(float) - k.v_armor.astype(float)])
    names = cells + ["log equipment value gap", "armor vs none"]
    b = fit(X)
    maps = k["map"].values
    unique = np.unique(maps)
    groups = {m: np.where(maps == m)[0] for m in unique}
    rng = np.random.default_rng(0)
    boots = np.array([fit(X[np.concatenate([groups[m] for m in rng.choice(unique, len(unique))])])
                      for _ in range(args.bootstrap)])
    out = pd.DataFrame({"term": names, "log_odds_vs_rifler_with_rifle": b, "se": boots.std(0),
                        "duels": [int(((k.ac == c) | (k.vc == c)).sum()) if c in cells else len(k) for c in names]})
    out.to_csv(os.path.join(RESULTS_DIR, "duel_model.csv"), index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
