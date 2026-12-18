"""Ingestion, batch extracts and change data capture (Chapter 9).

A week of changes to the TMS active-shipment table, as the TMS commits
them, and the copies that different feeds build from it: the nightly
cursor extract that feeds the EDW at 06:40, a log-based change feed
with three candidate loaders, and the hand-over from a table copy to
the log. Everything is deterministic (seeded) and synthetic; no model
is called. The population is a scale-down: 20,000 active shipments and
about 2,500 changes a day, so that a week runs in a second.

Sections: 1 the source and its log; 2 the nightly extract; 3 delivery
schedules and loaders; 4 bootstrapping a copy from table plus log;
5 reconciliation; 6 how soon a copy learns of a delivery.
"""
from __future__ import annotations

import random
import zlib
from dataclasses import dataclass

DAY = 1440
EXTRACT_AT = 400                    # 06:40, minutes after midnight
STATUS = ["PICKED", "LOADED", "IN_TRANSIT", "DELIVERED"]
BASE_KEYS = 20000
ROWS_PER_S = 20_000                 # a full-table copy's read rate


# ---------------------------------------------------- 1. source and log
@dataclass(frozen=True)
class Change:
    lsn: int          # log position, rising in commit order
    commit: int       # minute of the week the transaction committed
    stamp: int        # updated_at as the statement wrote it
    op: str           # I insert, U update, D delete
    key: str
    ver: int          # row version after this change
    sidx: int         # index into STATUS
    amount: int = 0   # cents (Harrow & Pike orders)


def build_week(seed: int = 9, days: int = 7) -> list[Change]:
    """The week's log in commit order. Planted: hard deletes; a billing
    close that opens transactions at about 06:00 and commits them just
    after the 06:40 extract (so updated_at is older than the cursor);
    one ten-hour transaction; and a Wednesday 14:20 bulk fix that left
    updated_at alone; fifteen cancellations a day that follow an update
    by three minutes; and, on Wednesday from 12:05, thirty-six loads
    cancelled in as many minutes. Sixty hot loads take a third of the
    updates."""
    r = random.Random(seed)
    key = lambda i: f"WB-{300000 + i}"
    hot, plain = range(200, 260), range(500, BASE_KEYS)
    tx = []                                  # intents before ordering
    for i in range(BASE_KEYS):
        tx.append((-1, -1, "I", key(i), r.choice([0, 1, 1, 2])))
    nxt = BASE_KEYS
    for d in range(days):
        m0 = d * DAY

        def at():
            return m0 + int(r.triangular(0, DAY, 720))

        def pick(share):
            return key(r.choice(hot) if r.random() < share
                       else r.choice(plain))
        for _ in range(r.randint(2300, 2800)):
            t = at()
            tx.append((t, t, "U", pick(0.33), 0))
        for _ in range(150):
            t = at()
            tx.append((t, t, "I", key(nxt), 0))
            nxt += 1
        for _ in range(r.randint(14, 24)):
            t = at()
            tx.append((t, t, "D", pick(0), 0))
        for _ in range(15):
            t, k = at(), pick(0)
            tx.append((t, t, "U", k, 0))
            tx.append((t + 3, t + 3, "D", k, 0))
        for _ in range(12):                  # the billing close
            tx.append((m0 + 405 + r.randint(0, 50),
                       m0 + 360 + r.randint(0, 35), "U", pick(0), 0))
        if d == 3:
            tx.append((m0 + 800, m0 + 200, "U", key(17), 0))
        if d == 2:
            for j in range(36):
                tx.append((m0 + 725 + j, m0 + 725 + j, "D", pick(0), 0))
            for j in range(40):
                tx.append((m0 + 860, -2, "U", key(100 + j), 0))
    tx.sort(key=lambda x: x[0])
    out, cur, lsn = [], {}, 0
    for commit, stamp, op, k, s0 in tx:
        if op == "I":
            if k in cur:
                continue
            cur[k] = [1, s0, commit]
            ch = Change(lsn + 1, commit, commit, "I", k, 1, s0)
        else:
            if cur.get(k) is None:
                continue
            ver, sidx, last = cur[k]
            if op == "D":
                cur[k] = None
                ch = Change(lsn + 1, commit, stamp, "D", k,
                            ver + 1, sidx)
            else:
                sidx = min(sidx + 1, 3)
                st = last if stamp == -2 else stamp
                cur[k] = [ver + 1, sidx, st]
                ch = Change(lsn + 1, commit, st, "U", k, ver + 1, sidx)
        lsn += 1
        out.append(ch)
    return out


