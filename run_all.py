"""
run_all.py
Runs the whole demo pipeline in order for any new demos:
  1. extract_demos.py     .rar files in Downloads -> demos folder (new demos only)
  2. parse_demos.py       kills, damage, rounds, equipment
  3. parse_extra.py       pickups, server settings, end-of-buy-time inventories
  4. parse_bomb.py        bomb plants, defuses, explosions
  5. parse_positions.py   positions, view angles, shots around every kill
Each parser skips demos it has already done, so this is safe to rerun.
Stops at the first step that fails.

Usage (from the CS_Research folder):
    python run_all.py
Then zip the 'parsed' folder and upload it.
"""
import subprocess
import sys

STEPS = ["extract_demos.py", "parse_demos.py", "parse_extra.py", "parse_bomb.py", "parse_positions.py"]

for step in STEPS:
    print(f"\n=== {step} ===")
    result = subprocess.run([sys.executable, step])
    if result.returncode != 0 and step == "extract_demos.py":
        print("(No new archives extracted; continuing with demos already in the folder.)")
        continue
    if result.returncode != 0:
        raise SystemExit(f"\n{step} failed (exit code {result.returncode}). Fix that step and rerun; finished work is kept.")

print("\nAll steps done. Zip the 'parsed' folder and upload it.")
