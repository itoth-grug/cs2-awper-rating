"""
liquipedia_probe.py
Fetches 5 recent tier-1 Counter-Strike matches from the LiquipediaDB v3 API
and saves the raw response, so we can see which fields exist.

Data: Liquipedia (https://liquipedia.net/counterstrike), CC-BY-SA.

Before running, set your API key for this PowerShell session (it is never
stored in this file, so the code can be published on GitHub safely):
    $env:LIQUIPEDIA_API_KEY = "your-key-here"
Then run:
    python liquipedia_probe.py
"""
import gzip
import json
import os
import urllib.parse
import urllib.request

API_KEY = os.environ.get("LIQUIPEDIA_API_KEY")
if not API_KEY:
    raise SystemExit("Set LIQUIPEDIA_API_KEY first (see the top of this file).")

# Identify the project to Liquipedia; replace the email with yours.
USER_AGENT = "CS-format-research (academic, non-commercial; contact: your-email@example.com)"

params = {
    "wiki": "counterstrike",
    "limit": 5,
        "conditions": "[[finished::1]] AND [[date::>2025-06-01]] AND [[date::<2026-12-01]] AND [[liquipediatier::1]]",
    "order": "date DESC",
}
url = "https://api.liquipedia.net/api/v3/match?" + urllib.parse.urlencode(params)

request = urllib.request.Request(url, headers={
    "Authorization": f"Apikey {API_KEY}",
    "Accept-Encoding": "gzip",
    "User-Agent": USER_AGENT,
})
with urllib.request.urlopen(request) as response:
    raw = response.read()
    if response.headers.get("Content-Encoding") == "gzip":
        raw = gzip.decompress(raw)

data = json.loads(raw)
with open("liquipedia_probe.json", "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print("Saved liquipedia_probe.json")
print("Matches returned:", len(data.get("result", [])))
for key in ("error", "warning"):
    if data.get(key):
        print(f"{key}:", data[key])
