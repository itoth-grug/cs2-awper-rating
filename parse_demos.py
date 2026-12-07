"""
parse_demos.py
Parses every CS2 demo (.dem) in ./demos with demoparser2 and writes small CSV
tables to ./parsed for analysis:
  <demo>_kills.csv    every kill: killer, victim, weapons held by both, equipment values, round
  <demo>_damage.csv   every damage event
  <demo>_rounds.csv   round results
  <demo>_equip.csv    each player's equipment and money when each round goes live
  <demo>_info.txt     map name, available events, and any requests that failed

Usage:
    python parse_demos.py
Then zip the 'parsed' folder and upload it (the .dem files themselves are too large).
"""
import glob
import os
import traceback

from demoparser2 import DemoParser

os.makedirs("parsed", exist_ok=True)
demos = sorted(glob.glob(os.path.join("demos", "*.dem")))
if not demos:
    raise SystemExit("No .dem files found in the 'demos' folder.")

PLAYER_PROPS = ["team_num", "active_weapon_name", "current_equip_value", "balance", "health", "armor_value"]
GAME_PROPS = ["total_rounds_played", "is_warmup_period"]


def try_event(parser, log, name, player=None, other=None):
    """Parse one event, dropping optional fields if the parser rejects them."""
    attempts = [(player or [], other or []), (player or [], []), ([], [])]
    for p, o in attempts:
        try:
            df = parser.parse_event(name, player=p, other=o)
            if (p, o) != attempts[0]:
                log.append(f"{name}: parsed without some fields (player={p}, other={o})")
            return df
        except Exception as e:
            last = e
    log.append(f"{name}: FAILED ({last})")
    return None


for path in demos:
    base = os.path.splitext(os.path.basename(path))[0]
    if os.path.exists(os.path.join("parsed", f"{base}_kills.csv")):
        print(f"Skipping {base} (already parsed)")
        continue
    print(f"Parsing {base} ...")
    log = []
    try:
        parser = DemoParser(path)
        header = parser.parse_header()
        try:
            events = parser.list_game_events()
        except Exception:
            events = []

        kills = try_event(parser, log, "player_death", PLAYER_PROPS, GAME_PROPS)
        damage = try_event(parser, log, "player_hurt", PLAYER_PROPS, GAME_PROPS)
        rounds = try_event(parser, log, "round_end", [], GAME_PROPS)
        live = try_event(parser, log, "round_freeze_end", [], GAME_PROPS)

        for name, df in (("kills", kills), ("damage", damage), ("rounds", rounds)):
            if df is not None:
                df.to_csv(os.path.join("parsed", f"{base}_{name}.csv"), index=False)

        # Each player's equipment, money, and weapon at the moment each round goes live.
        if live is not None and len(live):
            ticks = [int(t) for t in live["tick"].tolist()]
            for props in (["team_num", "current_equip_value", "balance", "active_weapon_name", "inventory"],
                          ["team_num", "current_equip_value", "balance"]):
                try:
                    equip = parser.parse_ticks(props, ticks=ticks)
                    equip.to_csv(os.path.join("parsed", f"{base}_equip.csv"), index=False)
                    if props[-1] != "inventory":
                        log.append("equip: parsed without weapon/inventory fields")
                    break
                except Exception as e:
                    log.append(f"equip with {props}: FAILED ({e})")

        with open(os.path.join("parsed", f"{base}_info.txt"), "w", encoding="utf-8") as f:
            f.write(f"header: {header}\n\n")
            f.write("problems:\n" + ("\n".join(log) if log else "none") + "\n\n")
            f.write("available events:\n" + "\n".join(map(str, events)) + "\n")
        print(f"  done ({len(log)} problem(s) logged)")
    except Exception:
        with open(os.path.join("parsed", f"{base}_info.txt"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        print("  FAILED; details saved to the info file")

print("Finished. Zip the 'parsed' folder and upload it.")
