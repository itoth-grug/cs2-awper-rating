"""
build_dataset.py
Builds analysis tables from the CSVs in ./parsed (made by the parse_*.py scripts).

Writes to ./work:
  kills.csv          one row per kill between opponents: round state before and after,
                     weapons, equipment, fight type for both players, and credit shares
  states.csv         every game state (round start and after each death) with the round winner,
                     used to fit the round-win model
  player_rounds.csv  one row per player per round: side and whether they survived

Credit shares split each kill's value: the killer keeps half, the other half goes by damage dealt
to the victim that round; a flash assist takes 15%; a teammate whose death is traded within
TRADE_SECONDS receives TRADE_SHARE of the trade kill, reduced by any damage share they already
have so no contribution is credited twice. Shares always sum to 1.

Usage:
    python analysis/build_dataset.py
"""
import bisect
import collections
import glob
import math
import os

import numpy as np
import pandas as pd

from common import (FUSE_SECONDS, ID_COLS, ROUND_SECONDS, TICKRATE, WORK_DIR, ensure_dirs,
                    live_windows, weapon_class)

PARSED = "parsed"
TRADE_SECONDS = 5
TRADE_SHARE = 0.25
FLASH_SHARE = 0.15
MOVING_SPEED = 60      # units per second over the quarter second before a kill
FACING_DEGREES = 30    # victim facing the killer within this angle counts as aware


def read(path, **kw):
    return pd.read_csv(path, **kw) if os.path.exists(path) else None


def fight_types(pos, shots, killer, victim, tick):
    """Classify a kill from each player's point of view, or None if positions are missing."""
    def speed(sid):
        a, b = pos.get((tick - 16, sid)), pos.get((tick, sid))
        return None if a is None or b is None else math.hypot(b[0] - a[0], b[1] - a[1]) / 0.25

    sk, sv = speed(killer), speed(victim)
    v, k = pos.get((tick - 8, victim)), pos.get((tick - 8, killer))
    if sk is None or sv is None or v is None or k is None:
        return None, None
    bearing = math.degrees(math.atan2(k[1] - v[1], k[0] - v[0]))
    off = abs((bearing - v[2] + 180) % 360 - 180)
    fired = False
    arr = shots.get(victim)
    if arr is not None:
        i = bisect.bisect_left(arr, tick - TICKRATE)
        fired = i < len(arr) and arr[i] <= tick
    if not (off <= FACING_DEGREES or fired):
        return "vs unaware", "unaware"
    if sk < MOVING_SPEED <= sv:
        return "holding vs mover", "moving into holder"
    if sv < MOVING_SPEED <= sk:
        return "moving into holder", "holding vs mover"
    return "mutual", "mutual"


def credit_shares(kill, damage, prior_kills):
    """Credit shares for one kill (dict player -> share, summing to 1)."""
    shares = collections.defaultdict(float)
    shares[kill["attacker"]] += 0.5
    dealt = collections.defaultdict(float)
    for t, a, h in damage.get(kill["victim"], []):
        if kill["start"] <= t <= kill["tick"]:
            dealt[a] += h
    total = sum(dealt.values())
    if total > 0:
        for a, h in dealt.items():
            shares[a] += 0.5 * h / total
    else:
        shares[kill["attacker"]] += 0.5
    if kill["flash"] and kill["assister"] and kill["assister"] != kill["attacker"]:
        for a in list(shares):
            shares[a] *= 1 - FLASH_SHARE
        shares[kill["assister"]] += FLASH_SHARE
    for prev in reversed(prior_kills):
        if kill["tick"] - prev["tick"] > TRADE_SECONDS * TICKRATE:
            break
        if prev["attacker"] == kill["victim"] and prev["vside"] == kill["aside"]:
            traded = prev["victim"]
            have = shares.get(traded, 0.0)
            extra = max(TRADE_SHARE - have, 0.0)
            if extra > 0:
                for a in list(shares):
                    if a != traded:
                        shares[a] *= (1 - have - extra) / (1 - have)
                shares[traded] = have + extra
            break
    return shares


