"""Chapter 30: freshness before the figure. A fixed synthetic history
of four nightly feeds into the Westbrook warehouse and one derived
table, a contract and monitors per feed, a replay that sets the
thresholds, and a gate that sits beside the Chapter 29 result checks.
Standard library only; no model is called, every number is invented.
Seeds 300 and up."""

import datetime as dt
import random
import re
import statistics
from dataclasses import dataclass

from . import sqlgov as Q

D0 = dt.date(2027, 9, 1)  # a Wednesday
DAYS = 91  # 1 September to 30 November 2027
TRAIN_DAYS = 61  # thresholds are chosen on 1 September to 31 October
STEP = dt.timedelta(minutes=30)
START = dt.datetime.combine(D0, dt.time())
END = START + dt.timedelta(days=DAYS)
MONITORS = ("status", "arrival", "watermark", "volume", "nulls")
LEVELS = ("ok", "warn", "error")

# feed: due hour, rows on a Tuesday, relative noise, null column and
# its usual null rate, weekday factors Mon..Sun
FEEDS = {
    "orders": dict(
        due=(3, 0),
        base=1400,
        noise=0.04,
        col="customer_id",
        null=0.004,
        wk=(1.1, 1, 1, 1, 1, 0.45, 0.35),
        owner="Ray Marchant",
    ),
    "loads": dict(
        due=(3, 0),
        base=1100,
        noise=0.05,
        col="carrier_id",
        null=0.003,
        wk=(1.1, 1, 1, 1, 1, 0.45, 0.35),
        owner="Ray Marchant",
    ),
    "claims": dict(
        due=(4, 0),
        base=90,
        noise=0.12,
        col="amount",
        null=0.006,
        wk=(1.1, 1, 1, 1, 1, 0.4, 0.3),
        owner="Kasia Dziedzic",
    ),
    "notes": dict(
        due=(4, 30),
        base=1200,
        noise=0.06,
        col="text",
        null=0.002,
        wk=(1.1, 1, 1, 1, 1, 0.6, 0.5),
        owner="Kasia Dziedzic",
    ),
}
HOLIDAY = {
    dt.date(2027, 11, 25): 0.55,  # Thanksgiving, a Thursday
    dt.date(2027, 11, 26): 0.8,
}
# what the lab plants: (feed, kind, first day, days, parameter)
INCIDENTS = [
    ("loads", "late", dt.date(2027, 9, 14), 1, 210),
    ("orders", "partial", dt.date(2027, 9, 23), 1, 0.42),
    ("claims", "late", dt.date(2027, 9, 28), 1, 130),
    ("loads", "late", dt.date(2027, 10, 5), 1, 95),
    ("claims", "missing", dt.date(2027, 10, 12), 1, 0),
    ("notes", "empty", dt.date(2027, 10, 14), 1, 0),
    ("loads", "stall", dt.date(2027, 10, 19), 4, 0),
    ("orders", "duplicate", dt.date(2027, 10, 27), 1, 2.0),
    ("claims", "null_drift", dt.date(2027, 11, 2), 3, 0.18),
    ("orders", "partial", dt.date(2027, 11, 9), 1, 0.55),
    ("loads", "late", dt.date(2027, 11, 16), 1, 540),
    ("notes", "stall", dt.date(2027, 11, 17), 2, 0),
]
NULL_WINDOW = 14  # batches whose median is the null baseline
SLOW_P, SLOW_RANGE = 0.04, (30, 70)  # benign slow arrivals, minutes


def midnight(d):
    return dt.datetime.combine(d, dt.time())


def hours(a, b):
    return (b - a).total_seconds() / 3600


@dataclass
class Batch:
    feed: str
    day: dt.date
    due: dt.datetime
    arrival: dt.datetime
    status: str  # success or failed
    rows: int
    wm: dt.datetime  # newest event time in the batch
    source_max: dt.datetime  # newest event time at the source
    null_rate: float
    kind: str = ""
    ratio: float = None  # rows against the expected rows
    base_null: float = None


@dataclass
class Incident:
    feed: str
    kind: str
    first: dt.date
    days: int
    start: dt.datetime = None  # the breach begins
    end: dt.datetime = None  # a correct batch has landed


