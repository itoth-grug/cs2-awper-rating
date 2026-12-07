# What makes an AWPer's numbers

An open pipeline for studying professional Counter-Strike 2 with demo files and match data, built to separate an AWPer's statistical output into what belongs to the weapon, the team's setup, and the player.

## Data sources

- **Match, tournament, player and roster data:** [Liquipedia](https://liquipedia.net/counterstrike), licensed under [CC-BY-SA](https://liquipedia.net/commons/Liquipedia:Copyrights). Data is retrieved through the official LiquipediaDB API; no scraping.
- **Demo files:** downloaded manually from [HLTV.org](https://www.hltv.org) match pages. Demos and parsed data are not redistributed in this repository.
- **Demo parsing:** [demoparser2](https://github.com/LaihoE/demoparser).

## Pipeline

| Script | Purpose |
| --- | --- |
| `fetch_matches.py` | Download finished matches from the LiquipediaDB API for a date range |
| `fetch_endpoint.py` | Download any LiquipediaDB endpoint (tournaments, players, squads, transfers) |
| `extract_demos.py` | Extract new demo files from downloaded archives, skipping duplicates |
| `parse_demos.py` | Kills, damage, rounds and equipment from each demo |
| `parse_extra.py` | Item pickups, server settings and end-of-buy-time inventories |
| `parse_bomb.py` | Bomb plants, defuses and explosions |
| `parse_positions.py` | Positions, view angles and shots around every kill |
| `run_all.py` | Runs extraction and all parsers in order |

## Analysis

Run after the parsers, from the repository folder: `python analysis/run_analysis.py`. It reads `./parsed` (and, for in-game leaders, the Liquipedia squad data in `./data_squads` from `fetch_endpoint.py squadplayer squads ...`) and writes tables to `./work` and results to `./results`.

| Script | Purpose |
| --- | --- |
| `analysis/build_dataset.py` | One table of kills with round state, weapons, equipment, fight type (holding, moving, mutual, unaware) and credit shares for damage, flash assists and trades |
| `analysis/round_model.py` | Round-win probability from players alive, equipment, bomb state, round time and fuse time; values every kill |
| `analysis/roles.py` | AWPer (20%+ of kills with the AWP), IGL (team captain on Liquipedia), Rifler |
| `analysis/duel_model.py` | Role-by-weapon duel effects with equipment controls, map-bootstrap standard errors |
| `analysis/fair_rating.py` | Situation- and weapon-adjusted rating with margins of error, role comparisons and split-half reliability |
| `analysis/run_analysis.py` | Runs all of the above in order |

The fair rating compares every fight with what an average player achieves with the same weapons, on the same side and bomb phase, in the same kind of fight.

## Setup

1. Install Python 3.11 or later and run `python -m pip install demoparser2 pandas numpy scipy`.
2. For the Liquipedia scripts, request an API key from Liquipedia and set it for your session (it is never stored in the code):
   `$env:LIQUIPEDIA_API_KEY = "your-key"` (PowerShell) or `export LIQUIPEDIA_API_KEY="your-key"` (macOS/Linux).
3. Put your contact email in the `USER_AGENT` line of the fetch scripts, as Liquipedia asks.

## Status

Work in progress.

## License

Code is released under the MIT License. Data retrieved from Liquipedia remains subject to CC-BY-SA.
