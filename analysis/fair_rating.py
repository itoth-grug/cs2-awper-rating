"""
fair_rating.py
The situation- and weapon-adjusted ("fair") rating.

Every kill is a fight seen from both sides. Each player's chance of winning that fight is taken
as the average for the same side and bomb phase, the same kind of fight (holding vs a mover,
moving into a holder, mutual, or catching an unaware opponent), their own weapon and their
opponent's weapon, with thin groups shrunk toward broader ones.

Ratings (per 100 rounds unless noted):
  fair_duel      wins above expected
  margin         95% margin of error on fair_duel
  fair_value     wins above expected, each weighted by how much the fight swung the round (pts of round-win probability per round)
  credited_value fair_value with each kill's value shared by damage, flash assists and trades
  role_relative  fair_duel minus the average of the player's role (AWPer, IGL, Rifler)

Reads work/kills_valued.csv, work/players.csv and work/player_rounds.csv; writes
results/ranking.csv and results/rating_summary.txt.

Usage:
    python analysis/fair_rating.py [--min-maps 20]
"""
import argparse
import collections
import os

import numpy as np
import pandas as pd

from common import RESULTS_DIR, WORK_DIR, ensure_dirs

SHRINK = 30  # fights' worth of weight given to the broader group when estimating a narrow one


def fight_rows(k):
    """Two rows per classified kill: the killer's view (won) and the victim's view (lost)."""
    k = k[k.a_fight.notna()].copy()
    phase = np.where(k.before_pl == 1, "post", "pre")
    win = pd.DataFrame(dict(kill=k.index, sid=k.attacker, side=k.aside, phase=phase, fight=k.a_fight,
                            w=k.aw, wo=k.vw, won=1, swing=k.swing, map=k["map"]))
    lose = pd.DataFrame(dict(kill=k.index, sid=k.victim, side=k.vside, phase=phase, fight=k.v_fight,
                             w=k.vw, wo=k.aw, won=0, swing=k.swing, map=k["map"]))
    return pd.concat([win, lose], ignore_index=True)


