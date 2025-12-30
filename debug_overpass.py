import requests
import time

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Use a very standard User-Agent to see if that helps, though VLT-LeadGen should be fine.
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"

query = """
[out:json][timeout:25];
node(51.31,9.48,51.32,9.50)["name"];
out body;
"""

print(f"Querying Overpass...")
try:
    resp = requests.post(OVERPASS_URL, data={"data": query}, headers={"User-Agent": USER_AGENT})
    print(f"Status: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('Content-Type')}")
    if resp.status_code != 200:
        print(f"Error Body: {resp.text[:200]}")
    else:
        try:
            data = resp.json()
            print(f"Success! Elements: {len(data.get('elements', []))}")
        except Exception as e:
            print(f"JSON Parse Error: {e}")
            print(f"Body start: {resp.text[:100]}")
except Exception as e:
    print(f"Request Error: {e}")
