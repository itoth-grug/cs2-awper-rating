"""
run_analysis.py
Runs the full analysis on the tables in ./parsed:
  1. build_dataset.py  2. round_model.py  3. roles.py  4. duel_model.py  5. fair_rating.py
Outputs go to ./results (ranking.csv, duel_model.csv, round_model.txt, rating_summary.txt).

Usage (from the repository folder):
    python analysis/run_analysis.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = ["build_dataset.py", "round_model.py", "roles.py", "duel_model.py", "fair_rating.py"]

for step in STEPS:
    print(f"\n=== {step} ===")
    if subprocess.run([sys.executable, os.path.join(HERE, step)]).returncode != 0:
        raise SystemExit(f"{step} failed; fix it and rerun.")
print("\nDone. Results are in ./results")
