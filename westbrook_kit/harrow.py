"""Harrow & Pike (synthetic): grocery delivery, Minneapolis. The Chapter 2 counterexample.

Where Westbrook's money sits in keying and credits, Harrow & Pike's sits in decision latency
and in a revenue number that four tables disagree about. Fixed records, no random draws.
"""
from __future__ import annotations

REQUESTS_PER_QUARTER = 900          # dashboard and data requests from 600 business users
MEDIAN_TURNAROUND_DAYS = 19
ANALYST_HOURS_PER_REQUEST = 4.5     # time-tracking sample, Q1 2026 (grade A)
ANALYST_RATE = 72.0                 # $/hour loaded
REVENUE_SHARE_OF_REQUESTS = 0.38    # share of requests that need a revenue figure (request log tags)
PANTRY_TARGET = 0.60                # the CTO's target: share answered in under a minute
TOLERANCE = 25_000                  # the CFO's rule: revenue must reconcile within $25,000 a day

# Daily absolute disagreement with Finance's reconciled extract, in dollars, for the four
# lakehouse revenue tables over a 14-day window (a profile of the 90-day series in Chapter 12).
REVENUE_GAPS = {
    "rev_orders_daily":    [41_000, 52_500, 44_800, 61_200, 40_300, 47_900, 58_000, 43_100, 49_700, 66_400, 42_000, 45_500, 51_800, 40_900],
    "rev_finance_mart":    [18_400, 22_900, 31_700, 19_800, 24_100, 27_300, 16_500, 29_900, 21_200, 23_800, 35_600, 20_700, 19_100, 24_600],
    "rev_marketing_cube":  [612_000, 588_000, 1_904_000, 640_500, 701_000, 655_300, 598_800, 1_212_000, 633_000, 690_400, 610_700, 702_900, 644_100, 671_000],
    "rev_ops_snapshot":    [128_000, 96_400, 143_900, 111_700, 139_200, 104_800, 122_500, 131_600, 99_900, 117_300, 126_800, 108_200, 135_500, 119_400],
}
