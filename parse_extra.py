"""
parse_extra.py
Add-on to parse_demos.py. For every demo in ./demos, saves to ./parsed:
  <demo>_pickups.csv   every item pickup (buys and drops both register as pickups), with tick and team
  <demo>_cvars.csv     server settings recorded in the demo (to read the actual buy time)
  <demo>_buyend.csv    each player's inventory and active weapon when the buy window closes
  <demo>_extra_info.txt  anything that failed

Usage:
    python parse_extra.py
Then zip the 'parsed' folder again and upload it.
"""
import glob
import os
import traceback

from demoparser2 import DemoParser

TICKRATE = 64
DEFAULT_BUYTIME = 20  # seconds; used only if the demo doesn't record mp_buytime

os.makedirs("parsed", exist_ok=True)
demos = sorted(glob.glob(os.path.join("demos", "*.dem")))
if not demos:
    raise SystemExit("No .dem files found in the 'demos' folder.")

for path in demos:
    base = os.path.splitext(os.path.basename(path))[0]
    if os.path.exists(os.path.join("parsed", f"{base}_buyend.csv")):
        print(f"Skipping {base} (extras already parsed)")
        continue
    print(f"Parsing extras for {base} ...")
    log = []
    try:
        parser = DemoParser(path)

        # 1. Server settings, to find mp_buytime
        buytime = DEFAULT_BUYTIME
        try:
            cv = parser.parse_event("server_cvar")
            cv.to_csv(os.path.join("parsed", f"{base}_cvars.csv"), index=False)
            hits = cv[cv["name"] == "mp_buytime"] if "name" in cv.columns else []
            if len(hits):
                buytime = float(hits["value"].iloc[-1])
            else:
                log.append(f"mp_buytime not found; assumed {DEFAULT_BUYTIME}s")
        except Exception as e:
            log.append(f"server_cvar: FAILED ({e}); assumed buy time {DEFAULT_BUYTIME}s")

        # 2. Every item pickup (purchases and drops both register here)
        for props in (["team_num", "active_weapon_name"], ["team_num"], []):
            try:
                pk = parser.parse_event("item_pickup", player=props, other=["total_rounds_played"])
                pk.to_csv(os.path.join("parsed", f"{base}_pickups.csv"), index=False)
                break
            except Exception as e:
                log.append(f"item_pickup with {props}: FAILED ({e})")

        # 3. Inventories when the buy window closes
        live = parser.parse_event("round_freeze_end")
        ticks = [int(t) + int(buytime * TICKRATE) for t in live["tick"].tolist()]
        for props in (["team_num", "inventory", "active_weapon_name"], ["team_num", "inventory"]):
            try:
                eq = parser.parse_ticks(props, ticks=ticks)
                eq.to_csv(os.path.join("parsed", f"{base}_buyend.csv"), index=False)
                break
            except Exception as e:
                log.append(f"buy-end snapshot with {props}: FAILED ({e})")

        log.append(f"buy time used: {buytime}s")
    except Exception:
        log.append(traceback.format_exc())
    with open(os.path.join("parsed", f"{base}_extra_info.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    print("  done")

print("Finished. Zip the 'parsed' folder and upload it.")
