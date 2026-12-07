"""
parse_bomb.py
Add-on to parse_demos.py. For every demo in ./demos, saves to ./parsed:
  <demo>_bomb.csv   every bomb plant, defuse, and explosion, with tick, player, team, and site
Skips demos that already have a _bomb.csv.

Usage:
    python parse_bomb.py
Then zip the 'parsed' folder and upload it.
"""
import glob
import os

import pandas as pd
from demoparser2 import DemoParser

os.makedirs("parsed", exist_ok=True)
demos = sorted(glob.glob(os.path.join("demos", "*.dem")))
if not demos:
    raise SystemExit("No .dem files found in the 'demos' folder.")

for path in demos:
    base = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join("parsed", f"{base}_bomb.csv")
    if os.path.exists(out):
        print(f"Skipping {base} (bomb events already parsed)")
        continue
    print(f"Parsing bomb events for {base} ...")
    parser = DemoParser(path)
    frames = []
    for event in ("bomb_planted", "bomb_defused", "bomb_exploded"):
        df = None
        for player, other in ((["team_num"], ["total_rounds_played"]), ([], ["total_rounds_played"]), ([], [])):
            try:
                df = parser.parse_event(event, player=player, other=other)
                break
            except Exception:
                continue
        if df is not None and len(df):
            df["event"] = event
            frames.append(df)
    if frames:
        pd.concat(frames, ignore_index=True).sort_values("tick").to_csv(out, index=False)
    else:
        pd.DataFrame(columns=["tick", "event"]).to_csv(out, index=False)
        print("  no bomb events found")

print("Finished. Zip the 'parsed' folder and upload it.")
