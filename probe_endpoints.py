"""
probe_endpoints.py
Requests 5 records from every LiquipediaDB v3 endpoint for the Counter-Strike
wiki, plus one small multi-wiki player request, and saves each response to
./probes so we can see which fields exist. About 17 requests in total, with a
pause between each.

Data: Liquipedia (https://liquipedia.net/counterstrike), CC-BY-SA.

Usage (in PowerShell, after setting the key for this session):
    $env:LIQUIPEDIA_API_KEY = "your-key-here"
    python probe_endpoints.py
"""
import gzip
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "CS-format-research (academic, non-commercial; contact: your-email@example.com)"
WAIT_SECONDS = 5

API_KEY = os.environ.get("LIQUIPEDIA_API_KEY")
if not API_KEY:
    raise SystemExit("Set LIQUIPEDIA_API_KEY first (see the top of this file).")
os.makedirs("probes", exist_ok=True)

# (file label, endpoint, extra parameters)
PROBES = [
    ("player", "player", {}),
    ("player_with_birthdate", "player", {"conditions": "[[birthdate::>1990-01-01]]"}),
    ("squadplayer", "squadplayer", {}),
    ("transfer", "transfer", {"order": "date DESC"}),
    ("tournament", "tournament", {"conditions": "[[liquipediatier::1]]", "order": "startdate DESC"}),
    ("placement", "placement", {"conditions": "[[liquipediatier::1]]", "order": "date DESC"}),
    ("team", "team", {}),
    ("series", "series", {}),
    ("standingsentry", "standingsentry", {}),
    ("standingstable", "standingstable", {}),
    ("company", "company", {}),
    ("broadcasters", "broadcasters", {}),
    ("datapoint", "datapoint", {}),
    ("externalmedialink", "externalmedialink", {}),
    ("teamtemplatelist", "teamtemplatelist", {}),
    # Only request outside CS: player nationalities in other games, for the
    # cross-game specialization idea.
    ("player_multiwiki", "player", {"wiki": "dota2|leagueoflegends|starcraft2"}),
]


def fetch(endpoint, extra):
    params = {"wiki": "counterstrike", "limit": 5}
    params.update(extra)
    url = f"https://api.liquipedia.net/api/v3/{endpoint}?" + urllib.parse.urlencode(params)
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


for label, endpoint, extra in PROBES:
    path = os.path.join("probes", f"probe_{label}.json")
    if os.path.exists(path):
        print(f"{label}: already saved, skipping")
        continue
    try:
        data = fetch(endpoint, extra)
        n = len(data.get("result", []))
        print(f"{label}: {n} records")
        for key in ("error", "warning"):
            if data.get(key):
                print(f"  {key}: {data[key]}")
    except urllib.error.HTTPError as e:
        data = {"http_error": e.code, "body": e.read().decode("utf-8", "replace")[:2000]}
        print(f"{label}: HTTP {e.code} (saved the error message)")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    time.sleep(WAIT_SECONDS)

print("Done. Zip the 'probes' folder and upload it.")