def make_history(
    seed=300,
    jitter=12.0,
    slow_p=SLOW_P,
    incidents=INCIDENTS,
    calendar=None,
    null_window=NULL_WINDOW,
):
    """Batches per feed, one a day, and the planted incidents with the
    interval in which the table was not current."""
    rng = random.Random(seed)
    hist = {f: [] for f in FEEDS}
    inc = [Incident(*i[:4]) for i in incidents]
    par = {id(x): i[4] for x, i in zip(inc, incidents)}
    for f, cfg in FEEDS.items():
        wm_prev = midnight(D0) - dt.timedelta(days=1)
        for i in range(DAYS):
            d = D0 + dt.timedelta(days=i)
            due = midnight(d) + dt.timedelta(
                hours=cfg["due"][0], minutes=cfg["due"][1]
            )
            delay = round(rng.gauss(-10, jitter))
            if rng.random() < slow_p:
                delay += round(rng.uniform(*SLOW_RANGE))
            fac = cfg["wk"][d.weekday()] * HOLIDAY.get(d, 1.0)
            rows = round(
                cfg["base"] * fac * (1 + rng.gauss(0, cfg["noise"]))
            )
            null = max(0.0, cfg["null"] * (1 + rng.gauss(0, 0.3)))
            b = Batch(
                f,
                d,
                due,
                due + dt.timedelta(minutes=delay),
                "success",
                rows,
                midnight(d),
                midnight(d),
                null,
            )
            for x in inc:
                if x.feed != f or not (
                    x.first <= d < x.first + dt.timedelta(days=x.days)
                ):
                    continue
                p = par[id(x)]
                b.kind = x.kind
                if x.kind == "late":
                    b.arrival = due + dt.timedelta(minutes=p)
                elif x.kind == "missing":
                    b.status, b.rows = "failed", 0
                    b.arrival = due - dt.timedelta(minutes=8)
                elif x.kind == "empty":
                    b.rows, b.null_rate = 0, None
                elif x.kind == "partial":
                    b.rows = round(b.rows * p)
                elif x.kind == "duplicate":
                    b.rows = round(b.rows * p)
                elif x.kind == "stall":
                    b.wm = (
                        wm_prev  # the extract re-read the last window
                    )
                elif x.kind == "null_drift":
                    b.null_rate = p
            if b.status == "success":
                wm_prev = b.wm
            hist[f].append(b)
    for x in inc:
        last = x.first + dt.timedelta(days=x.days - 1)
        first_b = hist[x.feed][(x.first - D0).days]
        x.start = first_b.due
        if x.kind == "late":
            x.end = first_b.arrival
        elif (last - D0).days + 1 < DAYS:
            x.end = hist[x.feed][(last - D0).days + 1].arrival
        else:
            x.end = END
    _prepare(hist, calendar, null_window)
    return hist, inc


def _prepare(hist, cal=None, null_window=NULL_WINDOW):
    """For every batch: its rows against the median of the last four
    same-weekday batches, and the null rate it is judged against. Only
    earlier batches are read. The null baseline is the median null rate
    of the last `null_window` batches."""
    for f, bs in hist.items():
        for i, b in enumerate(bs):
            prev = [
                bs[j].rows
                for j in range(i - 7, -1, -7)
                if bs[j].status == "success"
            ][:4]
            if len(prev) >= 3:
                exp = statistics.median(prev)
                if cal:
                    exp *= cal.get(b.day, 1.0)
                b.ratio = b.rows / exp if exp else None
            else:
                b.ratio = None
            pn = [
                x.null_rate
                for x in bs[max(0, i - null_window) : i]
                if x.null_rate is not None
            ]
            b.base_null = statistics.median(pn) if pn else None


@dataclass
class Contract:
    feed: str
    owner: str
    due: tuple
    grace: int = 75  # minutes after the due time
    late_error: int = 240  # minutes after the due time
    wm_warn: float = 30.0  # hours of event-time lag
    wm_error: float = 36.0
    band: float = 0.25  # volume: warn beyond, error beyond twice
    null_mult: float = 3.0
    null_floor: float = 0.02
    monitors: tuple = MONITORS


