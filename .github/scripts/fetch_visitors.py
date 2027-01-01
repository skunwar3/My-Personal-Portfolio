"""Save GoatCounter visit totals by country to assets/data/visitors.json.

The site code is read from GC_CODE in index.html; the API token comes from the
GOATCOUNTER_TOKEN environment variable. Only country totals are stored.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets/data/visitors.json"
START = "2026-01-01"  # earlier than the first recorded visit


def main():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    match = re.search(r'GC_CODE="([a-z0-9-]*)"', html)
    if not match:
        sys.exit("GC_CODE not found in index.html")
    code = match[1]
    token = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    if not code or not token:
        print("::notice::Visitor map is not set up yet: needs GC_CODE in index.html "
              "and the GOATCOUNTER_TOKEN secret.")
        return

    base = os.environ.get("GOATCOUNTER_URL") or f"https://{code}.goatcounter.com"

    def get(path, **params):
        query = urllib.parse.urlencode({"start": START, **params})
        req = urllib.request.Request(
            f"{base}/api/v0/stats/{path}?{query}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                     "User-Agent": "visitor-map"})
        with urllib.request.urlopen(req, timeout=30) as res:
            data = json.load(res)
        time.sleep(0.5)  # stay under the API rate limit
        return data

    totals = get("total")
    total = totals["total"] - totals.get("total_events", 0)
    countries, more = [], True
    while more:
        page = get("locations", limit=100, offset=len(countries))
        countries += [{"id": s.get("id", ""), "name": s["name"], "count": s["count"]}
                      for s in page["stats"]]
        more = page["more"] and bool(page["stats"])
    countries = [c for c in countries if c["id"] and c["count"] > 0]

    old = json.loads(OUT.read_text(encoding="utf-8"))
    if (old["total"], old["countries"]) == (total, countries):
        print("No change.")
        return
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    OUT.write_text(json.dumps({"updated": today, "total": total, "countries": countries},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Saved {total} visits from {len(countries)} countries.")


if __name__ == "__main__":
    main()
