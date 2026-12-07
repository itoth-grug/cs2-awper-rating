"""
parse_positions.py
Add-on to parse_demos.py. For every demo in ./demos, saves to ./parsed:
  <demo>_positions.csv   every player's position (X, Y, Z), view angles (pitch, yaw),
                         whether they were defusing, and whether they were scoped in,
                         at each kill and 8, 16 and 32 ticks before it
  <demo>_shots.csv       every shot fired (tick, player, weapon)
Skips demos that already have a _positions.csv.

Usage:
    python parse_positions.py
Then zip the 'parsed' folder and upload it.
"""
import glob
import os

from demoparser2 import DemoParser

OFFSETS = (32, 16, 8, 0)  # ticks before each kill (64 ticks = 1 second)
PROP_SETS = (
    ["X", "Y", "Z", "pitch", "yaw", "is_defusing", "is_scoped", "team_num", "health"],
    ["X", "Y", "Z", "pitch", "yaw", "team_num", "health"],
    ["X", "Y", "Z", "is_defusing", "is_scoped", "team_num", "health"],
    ["X", "Y", "Z", "is_defusing", "team_num", "health"],
    ["X", "Y", "Z", "team_num", "health"],
)

os.makedirs("parsed", exist_ok=True)
demos = sorted(glob.glob(os.path.join("demos", "*.dem")))
if not demos:
    raise SystemExit("No .dem files found in the 'demos' folder.")

for path in demos:
    base = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join("parsed", f"{base}_positions.csv")
    if os.path.exists(out):
        print(f"Skipping {base} (positions already parsed)")
        continue
    print(f"Parsing positions for {base} ...")
    parser = DemoParser(path)
    deaths = parser.parse_event("player_death")
    kill_ticks = sorted({int(t) for t in deaths["tick"].tolist()})
    wanted = sorted({t - o for t in kill_ticks for o in OFFSETS if t - o > 0})
    df = None
    for props in PROP_SETS:
        try:
            df = parser.parse_ticks(props, ticks=wanted)
            if props is not PROP_SETS[0]:
                print(f"  note: parsed without {set(PROP_SETS[0]) - set(props)}")
            break
        except Exception as e:
            last = e
    if df is None:
        print(f"  FAILED: {last}")
        continue
    df.to_csv(out, index=False)
    try:
        shots = parser.parse_event("weapon_fire")
        shots.to_csv(os.path.join("parsed", f"{base}_shots.csv"), index=False)
    except Exception as e:
        print(f"  shots: FAILED ({e})")
    print(f"  done ({len(kill_ticks)} kills)")

print("Finished. Zip the 'parsed' folder and upload it.")