def default_contracts(**kw):
    return {
        f: Contract(f, c["owner"], c["due"], **kw)
        for f, c in FEEDS.items()
    }


def check(batches, c, t):
    """The monitors of contract `c`, as of time `t`, over the batches
    that exist then. Returns the level (0 ok, 1 warn, 2 error) and the
    reasons."""
    lvl, why = 0, []

    def flag(level, reason):
        nonlocal lvl
        lvl = max(lvl, level)
        why.append(reason)

    arrived = [b for b in batches if b.arrival <= t]
    ok = [b for b in arrived if b.status == "success"]
    due_today = [b for b in batches if b.due <= t]
    cur = due_today[-1] if due_today else None
    if "status" in c.monitors and cur and cur.arrival <= t:
        if cur.status == "failed":
            flag(2, "job_failed")
    if "arrival" in c.monitors and cur:
        got = cur.arrival <= t and cur.status == "success"
        mins = (t - cur.due).total_seconds() / 60
        if not got and mins >= c.grace:
            flag(2 if mins >= c.late_error else 1, "late")
    if not ok:
        return lvl, why
    last = ok[-1]
    if "watermark" in c.monitors:
        lag = hours(last.wm, t)
        if lag > c.wm_error:
            flag(2, f"event_lag {lag:.0f}h")
        elif lag > c.wm_warn:
            flag(1, f"event_lag {lag:.0f}h")
    if "volume" in c.monitors and last.ratio is not None:
        r = last.ratio
        if r == 0 or abs(r - 1) > 2 * c.band:
            flag(2, f"volume {r:.2f}")
        elif abs(r - 1) > c.band:
            flag(1, f"volume {r:.2f}")
    if (
        "nulls" in c.monitors
        and last.null_rate is not None
        and last.base_null is not None
    ):
        lim = max(c.null_mult * last.base_null, c.null_floor)
        if last.null_rate > lim:
            flag(2, f"nulls {last.null_rate:.3f}")
    return lvl, why


def ticks():
    n = int((END - START) / STEP)
    return [START + i * STEP for i in range(n)]


class Board:
    """The state of every table at every half hour, from one run of the
    monitors over the history."""

    def __init__(self, hist, contracts, extra=None):
        self.hist, self.contracts = dict(hist), contracts
        if extra:
            self.hist.update(extra)
        self.t = ticks()
        self.state = {}
        for f, bs in self.hist.items():
            c = contracts[f]
            self.state[f] = [check(bs, c, t) for t in self.t]

    def at(self, f, t):
        i = min(max(int((t - START) / STEP), 0), len(self.t) - 1)
        return self.state[f][i]

    def runs(self, f, min_level=1):
        """Contiguous runs of flagged ticks: (first, last, peak,
        reasons)."""
        out, cur = [], None
        for t, (lvl, why) in zip(self.t, self.state[f]):
            if lvl >= min_level:
                kinds = {w.split(" ")[0] for w in why}
                if cur is None:
                    cur = [t, t, lvl, kinds]
                else:
                    cur[1], cur[2] = t, max(cur[2], lvl)
                    cur[3] |= kinds
            elif cur is not None:
                out.append(tuple(cur))
                cur = None
        if cur is not None:
            out.append(tuple(cur))
        return out

    def breach(self, f, t):
        """If table `f` is flagged at `t`: when the run began, the
        newest event time of the last batch before it, the level and
        the reasons."""
        lvl, why = self.at(f, t)
        if lvl == 0:
            return None
        i = min(max(int((t - START) / STEP), 0), len(self.t) - 1)
        j = i
        while j > 0 and self.state[f][j - 1][0] >= 1:
            j -= 1
        began = self.t[j]
        good = [
            b
            for b in self.hist[f]
            if b.arrival < began and b.status == "success"
        ]
        wm = max((b.wm for b in good), default=None)
        return dict(
            level=lvl,
            since=began,
            last_good=wm,
            why=why,
            owner=self.contracts[f].owner,
        )


def truth_breach(inc, f, t):
    return any(x.feed == f and x.start <= t < x.end for x in inc)