def expected(F):
    F["k_broad"] = F.fight
    F["k_mid"] = F.fight + "|" + F.w + "|" + F.wo
    F["k_fine"] = F.phase + "|" + F.side + "|" + F.k_mid

    def shrunk(key, prior):
        g = F.groupby(key).won.agg(["sum", "count"])
        pr = F.groupby(key)[prior].first()
        return (g["sum"] + SHRINK * pr) / (g["count"] + SHRINK)

    F["p_broad"] = F.groupby("k_broad").won.transform("mean")
    F["p_mid"] = F.k_mid.map(shrunk("k_mid", "p_broad"))
    F["p_exp"] = F.k_fine.map(shrunk("k_fine", "p_mid"))
    return F


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-maps", type=int, default=20)
    args = ap.parse_args()
    ensure_dirs()
    k = pd.read_csv(os.path.join(WORK_DIR, "kills_valued.csv"), dtype={"attacker": str, "victim": str})
    players = pd.read_csv(os.path.join(WORK_DIR, "players.csv"), dtype={"sid": str}).set_index("sid")
    pr = pd.read_csv(os.path.join(WORK_DIR, "player_rounds.csv"), dtype={"sid": str})
    F = expected(fight_rows(k))
    F["over"] = F.won - F.p_exp
    F["over_v"] = F.over * F.swing * 2
    F["var"] = F.p_exp * (1 - F.p_exp)

    # credited value: the winner's over-value for each kill is shared by the kill's credit shares
    credit = collections.defaultdict(float)
    for sid, v in F[F.won == 0].groupby("sid").over_v.sum().items():
        credit[sid] += v
    winners = F[F.won == 1].set_index("kill").over_v
    for idx, val in winners.items():
        for part in str(k.at[idx, "shares"]).split(";"):
            sid, w = part.rsplit(":", 1)
            credit[sid] += float(w) * val

    agg = F.groupby("sid").agg(wins=("won", "sum"), exp=("p_exp", "sum"), var=("var", "sum"), over_v=("over_v", "sum"))
    raw = k.groupby("attacker").value.sum().sub(k.groupby("victim").swing.sum(), fill_value=0)
    kd = k.groupby("attacker").size().sub(k.groupby("victim").size(), fill_value=0)
    out = players.join(agg, how="inner")
    out = out[out.maps >= args.min_maps].copy()
    r = out.rounds
    out["fair_duel"] = (out.wins - out.exp) / r * 100
    out["margin"] = 1.96 * np.sqrt(out["var"]) / r * 100
    out["fair_value"] = out.over_v / r * 100
    out["credited_value"] = [credit.get(s, 0) / r[s] * 100 for s in out.index]
    out["kill_death_margin"] = [kd.get(s, 0) / r[s] for s in out.index]
    out["raw_value"] = [raw.get(s, 0) / r[s] * 100 for s in out.index]
    out["role_relative"] = out.fair_duel - out.groupby("role").fair_duel.transform("mean")
    out["verdict"] = np.where(out.fair_duel - out.margin > 0, "Clearly above average",
                              np.where(out.fair_duel + out.margin < 0, "Clearly below average", "Within noise of average"))
    for c in ("fair_duel", "fair_value", "credited_value", "kill_death_margin", "raw_value"):
        out[f"rank_{c}"] = out[c].rank(ascending=False, method="min").astype(int)
    out["rank_within_role"] = out.groupby("role").fair_duel.rank(ascending=False, method="min").astype(int)
    out = out.sort_values("fair_duel", ascending=False)
    cols = ["rank_fair_duel", "name", "role", "maps", "rounds", "fair_duel", "margin", "verdict", "fair_value",
            "credited_value", "role_relative", "rank_within_role", "rank_kill_death_margin", "rank_raw_value", "awp_share"]
    out[cols].round(3).to_csv(os.path.join(RESULTS_DIR, "ranking.csv"))

    # split-half reliability: maps alternately assigned, split demos of one map kept together
    core = F["map"].str.replace(r"__.*", "", regex=True).str.replace(r"-p\d$", "", regex=True)
    half = core.map({m: i % 2 for i, m in enumerate(sorted(core.unique()))})
    pr_core = pr["map"].str.replace(r"__.*", "", regex=True).str.replace(r"-p\d$", "", regex=True)
    pr_half = pr_core.map({m: i % 2 for i, m in enumerate(sorted(core.unique()))})
    rounds_half = pr.assign(h=pr_half).groupby(["sid", "h"]).size().unstack(fill_value=0)
    wins_half = F.assign(h=half).groupby(["sid", "h"]).apply(lambda g: (g.won - g.p_exp).sum()).unstack(fill_value=0)
    keep = rounds_half[(rounds_half[0] >= 150) & (rounds_half[1] >= 150)].index.intersection(wins_half.index)
    a, b = wins_half.loc[keep, 0] / rounds_half.loc[keep, 0], wins_half.loc[keep, 1] / rounds_half.loc[keep, 1]
    rel = np.corrcoef(a, b)[0, 1]

    roles = out.groupby("role").fair_duel.agg(["size", "mean"]).round(2)
    summary = [f"Players ranked: {len(out)} (at least {args.min_maps} maps)",
               f"Clearly above average: {(out.verdict == 'Clearly above average').sum()}, clearly below: {(out.verdict == 'Clearly below average').sum()}",
               f"Median margin of error: +/-{out.margin.median():.1f} wins per 100 rounds",
               f"Split-half reliability of fair_duel ({len(keep)} players with 150+ rounds per half): {rel:.2f} (full sample {2 * rel / (1 + rel):.2f})",
               "", "Average fair_duel by role:", roles.to_string()]
    open(os.path.join(RESULTS_DIR, "rating_summary.txt"), "w").write("\n".join(summary) + "\n")
    print("\n".join(summary))
    print("\nTop 10:")
    print(out[["name", "role", "maps", "fair_duel", "margin", "verdict"]].head(10).round(1).to_string())


if __name__ == "__main__":
    main()
