"""
NBA Injury Discord Webhook Bot
-------------------------------
Source: RotoWire free RSS feed (no API key needed)
Posts injury/status updates to a Discord channel via webhook.

Setup:
  pip install requests feedparser

Usage:
  1. Set your DISCORD_WEBHOOK_URL below (or use env var)
  2. Run: python nba_injury_bot.py
  3. Host on a free service like Railway, Render, or a Raspberry Pi
"""

import feedparser
import requests
import time
import os
import json
import hashlib
from datetime import datetime

# ─── CONFIG ──────────────────────────────────────────────────────────────────

DISCORD_WEBHOOK_URL = os.getenv("https://discord.com/api/webhooks/1486215251199262883/87d9wxwrvsQc_ywkrRfs_M8szcMpcrDzMH0v0GYhqO2WSXoDnpEf_uWG4Dbue89zhcmC", "YOUR_WEBHOOK_URL_HERE")

RSS_URL = "https://www.rotowire.com/rss/news.php?sport=NBA"

POLL_INTERVAL_SECONDS = 120  # Check every 2 minutes

# Only post entries containing these keywords (case-insensitive)
INJURY_KEYWORDS = [
    "out", "doubtful", "questionable", "probable",
    "injury", "injured", "sidelined", "day-to-day",
    "dnp", "scratch", "scratched", "miss", "knee",
    "ankle", "hamstring", "back", "wrist", "shoulder",
    "rest", "available", "return", "listed"
]

SEEN_IDS_FILE = "seen_ids.json"

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def load_seen_ids():
    if os.path.exists(SEEN_IDS_FILE):
        with open(SEEN_IDS_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_seen_ids(seen_ids):
    ids_list = list(seen_ids)[-500:]
    with open(SEEN_IDS_FILE, "w") as f:
        json.dump(ids_list, f)

def entry_id(entry):
    raw = entry.get("id") or entry.get("link") or entry.get("title", "")
    return hashlib.md5(raw.encode()).hexdigest()

def is_injury_related(entry):
    text = (entry.get("title", "") + " " + entry.get("summary", "")).lower()
    return any(kw in text for kw in INJURY_KEYWORDS)

def status_emoji(text):
    text = text.lower()
    if any(w in text for w in ["out", "sidelined", "scratch", "miss", "dnp"]):
        return "🔴"
    elif any(w in text for w in ["doubtful"]):
        return "🟠"
    elif any(w in text for w in ["questionable", "day-to-day"]):
        return "🟡"
    elif any(w in text for w in ["available", "return", "back", "probable"]):
        return "🟢"
    elif "rest" in text:
        return "💤"
    return "🏀"

def send_to_discord(entry):
    title = entry.get("title", "NBA Update")
    summary = entry.get("summary", "")
    link = entry.get("link", "")
    published = entry.get("published", "")

    emoji = status_emoji(title + " " + summary)

    if len(summary) > 800:
        summary = summary[:797] + "..."

    embed = {
        "title": f"{emoji} {title}",
        "description": summary,
        "color": 0xFFA500,
        "footer": {"text": f"RotoWire NBA • {published}"},
        "url": link if link else None
    }

    embed = {k: v for k, v in embed.items() if v is not None}

    payload = {
        "username": "NBA Injury Bot",
        "avatar_url": "https://upload.wikimedia.org/wikipedia/en/0/03/National_Basketball_Association_logo.svg",
        "embeds": [embed]
    }

    try:
        resp = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
        if resp.status_code == 204:
            print(f"  ✅ Posted: {title}")
        else:
            print(f"  ❌ Discord error {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"  ❌ Request failed: {e}")

# ─── MAIN LOOP ────────────────────────────────────────────────────────────────

def main():
    print("🏀 NBA Injury Bot started")
    print(f"   Polling every {POLL_INTERVAL_SECONDS}s from: {RSS_URL}")
    print(f"   Posting to Discord webhook: {DISCORD_WEBHOOK_URL[:40]}...")
    print()

    seen_ids = load_seen_ids()
    first_run = len(seen_ids) == 0

    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching feed...")
            feed = feedparser.parse(RSS_URL)
            entries = feed.entries

            new_posts = []
            for entry in entries:
                eid = entry_id(entry)
                if eid not in seen_ids:
                    seen_ids.add(eid)
                    if not first_run and is_injury_related(entry):
                        new_posts.append(entry)

            if first_run:
                print(f"  First run: indexed {len(entries)} existing entries (won't post these)")
                first_run = False
            elif new_posts:
                print(f"  Found {len(new_posts)} new injury update(s)")
                for entry in new_posts:
                    send_to_discord(entry)
                    time.sleep(1)
            else:
                print("  No new injury updates")

            save_seen_ids(seen_ids)

        except Exception as e:
            print(f"  ⚠️  Error fetching feed: {e}")

        time.sleep(POLL_INTERVAL_SECONDS)

if __name__ == "__main__":
    main()