# ------------------------------------------------------------ scoring
def score(
    board,
    inc,
    feeds=None,
    day_lo=0,
    day_hi=DAYS,
    min_level=1,
    kinds=None,
):
    """Episodes against the planted incidents inside a window of days:
    false episodes, incidents missed, mean detection delay in minutes
    (breach start to the first flagged tick)."""
    lo = midnight(D0 + dt.timedelta(days=day_lo))
    hi = midnight(D0 + dt.timedelta(days=day_hi))
    feeds = feeds or list(FEEDS)
    false = missed = 0
    delays = []
    hit = covered = total = 0
    for f in feeds:
        runs = [r for r in board.runs(f, min_level) if lo <= r[0] < hi]
        mine = [
            x
            for x in inc
            if x.feed == f
            and lo <= x.start < hi
            and (kinds is None or x.kind in kinds)
        ]
        for r in runs:
            if not any(
                r[0] <= x.end + 2 * STEP and r[1] >= x.start
                for x in mine
            ):
                false += 1
        for x in mine:
            for t, (lvl, _) in zip(board.t, board.state[f]):
                if x.start <= t < x.end:
                    total += 1
                    covered += lvl >= min_level
            first = None
            for t, (lvl, _) in zip(board.t, board.state[f]):
                if x.start <= t < x.end and lvl >= min_level:
                    first = t
                    break
            if first is None:
                missed += 1
            else:
                hit += 1
                delays.append((first - x.start).total_seconds() / 60)
    return dict(
        false=false,
        missed=missed,
        hit=hit,
        delay=(sum(delays) / len(delays)) if delays else None,
        delays=delays,
        covered=covered,
        total=total,
    )


def false_episodes(board, inc, lo=0, hi=DAYS):
    """The flagged runs inside a window of days that overlap no
    planted breach: (feed, first, last, reasons)."""
    a = midnight(D0 + dt.timedelta(days=lo))
    b = midnight(D0 + dt.timedelta(days=hi))
    out = []
    for f in board.state:
        for r in board.runs(f):
            if not a <= r[0] < b:
                continue
            if not any(
                x.feed == f
                and r[0] <= x.end + 2 * STEP
                and r[1] >= x.start
                for x in inc
            ):
                out.append((f, r[0], r[1], sorted(r[3])))
    return out


def only(monitor, **kw):
    return default_contracts(monitors=(monitor,), **kw)


# ------------------------------------------------------ derived table
def scorecard_batches(hist, hour=6, every=None):
    """A derived table built from loads and claims: one build a day at
    `hour`, or every `every` hours. A build is always a success; its
    watermark is the older of the watermarks of the batches that had
    arrived."""
    out = []
    t = START + dt.timedelta(hours=hour)
    step = dt.timedelta(hours=every or 24)
    while t < END:
        wms = []
        for f in ("loads", "claims"):
            ok = [
                b
                for b in hist[f]
                if b.arrival <= t and b.status == "success"
            ]
            wms.append(max(b.wm for b in ok) if ok else START)
        out.append(
            Batch(
                "scorecard",
                t.date(),
                t,
                t + dt.timedelta(minutes=5),
                "success",
                1,
                min(wms),
                t,
                0.0,
            )
        )
        t += step
    return out


PROMISE_H = 10  # the scorecard is promised current by 10:00


def scorecard_stale_ticks(batches, promise=PROMISE_H, skip=None):
    """Half hours at which the derived table is behind: from the hour
    it is promised, its watermark is older than that day's midnight.
    `skip` is an optional (first, last) pair of dates left out."""
    n = 0
    for t in ticks():
        built = [b for b in batches if b.arrival <= t]
        if not built or t.hour < promise:
            continue
        if skip and skip[0] <= t.date() <= skip[1]:
            continue
        if built[-1].wm < midnight(t.date()):
            n += 1
    return n


def scorecard_contract(**kw):
    kw = dict(
        dict(
            grace=75,
            late_error=240,
            wm_warn=33.0,
            wm_error=42.0,
            monitors=("status", "arrival", "watermark"),
        ),
        **kw,
    )
    return Contract("scorecard", "Kasia Dziedzic", (6, 0), **kw)