def state_at(log: list[Change], t: int) -> dict[str, Change]:
    """The table as the source holds it after every commit up to t."""
    rows: dict[str, Change] = {}
    for c in log:
        if c.commit <= t:
            if c.op == "D":
                rows.pop(c.key, None)
            else:
                rows[c.key] = c
    return rows


# ----------------------------------------------------- 2. nightly batch
def run_batch(log, nights=7, lookback=0, full=False, stall_from=None):
    """Nightly cursor extract at 06:40: select rows whose updated_at is
    past the cursor, merge them by key. Returns the nightly records and
    the target table."""
    target = dict(state_at(log, -1))
    cursor, nightly = -1, []
    for n in range(1, nights + 1):
        run_t = n * DAY + EXTRACT_AT
        src = state_at(log, run_t)
        if stall_from is not None and n >= stall_from:
            sel = {}
        elif full:
            sel = dict(src)
        else:
            lo = cursor - lookback if cursor >= 0 else cursor
            sel = {k: v for k, v in src.items()
                   if lo < v.stamp <= run_t}
        if full and sel:
            target = {}
        for k, v in sel.items():
            if k not in target or v.ver >= target[k].ver:
                target[k] = v
        if sel and not full:
            cursor = max(v.stamp for v in sel.values())
        nightly.append({"night": n, "rows": len(sel),
                        "status": "SUCCESS", "at": run_t})
    return nightly, target


