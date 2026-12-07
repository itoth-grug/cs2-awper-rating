"""
fetch_matches.py
Downloads finished Counter-Strike matches from the LiquipediaDB v3 API for a
date range, in pages of up to 1,000, and saves each page to ./data.

Data: Liquipedia (https://liquipedia.net/counterstrike), CC-BY-SA.

Usage (in PowerShell, after setting the key for this session):
    $env:LIQUIPEDIA_API_KEY = "your-key-here"
    python fetch_matches.py 2025-01-01 2025-02-01        (all tiers)
    python fetch_matches.py 2025-01-01 2026-01-01 3      (tiers 1 to 3 only)

- Pages already saved are skipped, so rerunning after an interruption is safe.
- Waits between requests to keep load on Liquipedia low.
"""
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "CS-format-research (academic, non-commercial; contact: your-email@example.com)"
PAGE_SIZE = 1000
WAIT_SECONDS = 5

API_KEY = os.environ.get("LIQUIPEDIA_API_KEY")
if not API_KEY:
    raise SystemExit("Set LIQUIPEDIA_API_KEY first (see the top of this file).")
if len(sys.argv) not in (3, 4):
    raise SystemExit("Usage: python fetch_matches.py START_DATE END_DATE [MAX_TIER]   (e.g. 2025-01-01 2026-01-01 3)")
start, end = sys.argv[1], sys.argv[2]
max_tier = int(sys.argv[3]) if len(sys.argv) == 4 else None
tier_condition = ""
if max_tier:
    tier_condition = " AND (" + " OR ".join(f"[[liquipediatier::{t}]]" for t in range(1, max_tier + 1)) + ")"
suffix = f"_tier1-{max_tier}" if max_tier else ""
os.makedirs("data", exist_ok=True)


def fetch(offset):
    params = {
        "wiki": "counterstrike",
        "limit": PAGE_SIZE,
        "offset": offset,
        "conditions": f"[[finished::1]] AND [[date::>{start}]] AND [[date::<{end}]]" + tier_condition,
        "order": "date ASC, match2id ASC",
    }
    url = "https://api.liquipedia.net/api/v3/match?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": f"Apikey {API_KEY}",
        "Accept-Encoding": "gzip",
        "User-Agent": USER_AGENT,
    })
    with urllib.request.urlopen(req) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw)


offset = 0
while True:
    path = os.path.join("data", f"matches_{start}_{end}{suffix}_{offset:06d}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            n = len(json.load(f).get("result", []))
        print(f"offset {offset}: already saved ({n} matches), skipping")
    else:
        try:
            data = fetch(offset)
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Request failed with HTTP {e.code}. Stopping; rerun later to resume.")
        for key in ("error", "warning"):
            if data.get(key):
                print(f"  {key}: {data[key]}")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        n = len(data.get("result", []))
        print(f"offset {offset}: saved {n} matches")
        time.sleep(WAIT_SECONDS)
    if n < PAGE_SIZE:
        break
    offset += PAGE_SIZE

print("Done.")