# --------------------------------------------------------------- asks
KINDS = (
    ("claim_count", ("claims", "loads"), 0.35),
    ("claim_value", ("claims", "loads"), 0.20),
    ("late_loads", ("loads",), 0.20),
    ("avg_weight_kg", ("loads",), 0.10),
    ("note_lookup", ("notes",), 0.15),
)


def make_asks(seed=301, per_day=8):
    rng = random.Random(seed)
    out = []
    for i in range(DAYS):
        d = D0 + dt.timedelta(days=i)
        for _ in range(per_day):
            t = midnight(d) + dt.timedelta(
                minutes=rng.randrange(8 * 60, 18 * 60)
            )
            r, acc = rng.random(), 0.0
            for name, tables, p in KINDS:
                acc += p
                if r < acc:
                    break
            out.append(dict(t=t, kind=name, tables=tables))
    return out


def decide(board, tables, t, arm):
    """What an arm does with an ask at time t: serve, label or block."""
    if arm == "ungated":
        return "serve"
    worst = 0
    for f in tables:
        if f in board.state:
            worst = max(worst, board.at(f, t)[0])
    if arm == "contract":
        return ("serve", "label", "block")[worst]
    return "block" if worst else "serve"


ARMS = ("ungated", "status", "arrival", "contract")


def arm_board(hist, arm, **kw):
    mons = {
        "status": ("status",),
        "arrival": ("status", "arrival"),
    }.get(arm, MONITORS)
    return Board(hist, default_contracts(monitors=mons, **kw))


def run_asks(hist, inc, asks, arm, board=None, lo=0, hi=DAYS):
    board = board or arm_board(hist, arm)
    a, b = midnight(D0 + dt.timedelta(days=lo)), midnight(
        D0 + dt.timedelta(days=hi)
    )
    r = dict(
        asks=0,
        in_breach=0,
        served=0,
        labelled=0,
        blocked=0,
        false_block=0,
    )
    for q in asks:
        if not a <= q["t"] < b:
            continue
        r["asks"] += 1
        bad = any(truth_breach(inc, f, q["t"]) for f in q["tables"])
        act = decide(board, q["tables"], q["t"], arm)
        if bad:
            r["in_breach"] += 1
            r[
                {
                    "serve": "served",
                    "label": "labelled",
                    "block": "blocked",
                }[act]
            ] += 1
        elif act == "block":
            r["false_block"] += 1
    return r


# ----------------------------------- the gate in the Chapter 29 path
PLAN_TABLE = re.compile(
    r"^(?:SCAN|SEARCH|BLOOM FILTER ON)\s+(?:main\.)?(\w+)"
)


def tables_read(sql, session):
    """The tables a statement reads, as the engine's own query plan
    names them: quoting, commas, subqueries and names that appear only
    inside string literals cannot fool it. Nothing is run."""
    cur = session.con.execute("explain query plan " + sql)
    tabs = set()
    for row in cur.fetchall():
        m = PLAN_TABLE.match(row[3])
        if m and m.group(1) in Q.SCHEMA:
            tabs.add(m.group(1))
    return sorted(tabs)


def freshness_gate(sql, session, board, now):
    """The stale-source check, which sits beside the fan-out and unit
    checks. Returns the action, the tables read and, for each flagged
    table, the breach."""
    tabs = tables_read(sql, session)
    br = {}
    for t in tabs:
        if t in board.state:
            x = board.breach(t, now)
            if x:
                br[t] = x
    if not br:
        act = "serve"
    elif any(x["level"] == 2 for x in br.values()):
        act = "block"
    else:
        act = "label"
    return dict(action=act, tables=tabs, breaches=br)


def stamp(x):
    return x.strftime("%Y-%m-%d %H:%M")


def label_text(g):
    parts = []
    for t, x in sorted(g["breaches"].items()):
        lg = stamp(x["last_good"]) if x["last_good"] else "unknown"
        parts.append(
            f"{t}: {LEVELS[x['level']]} since {stamp(x['since'])} "
            f"({', '.join(x['why'])}); complete through {lg}; "
            f"owner {x['owner']}"
        )
    return "; ".join(parts)


