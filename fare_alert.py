#!/usr/bin/env python3
"""Mistake-fare alert: watches deal feeds and pushes new matches to your phone via ntfy.sh.
No dependencies (Python 3.8+ standard library only)."""
import json, os, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

# ---- CONFIG -------------------------------------------------------------
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "CHANGE-ME-to-a-long-random-string")
FEEDS = [
    "https://www.secretflying.com/feed/",
    "https://www.theflightdeal.com/feed/",
    "https://www.fly4free.com/feed/",
]
# Only alert if the title/summary contains ANY of these (case-insensitive). Empty list = alert on everything.
LOCATION_KEYWORDS = ["auckland", "new zealand", "oceania", "australia", "sydney", "worldwide", "global", "wellington", "christchurch", "nz", "akl", "chc", "wel"]
# Extra-urgent wording gets a high-priority push
URGENT_WORDS = ["error fare", "mistake fare", "glitch", "erreur", "pricing error"]
# Optional: only alert on deals mentioning these (e.g. ["business", "first"]). Empty = ignore.
CABIN_KEYWORDS = []
STATE_FILE = Path(os.environ.get("STATE_FILE", "seen.json"))
# -------------------------------------------------------------------------

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fare-alert"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def parse(xml_bytes):
    root = ET.fromstring(xml_bytes)
    for item in root.iter("item"):
        yield {
            "id": (item.findtext("guid") or item.findtext("link") or "").strip(),
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "text": re.sub(r"<[^>]+>", " ", item.findtext("description") or ""),
        }

def matches(deal):
    blob = f"{deal['title']} {deal['text']}".lower()
    if LOCATION_KEYWORDS and not any(k in blob for k in LOCATION_KEYWORDS):
        return False
    if CABIN_KEYWORDS and not any(k in blob for k in CABIN_KEYWORDS):
        return False
    return True

def notify(deal):
    blob = f"{deal['title']} {deal['text']}".lower()
    urgent = any(w in blob for w in URGENT_WORDS)
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=deal["title"].encode("utf-8"),
        headers={
            "Title": ("ERROR FARE: " if urgent else "Flight deal: ")[:30].encode("ascii").decode(),
            "Click": deal["link"],
            "Priority": "5" if urgent else "3",
            "Tags": "rotating_light,airplane" if urgent else "airplane",
        },
    )
    urllib.request.urlopen(req, timeout=20)

def main():
    seen = set(json.loads(STATE_FILE.read_text())) if STATE_FILE.exists() else set()
    first_run = not STATE_FILE.exists()
    new_seen = set(seen)
    for url in FEEDS:
        try:
            deals = list(parse(fetch(url)))
        except Exception as e:
            print(f"! {url}: {e}", file=sys.stderr)
            continue
        for d in deals:
            if not d["id"] or d["id"] in seen:
                continue
            new_seen.add(d["id"])
            if first_run:      # don't spam you with old posts on the first run
                continue
            if matches(d):
                print("ALERT:", d["title"])
                try: notify(d)
                except Exception as e: print(f"! notify failed: {e}", file=sys.stderr)
    STATE_FILE.write_text(json.dumps(sorted(new_seen)[-2000:]))

if __name__ == "__main__":
    main()
