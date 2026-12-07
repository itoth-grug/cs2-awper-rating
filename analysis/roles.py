"""
roles.py
Assigns each player a role:
  AWPer  - at least AWP_SHARE of their kills with the AWP (measured from the demos)
  IGL    - listed as team captain on Liquipedia during the sample period (needs the squad data
           from fetch_endpoint.py in ./data_squads); takes precedence over AWPer
  Rifler - everyone else

Writes work/players.csv.

Usage:
    python analysis/roles.py [--igl-from 2026-09-01] [--igl-to 2026-12-31]
"""
import argparse
import datetime as dt
import glob
import json
import os

import pandas as pd

from common import WORK_DIR, ensure_dirs

AWP_SHARE = 0.20
SQUADS = "data_squads"


def captains(start, end):
    names = set()
    for f in glob.glob(os.path.join(SQUADS, "*.json")):
        for s in json.load(open(f, encoding="utf-8")).get("result", []):
            if s.get("role") != "Captain" or not s.get("joindate") or s["joindate"].startswith("0000"):
                continue
            joined = dt.date.fromisoformat(s["joindate"])
            left = s.get("leavedate") or ""
            left = dt.date.fromisoformat(left) if left and not left.startswith("0000") else dt.date(2100, 1, 1)
            if joined <= end and left >= start:
                for k in ("link", "id", "name"):
                    if s.get(k):
                        names.add(str(s[k]).replace("_", " ").lower())
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--igl-from", default="2026-09-01")
    ap.add_argument("--igl-to", default="2026-12-31")
    args = ap.parse_args()
    ensure_dirs()
    kills = pd.read_csv(os.path.join(WORK_DIR, "kills.csv"), dtype={"attacker": str, "victim": str})
    pr = pd.read_csv(os.path.join(WORK_DIR, "player_rounds.csv"), dtype={"sid": str})
    pr["core_map"] = pr["map"].str.replace(r"__.*", "", regex=True).str.replace(r"-p\d$", "", regex=True)
    players = pr.groupby("sid").agg(name=("name", "last"), maps=("core_map", "nunique"), rounds=("round", "size"))
    k = kills.groupby("attacker").agg(kills=("aw", "size"), awp_kills=("aw", lambda w: (w == "AWP").sum()))
    players = players.join(k).fillna({"kills": 0, "awp_kills": 0})
    players["awp_share"] = players.awp_kills / players.kills.clip(lower=1)
    caps = captains(dt.date.fromisoformat(args.igl_from), dt.date.fromisoformat(args.igl_to))
    players["awper"] = players.awp_share >= AWP_SHARE
    players["igl"] = players.name.str.lower().isin(caps)
    players["role"] = players.apply(lambda r: "IGL" if r.igl else ("AWPer" if r.awper else "Rifler"), axis=1)
    players.to_csv(os.path.join(WORK_DIR, "players.csv"))
    if not caps:
        print(f"Note: no captain data found in ./{SQUADS}; no players marked as IGL.")
    print(players.role.value_counts().to_string())


if __name__ == "__main__":
    main()