# ----------------------------------- 3. delivery schedules and loaders
def schedule(log: list[Change], kind: str, seed: int = 5):
    """The order in which a change feed delivers the log."""
    r = random.Random(seed)
    if kind == "clean":
        return list(log)
    if kind == "duplicated":
        out = []
        for c in log:
            out.append(c)
            if r.random() < 0.04:
                out.append(c)
        return out
    if kind == "late":
        def late(i):
            delay = r.randint(300, 500) if r.random() < 0.08 else 0
            return i + r.uniform(0, 20) + delay
        order = sorted(range(len(log)), key=late)
        return [log[i] for i in order]
    if kind == "retried":
        k = int(len(log) * 0.6)
        return log[:k] + log[(k // 500) * 500:]
    raise ValueError(kind)


SCHEDULES = ("clean", "duplicated", "late", "retried")


class Crash(Exception):
    pass


class InsertOnly:
    """INSERT with no conflict handling, UPDATE and DELETE by key."""
    name = "insert-only"

    def __init__(self):
        self.rows = {}

    def delivered(self):
        return sum(v.sidx == 3 for v in self.rows.values())

    def apply(self, c):
        if c.op == "I":
            if c.key in self.rows:
                raise Crash(f"duplicate key {c.key}")
            self.rows[c.key] = c
        elif c.key not in self.rows:
            raise Crash(f"{c.op} of missing key {c.key}")
        elif c.op == "U":
            self.rows[c.key] = c
        else:
            del self.rows[c.key]


class UpsertArrival:
    """Upsert and delete in arrival order."""
    name = "upsert-arrival"

    def __init__(self):
        self.rows = {}

    def delivered(self):
        return sum(v.sidx == 3 for v in self.rows.values())

    def apply(self, c):
        if c.op == "D":
            self.rows.pop(c.key, None)
        else:
            self.rows[c.key] = c


class GuardedMerge:
    """Apply a change only if its lsn is past the key's last lsn, and
    keep a tombstone for each delete for `horizon` deliveries."""
    name = "guarded-merge"

    def __init__(self, horizon=None):
        self.rows, self.last, self.dead = {}, {}, []
        self.horizon, self.n = horizon, 0

    def apply(self, c):
        self.n += 1
        if c.lsn > self.last.get(c.key, 0):
            self.last[c.key] = c.lsn
            if c.op == "D":
                self.rows.pop(c.key, None)
                self.dead.append((self.n, c.key))
            else:
                self.rows[c.key] = c
        if self.horizon:
            while self.dead and self.n - self.dead[0][0] > self.horizon:
                self.last.pop(self.dead.pop(0)[1], None)

    def delivered(self):
        return sum(v.sidx == 3 for v in self.rows.values())


LOADERS = (InsertOnly, UpsertArrival, GuardedMerge)


def replay(log, loader_cls, kind, **kw):
    """Run one loader under one schedule and compare with the oracle,
    the table recomputed in lsn order from the whole log."""
    oracle = state_at(log, 10 ** 9)
    ld = loader_cls(**kw)
    try:
        for c in schedule(log, kind):
            ld.apply(c)
    except Crash as e:
        return "CRASH", str(e), ld
    bad = len(set(ld.rows) ^ set(oracle)) + sum(
        1 for k in oracle
        if k in ld.rows and ld.rows[k].ver != oracle[k].ver)
    want = sum(v.sidx == 3 for v in oracle.values())
    off = abs(ld.delivered() - want)
    verdict = "PASS" if bad == 0 and off == 0 else "WRONG"
    return verdict, (bad, off), ld


# --------------------------------------------- 4. table plus log: boot
def bootstrap(log, mode, t0=2 * DAY + 720, chunk=2500, step=5, delay=8,
              gap=30):
    """Build a copy from a table read plus the log. The table is read
    in chunks of keys, one chunk every `step` minutes, each taking
    `delay` minutes to reach the target. Modes: gap (start the log
    `gap` minutes after the first read), overwrite (log from t0, chunks
    applied blindly over it) and watermark (drop from a chunk every
    key the log changed while it was in flight)."""
    keys = sorted({c.key for c in log if c.commit <= t0 + 60})
    start = t0 + (gap if mode == "gap" else 0)
    ev = [(c.commit, 1, c) for c in log if c.commit >= start]
    for i in range(0, len(keys), chunk):
        t_read = t0 + step * (i // chunk)
        t_apply = t_read + delay
        src = state_at(log, t_read)
        rows = [src[k] for k in keys[i:i + chunk] if k in src]
        if mode == "watermark":
            moved = {c.key for c in log
                     if t_read <= c.commit <= t_apply}
            rows = [c for c in rows if c.key not in moved]
        ev += [(t_apply, 2, c) for c in rows]
    ev.sort(key=lambda e: (e[0], e[1]))
    target, seen = {}, {}
    for _, kind, c in ev:
        if kind == 2 and mode != "overwrite" \
                and c.lsn < seen.get(c.key, 0):
            continue
        seen[c.key] = c.lsn
        if c.op == "D":
            target.pop(c.key, None)
        else:
            target[c.key] = c
    return target, state_at(log, max(c.commit for c in log))


# -------------------------------------------------- 5. reconciliation
def reconcile(source, target):
    missing = sorted(k for k in source if k not in target)
    orphan = sorted(k for k in target if k not in source)
    stale = sorted(k for k in source if k in target
                   and target[k].ver < source[k].ver)
    return {"missing": missing, "orphan": orphan, "stale": stale}


def buckets(state, n=1024):
    """One digest per hash bucket of keys: compare 1,024 numbers first,
    then read only the buckets that differ."""
    acc = [0] * n
    for k, c in state.items():
        row = zlib.crc32(f"{k}:{c.ver}".encode())
        acc[zlib.crc32(k.encode()) % n] ^= row
    return acc


def differing_buckets(a, b, n=1024):
    da, db = buckets(a, n), buckets(b, n)
    return [i for i, (x, y) in enumerate(zip(da, db)) if x != y]


def repair(source, target, bad, n=1024):
    """Re-read only the keys in the differing buckets from the source:
    set the source row, or delete a key the source no longer holds."""
    out, bad = dict(target), set(bad)
    for k in set(source) | set(target):
        if zlib.crc32(k.encode()) % n in bad:
            if k in source:
                out[k] = source[k]
            else:
                out.pop(k, None)
    return out


# ---------------------------------------------- 6. when a copy learns
def visible_nightly(commit):
    """Minute at which a 06:40 extract can first carry the change."""
    day = commit // DAY
    t = day * DAY + EXTRACT_AT
    return t if t >= commit else t + DAY


def visible_cdc(commit, every=5, apply_min=1):
    """Micro-batch apply every `every` minutes, taking `apply_min`."""
    return -(-commit // every) * every + apply_min


def delivery_lags(log, visible):
    """Minutes from commit to visibility for each DELIVERED change."""
    done, out = set(), []
    for c in log:
        if c.commit >= 0 and c.op == "U" and c.sidx == 3 \
                and c.key not in done:
            out.append(visible(c.commit) - c.commit)
        if c.sidx == 3:
            done.add(c.key)
    return sorted(out)


def pct(xs, p):
    return xs[min(len(xs) - 1, int(len(xs) * p))]


def planted(log):
    """Keys behind each planted failure, for attribution."""
    bulk = {c.key for c in log if c.commit == 2 * DAY + 860
            and c.stamp < c.commit}
    stuck = {c.key for c in log if c.commit - c.stamp >= 600} - bulk
    late = {c.key for c in log if 0 < c.commit - c.stamp < 600} - bulk
    gone = {c.key for c in log if c.op == "D"}
    return {"bulk fix": bulk, "late commit": late,
            "ten-hour transaction": stuck, "hard delete": gone}


def cdc_target_at(log, t):
    """The micro-batch copy at minute t: every change whose apply has
    finished by t, in log order."""
    ld = GuardedMerge()
    for c in log:
        if visible_cdc(c.commit) <= t:
            ld.apply(c)
    return ld.rows
