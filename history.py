"""Keeps history.json: past prices.json snapshots, thinned as they age.

Runs after fetch_prices.py and only reads prices.json; prices.json itself is never touched.
Standard library only. `python3 history.py --seed` rebuilds the file from this repo's git history.

history.json: {"updated_at": ..., "points": [{"t", "pt", "pd", "rh", "inr"}, ...]}, oldest first.
Kept: every point from the last 48 hours, then the last point of each hour up to 35 days, then the
last point of each day up to 400 days.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

PRICES = "prices.json"
HISTORY = "history.json"


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def to_point(prices):
    """A history point from a prices.json document, or None if it is incomplete."""
    vals = [prices.get(k) for k in ("pt_bid", "pd_bid", "rh_bid", "usd_to_inr")]
    if not prices.get("fetched_at") or not all(isinstance(v, (int, float)) and v > 0 for v in vals):
        return None
    t = parse_time(prices["fetched_at"]).replace(microsecond=0)
    return {"t": t.isoformat().replace("+00:00", "Z"), "pt": vals[0], "pd": vals[1], "rh": vals[2], "inr": vals[3]}


def thin(points, now):
    """Sorted, de-duplicated by time, and thinned by age (see the module docstring)."""
    by_time = {p["t"]: p for p in points}
    kept = {}
    for t in sorted(by_time):
        age = now - parse_time(t)
        if age > timedelta(days=400):
            continue
        if age <= timedelta(hours=48):
            key = t
        elif age <= timedelta(days=35):
            key = t[:13]  # the hour: later points in it replace earlier ones
        else:
            key = t[:10]  # the day
        kept[key] = by_time[t]
    return sorted(kept.values(), key=lambda p: p["t"])


def write(points, now):
    """Atomically, one point per line so each commit's diff stays small."""
    body = ",\n".join(json.dumps(p, separators=(",", ":")) for p in points)
    text = f'{{"updated_at":"{now.isoformat().replace("+00:00", "Z")}","points":[\n{body}\n]}}\n'
    json.loads(text)  # never write something unreadable
    with open(HISTORY + ".tmp", "w") as f:
        f.write(text)
    os.replace(HISTORY + ".tmp", HISTORY)


def load():
    try:
        with open(HISTORY) as f:
            return json.load(f)["points"]
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return []


def from_git():
    """Every committed version of prices.json."""
    revs = subprocess.run(["git", "log", "--format=%H", "--", PRICES], capture_output=True, text=True, check=True)
    for rev in revs.stdout.split():
        shown = subprocess.run(["git", "show", f"{rev}:{PRICES}"], capture_output=True, text=True)
        try:
            yield json.loads(shown.stdout)
        except json.JSONDecodeError:
            continue


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    if "--seed" in sys.argv:
        points = [p for p in map(to_point, from_git()) if p]
    else:
        with open(PRICES) as f:
            current = to_point(json.load(f))
        before = load()
        points = before + ([current] if current else [])
    points = thin(points, now)
    if "--seed" not in sys.argv and points == before:
        print("history.json: unchanged")
        return
    write(points, now)
    print(f"history.json: {len(points)} points")


if __name__ == "__main__":
    main()
