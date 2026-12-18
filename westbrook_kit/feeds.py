"""The feeds around the ingestion copies (Chapter 9): the replica
monitor, the log-retention runway of a replication slot, carriers' EDI
estimates, the feed cards that name an owner for every path, Harrow &
Pike's four revenue feeds and Saltmarsh's single feed. Synthetic and
deterministic; no model is called.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import ingest as I

# --------------------------------------------- 1. the replica monitor
LIMIT_MIN = 5                 # contract of 19 June: lag at most 5 min


def replica_monitor(stall_at=612, stall_len=47, horizon=720):
    """Month-end report on the replica, Tuesday 30 June. From minute
    `stall_at` replay waits on a conflicting query for `stall_len`
    minutes (max_standby_streaming_delay = -1). The receiver stays
    connected throughout. A heartbeat row is written on the primary
    every minute; content lag is the age of the newest heartbeat the
    replica can read."""
    rows, seen = [], 0
    for t in range(horizon):
        if not stall_at <= t < stall_at + stall_len:
            seen = t
        rows.append({"t": t, "connected": True,
                     "content_lag": t - seen})
    return rows


def first_breach(rows, key):
    for r in rows:
        if key(r):
            return r["t"]
    return None


def answers_served_stale(rows, gate, every=5):
    """Q01 answers (one every five minutes) read while the content was
    older than the contract allows, given the minute `gate` closes."""
    return sum(1 for r in rows if r["t"] % every == 0
               and r["content_lag"] > LIMIT_MIN
               and (gate is None or r["t"] < gate))


# ------------------------------------------ 2. replication-slot runway
WAL_GB_PER_H = {"quiet night": 0.6, "business day": 1.9,
                "month-end close": 11.5}
WAL_FREE_GB = 180
SLOT_CAP_GB = 100            # a max_slot_wal_keep_size candidate
RESNAPSHOT_ROWS = 410_000_000
SNAPSHOT_ROWS_PER_S = 20_000


def slot_runway():
    out = []
    for name, rate in WAL_GB_PER_H.items():
        out.append((name, rate, WAL_FREE_GB / rate, SLOT_CAP_GB / rate))
    return out


def resnapshot_hours():
    return RESNAPSHOT_ROWS / SNAPSHOT_ROWS_PER_S / 3600


# ---------------------------------------------------- 3. carriers' EDI
def edi_messages():
    """Six loads, four status messages each from Lakeshore Line. The
    carrier's gateway was down from 09:10 to 10:40 (minutes 550 to
    640); its backlog arrives at 10:41 newest first, and two messages
    are sent twice. (load, sent, received, estimate), all minutes."""
    msgs = []
    for i in range(6):
        arrival = 700 + 25 * i
        for j in range(4):
            sent = 500 + 40 * j + 3 * i
            est = arrival + (45 - 15 * j) * (1 if i % 2 else -1)
            down = 550 <= sent <= 640
            recv = 641 + (700 - sent) // 20 if down else sent
            msgs.append((f"LD-{i + 1}", sent, recv, est))
    msgs += [msgs[5], msgs[10]]
    return msgs, {f"LD-{i + 1}": 700 + 25 * i for i in range(6)}


def edi_estimates(msgs, now=660):
    """Latest estimate by two rules: last received, and latest sent by
    the carrier, after dropping repeats of (load, sent)."""
    seen, uniq = set(), []
    for m in msgs:
        if (m[0], m[1]) not in seen:
            seen.add((m[0], m[1]))
            uniq.append(m)
    a, b = {}, {}
    for m in sorted(uniq, key=lambda m: m[2]):
        if m[2] <= now:
            a[m[0]] = m
    for m in sorted(uniq, key=lambda m: (m[1], m[2])):
        if m[2] <= now:
            b[m[0]] = m
    return len(msgs), len(uniq), a, b


# ------------------------------------------------------- 4. feed cards
PROMISES = ("content_lag", "deletes", "late_commits", "schema",
            "replay", "runbook")


@dataclass
class Card:
    feed: str
    mechanism: str
    owner: str | None
    promises: dict = field(default_factory=dict)   # True, False, None

    def gaps(self):
        g = [p for p in PROMISES if self.promises.get(p) is False]
        return (["owner"] if not self.owner else []) + g


def cards(stage="23 June"):
    A = dict
    out = [
        Card("TMS to EDW, nightly extract",
             "cursor on updated_at, 06:40", "Ray Marchant",
             A(content_lag=True, deletes=False, late_commits=False,
               schema=False, replay=True, runbook=False)),
        Card("TMS to replica", "physical streaming replication",
             "Erik Lundgren",
             A(content_lag=False, deletes=True, late_commits=None,
               schema=True, replay=None, runbook=False)),
        Card("Extract to lakehouse", "same file, loaded 07:30", None,
             A(content_lag=False, deletes=False, late_commits=False,
               schema=False, replay=False, runbook=False)),
        Card("Carriers' EDI to TMS", "214 messages, last received wins",
             "Erik Lundgren",
             A(content_lag=False, deletes=None, late_commits=False,
               schema=False, replay=False, runbook=False)),
        Card("POD images to archive", "scanner drop, within 1 h",
             "Kasia Dziedzic",
             A(content_lag=True, deletes=None, late_commits=None,
               schema=None, replay=True, runbook=False)),
    ]
    if stage == "10 July":
        out[0].promises.update(deletes=True, late_commits=True,
                               schema=True, runbook=True)
        out[1].promises.update(content_lag=True, runbook=True)
        out[2].owner = "Erik Lundgren"
        out[2].promises.update(deletes=True, late_commits=True,
                               schema=True, replay=True, runbook=True,
                               content_lag=True)
        out[3].promises.update(content_lag=True, late_commits=True,
                               replay=True, runbook=True)
        out[4].promises.update(runbook=True)
        out[3].mechanism = "214 messages, ordered by carrier time"
        out[0].mechanism = "cursor, 240-min lookback, weekly digests"
    return out


# ------------------------------------------------- 5. Harrow & Pike
def harrow_orders(seed=19, n=61_500):
    """One day of orders. Per order: insert (cents), 22% adjusted once,
    0.8% cancelled (hard delete), 2% committed late. Returns the
    source's final revenue and each feed's figure, in dollars."""
    r = random.Random(seed)
    orders = []
    for i in range(n):
        t = int(r.triangular(0, I.DAY, 1000))
        amt = int(max(1500, r.gauss(6200, 2400)))
        adj = 0
        if r.random() < 0.22:
            adj = int(amt * r.uniform(-0.12, 0.08))
        gone = r.random() < 0.008
        late = r.random() < 0.02
        orders.append((t, amt, adj, gone, late))
    return orders


def harrow_feeds(orders, fixed=False, stall_at=910, dup=0.004, seed=23):
    r = random.Random(seed)
    truth = sum(a + j for t, a, j, g, l in orders if not g)
    # A: CDC, at-least-once, into an append-only table; revenue is
    # the sum over insert events
    a = sum(amt for t, amt, adj, g, l in orders)
    dup_amt = sum(amt for t, amt, adj, g, l in orders
                  if r.random() < dup)
    a += dup_amt
    # B: hourly cursor pull: late commits missed, deletes never seen
    b = sum(amt + adj for t, amt, adj, g, l in orders if not l)
    # C: nightly replace from an input that stalled at `stall_at`
    c = sum(amt + adj for t, amt, adj, g, l in orders
            if not g and t < stall_at)
    if fixed:
        a = b = c = truth
    return {"truth": truth / 100, "rev_orders_daily": a / 100,
            "rev_ops_snapshot": b / 100, "rev_marketing_cube": c / 100,
            "duplicates": dup_amt / 100 if not fixed else 0.0}


# -------------------------------------------------------- 6. Saltmarsh
SALTMARSH_EVENTS_PER_YEAR = 1_900_000


def saltmarsh_cards():
    return [Card("Dispatch DB to read replica",
                 "physical streaming replication", "Dana Whitcombe",
                 dict(content_lag=False, deletes=True,
                      late_commits=None, schema=True, replay=None,
                      runbook=False))]
