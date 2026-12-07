"""
fetch_endpoint.py
Downloads all records from one LiquipediaDB v3 endpoint (Counter-Strike wiki)
that match a condition, in pages of up to 1,000, saving each page to ./data_<label>.
Stops immediately on any error (including rate limits), and skips pages already
saved, so rerunning resumes where it stopped.

Data: Liquipedia (https://liquipedia.net/counterstrike), CC-BY-SA.

Usage (in PowerShell, after setting the key for this session):
    $env:LIQUIPEDIA_API_KEY = "your-key-here"
    python fetch_endpoint.py ENDPOINT LABEL "CONDITIONS" "ORDER"
Example:
    python fetch_endpoint.py transfer transfers "[[date::>2022-01-01]]" "date ASC"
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
if len(sys.argv) != 5:
    raise SystemExit('Usage: python fetch_endpoint.py ENDPOINT LABEL "CONDITIONS" "ORDER"')
endpoint, label, conditions, order = sys.argv[1:]
folder = f"data_{label}"
os.makedirs(folder, exist_ok=True)


def fetch(offset):
    params = {"wiki": "counterstrike", "limit": PAGE_SIZE, "offset": offset, "order": order}
    if conditions:
        params["conditions"] = conditions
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


offset = 0
while True:
    path = os.path.join(folder, f"{label}_{offset:06d}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            n = len(json.load(f).get("result", []))
        print(f"offset {offset}: already saved ({n}), skipping")
    else:
        try:
            data = fetch(offset)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"HTTP {e.code}: {body}\nStopping. Wait before rerunning; it will resume.")
        for key in ("error", "warning"):
            if data.get(key):
                print(f"  {key}: {data[key]}")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        n = len(data.get("result", []))
        print(f"offset {offset}: saved {n}")
        time.sleep(WAIT_SECONDS)
    if n < PAGE_SIZE:
        break
    offset += PAGE_SIZE

print("Done.")
