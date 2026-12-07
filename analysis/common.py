"""Shared helpers for the analysis scripts."""
import os

TICKRATE = 64
FUSE_SECONDS = 40.0
ROUND_SECONDS = 115.2
WORK_DIR = "work"        # intermediate tables (not committed)
RESULTS_DIR = "results"  # final outputs

RIFLES = {"AK-47", "M4A4", "M4A1-S", "Galil AR", "FAMAS", "AUG", "SG 553"}
SMGS = {"MAC-10", "MP9", "MP7", "MP5-SD", "UMP-45", "P90", "PP-Bizon"}
PISTOLS = {"Glock-18", "USP-S", "P2000", "P250", "Five-SeveN", "Tec-9", "CZ75-Auto",
           "Desert Eagle", "Dual Berettas", "R8 Revolver"}
OTHER_GUNS = {"SSG 08", "Nova", "XM1014", "MAG-7", "Sawed-Off", "M249", "Negev", "G3SG1", "SCAR-20"}
ID_COLS = {c: str for c in ("attacker_steamid", "user_steamid", "assister_steamid", "steamid")}


def weapon_class(name):
    """Group a weapon name into AWP, Rifle, SMG, Pistol, Other (other guns) or Utility (knives, grenades, Zeus)."""
    name = str(name)
    if name == "AWP":
        return "AWP"
    if name in RIFLES:
        return "Rifle"
    if name in SMGS:
        return "SMG"
    if name in PISTOLS:
        return "Pistol"
    if name in OTHER_GUNS:
        return "Other"
    return "Utility"


def live_windows(equip, rounds):
    """(start_tick, end_tick) for each live round: from a freeze-end snapshot to the next round end."""
    ends = sorted(rounds["tick"].tolist())
    windows = []
    for start in sorted(equip["tick"].unique()):
        later = [t for t in ends if t > start]
        if later:
            windows.append((int(start), int(later[0])))
    return sorted(set(windows))


def ensure_dirs():
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)
