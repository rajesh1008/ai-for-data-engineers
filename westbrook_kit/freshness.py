"""Freshness checks: the difference between 'the job ran' and 'the data is current'."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


@dataclass
class FreshnessResult:
    check: str
    passed: bool
    detail: str


def partition_date_check(log: list[dict], as_of: dt.date, max_lag_days: int = 1) -> FreshnessResult:
    """The check most estates actually run: is there a recent successful partition?"""
    ok = [r for r in log if r["run_status"] == "SUCCESS"]
    latest = max(r["partition_date"] for r in ok)
    lag = (as_of - latest).days
    return FreshnessResult("partition_date", lag <= max_lag_days, f"latest successful partition {latest}, lag {lag} day(s)")


def content_check(log: list[dict], as_of: dt.date, min_rows: int = 500) -> FreshnessResult:
    """The check that would have caught the stall: when did a partition last carry real rows?"""
    real = [r for r in log if r["run_status"] == "SUCCESS" and r["rows_written"] >= min_rows]
    latest = max(r["partition_date"] for r in real)
    lag = (as_of - latest).days
    return FreshnessResult("content", lag <= 1, f"latest partition with >= {min_rows} rows {latest}, lag {lag} day(s)")
