import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from history import thin, to_point  # noqa: E402

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def point(hours_ago, pt=1000.0):
    t = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return {"t": t, "pt": pt, "pd": 900.0, "rh": 7000.0, "inr": 90.0}


class ToPointTest(unittest.TestCase):
    def test_reads_prices_json(self):
        p = to_point({"pt_bid": 1301.0, "pd_bid": 883.0, "rh_bid": 7950.0, "usd_to_inr": 92.19,
                      "fetched_at": "2026-12-15T04:58:24.677394+00:00"})
        self.assertEqual(p, {"t": "2026-12-15T04:58:24Z", "pt": 1301.0, "pd": 883.0, "rh": 7950.0, "inr": 92.19})

    def test_rejects_incomplete(self):
        self.assertIsNone(to_point({"pt_bid": None, "pd_bid": 1, "rh_bid": 1, "usd_to_inr": 1, "fetched_at": "2026-12-15T00:00:00Z"}))
        self.assertIsNone(to_point({"pt_bid": 1, "pd_bid": 1, "rh_bid": 1, "usd_to_inr": 1}))


class ThinTest(unittest.TestCase):
    def test_keeps_recent_points_and_dedupes(self):
        pts = [point(1), point(2), point(1)]
        self.assertEqual(len(thin(pts, NOW)), 2)

    def test_hourly_then_daily_then_dropped(self):
        pts = [point(100.5 + m / 60) for m in (0, 10, 20)]  # 07:30, 07:20, 07:10, 4 days ago: 1 kept
        pts += [point(24 * 40 + h) for h in range(0, 6)]     # same day, 40 days ago: 1 kept
        pts += [point(24 * 401)]                             # too old
        self.assertEqual(len(thin(pts, NOW)), 2)

    def test_sorted_oldest_first(self):
        out = thin([point(1), point(30), point(5)], NOW)
        self.assertEqual([p["t"] for p in out], sorted(p["t"] for p in out))


if __name__ == "__main__":
    unittest.main()