def main():
    ensure_dirs()
    bases = sorted(os.path.basename(f)[:-10] for f in glob.glob(os.path.join(PARSED, "*_kills.csv")))
    if not bases:
        raise SystemExit("No parsed demos found in ./parsed. Run the parse_*.py scripts first.")
    kill_rows, state_rows, pr_rows = [], [], []
    for n, base in enumerate(bases, 1):
        p = lambda s: os.path.join(PARSED, f"{base}_{s}.csv")
        kills, rounds = read(p("kills"), dtype=ID_COLS), read(p("rounds"))
        equip, damage_df = read(p("equip"), dtype=ID_COLS), read(p("damage"), dtype=ID_COLS)
        bomb, posdf, shotdf = read(p("bomb")), read(p("positions"), dtype=ID_COLS), read(p("shots"), dtype={"user_steamid": str})
        if kills is None or rounds is None or equip is None:
            continue
        rounds = rounds[~rounds["is_warmup_period"].astype(str).eq("True")]
        pos = {} if posdf is None else {(int(t), s): (x, y, yaw) for t, s, x, y, yaw in
                                        zip(posdf.tick, posdf.steamid, posdf.X, posdf.Y, posdf.get("yaw", posdf.X * 0))}
        shots = collections.defaultdict(list)
        if shotdf is not None:
            for t, s in zip(shotdf.tick, shotdf.user_steamid):
                shots[s].append(int(t))
        shots = {k: sorted(v) for k, v in shots.items()}
        damage = collections.defaultdict(list)
        if damage_df is not None:
            d = damage_df[damage_df.attacker_steamid.notna() & (damage_df.attacker_team_num != damage_df.user_team_num)]
            for t, a, v, h in zip(d.tick, d.attacker_steamid, d.user_steamid, d.dmg_health):
                damage[v].append((int(t), a, min(h, 100)))
        for rid, (start, end) in enumerate(live_windows(equip, rounds)):
            rr = rounds[(rounds.tick >= start) & (rounds.tick <= end)]
            if not len(rr) or rr.winner.iloc[0] not in ("T", "CT"):
                continue
            win_t = int(rr.winner.iloc[0] == "T")
            snap = equip[(equip.tick == start) & equip.team_num.isin([2, 3]) & equip.steamid.notna()]
            if len(snap) != 10:
                continue
            side = {s: ("T" if t == 2 else "CT") for s, t in zip(snap.steamid, snap.team_num)}
            names = dict(zip(snap.steamid, snap.name))
            eqv = dict(zip(snap.steamid, snap.current_equip_value.fillna(0)))
            plant = None
            if bomb is not None and len(bomb):
                pt = bomb[(bomb.event == "bomb_planted") & (bomb.tick >= start) & (bomb.tick <= end)].tick
                plant = int(pt.min()) if len(pt) else None
            alive = {"T": {s for s in side if side[s] == "T"}, "CT": {s for s in side if side[s] == "CT"}}

            def state(t):
                pl = int(plant is not None and t >= plant)
                tl = (FUSE_SECONDS - (t - plant) / TICKRATE) / FUSE_SECONDS if pl else \
                    max(ROUND_SECONDS - (t - start) / TICKRATE, 0) / ROUND_SECONDS
                return dict(aT=len(alive["T"]), aC=len(alive["CT"]), eT=sum(eqv[s] for s in alive["T"]),
                            eC=sum(eqv[s] for s in alive["CT"]), pl=pl, tl=round(tl, 4))

            state_rows.append(dict(map=base, round=rid, winT=win_t, **state(start)))
            prior = []
            for _, x in kills[(kills.tick >= start) & (kills.tick <= end)].sort_values("tick").iterrows():
                v, a, t = x.user_steamid, x.attacker_steamid, int(x.tick)
                if v not in side:
                    continue
                before = state(t)
                alive[side[v]].discard(v)
                after = state(t)
                state_rows.append(dict(map=base, round=rid, winT=win_t, **after))
                if a not in side or side[a] == side[v]:
                    continue
                kill = dict(map=base, round=rid, start=start, tick=t, attacker=a, victim=v, aside=side[a], vside=side[v],
                            assister=x.get("assister_steamid") if isinstance(x.get("assister_steamid"), str) else None,
                            flash=str(x.get("assistedflash")) == "True")
                ka, va = fight_types(pos, shots, a, v, t) if pos else (None, None)
                shares = credit_shares(kill, damage, prior)
                kill_rows.append(dict(
                    map=base, round=rid, tick=t, attacker=a, victim=v, attacker_name=names.get(a), victim_name=names.get(v),
                    aside=side[a], vside=side[v], aw=weapon_class(x.attacker_active_weapon_name),
                    vw=weapon_class(x.user_active_weapon_name),
                    a_equip=x.attacker_current_equip_value, v_equip=x.user_current_equip_value,
                    a_armor=int((x.attacker_armor_value or 0) > 0), v_armor=int((x.user_armor_value or 0) > 0),
                    distance=x.get("distance"), a_fight=ka, v_fight=va,
                    shares=";".join(f"{s}:{w:.6f}" for s, w in shares.items()),
                    **{f"before_{k}": val for k, val in before.items()}, **{f"after_{k}": val for k, val in after.items()}))
                prior.append(kill)
            survivors = alive["T"] | alive["CT"]
            for s in side:
                pr_rows.append(dict(map=base, round=rid, sid=s, name=names.get(s), side=side[s], survived=int(s in survivors), won=int((side[s] == "T") == bool(win_t))))
        if n % 50 == 0:
            print(f"  {n}/{len(bases)} demos")
    pd.DataFrame(kill_rows).to_csv(os.path.join(WORK_DIR, "kills.csv"), index=False)
    pd.DataFrame(state_rows).to_csv(os.path.join(WORK_DIR, "states.csv"), index=False)
    pd.DataFrame(pr_rows).to_csv(os.path.join(WORK_DIR, "player_rounds.csv"), index=False)
    print(f"Built tables from {len(bases)} demos: {len(kill_rows)} kills, {len(state_rows)} game states, "
          f"{len(pr_rows)} player-rounds -> {WORK_DIR}/")


if __name__ == "__main__":
    main()