def answer(sql, session, board, now, gated=True):
    """Validate, check freshness, run, check the result. Returns a
    dict with the verdict, the gate, the rows and the flags."""
    v = Q.validate(sql, session)
    if not v.ok:
        return dict(action="refused", why=v.code)
    g = (
        freshness_gate(sql, session, board, now)
        if gated
        else dict(action="serve", tables=[], breaches={})
    )
    if g["action"] == "block":
        return dict(action="block", gate=g, rows=None, flags=[])
    cols, rows, _, _ = Q.run(sql, session)
    flags = Q.result_checks(sql, session, cols, rows)
    return dict(
        action=g["action"], gate=g, rows=rows, cols=cols, flags=flags
    )


# ------------------------------------------------- choosing thresholds
VOLUME_KINDS = ("partial", "duplicate", "empty")
GRACE = (15, 30, 45, 60, 75, 90, 120, 180)
BANDS = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60)
WMS = (26.0, 27.0, 28.0, 29.0, 30.0, 32.0, 34.0, 36.0)


def sweep_grace(hist, inc, grid=GRACE, hi=TRAIN_DAYS):
    rows = []
    for g in grid:
        b = Board(hist, only("arrival", grace=g, late_error=10**6))
        s = score(
            b, inc, day_lo=0, day_hi=hi, kinds=("late", "missing")
        )
        rows.append((g, s["false"], s["missed"], s["delay"]))
    return rows


def sweep_band(hist, inc, feed, grid=BANDS, hi=TRAIN_DAYS, lo=0):
    out = []
    for g in grid:
        cs = only("volume", band=g)
        b = Board({feed: hist[feed]}, {feed: cs[feed]})
        s = score(
            b,
            inc,
            feeds=[feed],
            day_lo=lo,
            day_hi=hi,
            kinds=VOLUME_KINDS,
        )
        out.append((g, s["false"], s["missed"], s["delay"]))
    return out


def sweep_wm(hist, inc, grid=WMS, hi=TRAIN_DAYS):
    out = []
    for w in grid:
        b = Board(hist, only("watermark", wm_warn=w, wm_error=w + 6))
        s = score(
            b, inc, day_lo=0, day_hi=hi, kinds=("stall", "missing")
        )
        out.append((w, s["false"], s["missed"], s["delay"]))
    return out


def choose(rows, col=1):
    """The first setting in the grid with no false episodes."""
    for r in rows:
        if r[col] == 0:
            return r[0]
    return rows[-1][0]


def chosen_contracts(hist, inc, monitors=MONITORS):
    """The contract whose thresholds are the smallest with no false
    episode on the training days: one grace and one watermark limit for
    all feeds, one volume band per feed."""
    g = choose(sweep_grace(hist, inc))
    w = choose(sweep_wm(hist, inc))
    cs = {}
    for f, c in FEEDS.items():
        band = choose(sweep_band(hist, inc, f))
        cs[f] = Contract(
            f,
            c["owner"],
            c["due"],
            grace=g,
            wm_warn=w,
            wm_error=w + 6,
            band=band,
            monitors=monitors,
        )
    return cs


# ------------------------------------------------ what a stall does
def stale_db(D, wm_day):
    """The Chapter 29 warehouse as it would stand if the loads feed had
    stalled with its newest event on `wm_day`: loads shipped later are
    absent, every other table is complete."""
    con = Q.build_db(D)
    con.execute("delete from loads where ship_date > ?", (wm_day,))
    con.commit()
    return con


def figures(con, D, month="September"):
    """claim_count per carrier, claim_value per carrier and late_loads
    at one site, for a month, over `con`."""
    sess = Q.Session(con, "ops_analyst")
    w = Q.window(month)
    cnt, val = {}, {}
    for c in D["carriers"]:
        cid = c["carrier_id"]
        cnt[cid] = sess.con.execute(
            Q.compile_metric("claim_count", carrier=cid, **w)
        ).fetchone()[0]
        val[cid] = sess.con.execute(
            Q.compile_metric("claim_value", carrier=cid, **w)
        ).fetchone()[0]
    late = sess.con.execute(
        Q.compile_metric("late_loads", site="KCY-02", **w)
    ).fetchone()[0]
    sess.close()
    return cnt, val, late
