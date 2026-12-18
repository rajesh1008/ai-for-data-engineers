"""Chapter 31: an autopsy of a nine-day stall. A fixed synthetic
history of the four nightly feeds from 1 December 2027 to 31 January
2028 with two stalls of the loads feed (the four days of Chapter 30 and
a nine-day one that begins on Monday 3 January 2028), a month of
carrier shipments, the figures that were served from the stale table
and to whom, the recall list built from that log, and a blameless
review generated from the same facts. The history, the contract and the
gate are Chapter 30's (`fresh30`, re-read with a different first day);
the governed answer is Chapter 29's (`sqlgov`) and the on-time figure
is Chapter 1's (`shipment_answer.on_time_figures`). Standard library
only; no model is called, every number is invented. Seeds 310 to 313.
"""

import datetime as dt
import pathlib
import random
import re
import types
from dataclasses import dataclass, field, replace
from functools import lru_cache

from . import fresh30 as F0
from . import shipment_answer as S
from . import sqlgov as Q

D0 = dt.date(2027, 12, 1)  # a Wednesday
DAYS = 62  # 1 December 2027 to 31 January 2028


def _window(d0, days):
    """Chapter 30's module with another first day and length. Its
    source is read and two constants replaced; nothing in `fresh30` or
    its pinned outputs changes."""
    src = pathlib.Path(F0.__file__).read_text()
    a = "D0 = dt.date(2027, 9, 1)"
    b = "DAYS = 91  # 1 September to 30 November 2027"
    assert a in src and b in src
    src = src.replace(
        a, f"D0 = dt.date({d0.year}, {d0.month}, {d0.day})"
    ).replace(b, f"DAYS = {days}")
    mod = types.ModuleType("westbrook_kit.fresh30_w")
    mod.__package__ = "westbrook_kit"
    mod.__file__ = F0.__file__
    exec(compile(src, F0.__file__, "exec"), mod.__dict__)
    return mod


F = _window(D0, DAYS)

STALL_FIRST = dt.date(2028, 1, 3)  # a Monday
STALL_DAYS = 9
CH30_STALL = (dt.date(2027, 12, 11), 4)
# (feed, kind, first day, days, parameter), as in fresh30.INCIDENTS
INCIDENTS = [
    ("loads", "stall", CH30_STALL[0], CH30_STALL[1], 0),
    ("loads", "stall", STALL_FIRST, STALL_DAYS, 0),
]
CONTRACT_LIVE = dt.datetime(2027, 12, 20, 6, 0)  # board and gate on
SERVICE_LEVEL = 0.85  # on-time share a carrier is held to
LOAD_MILES = 640  # assumed average haul, for the freight bill
HOLDBACK = 0.02  # share of the fortnight's freight bill withheld
LEAVE = (dt.date(2028, 1, 3), dt.date(2028, 1, 14))  # Ray Marchant
REPORT_DAYS = (dt.date(2028, 1, 4), dt.date(2028, 1, 11))  # Tuesdays
PACK_DAY = dt.date(2028, 1, 10)  # Monday executive pack
EXTRACT_LAG_H = 6.0  # hours the extract may sit behind its source
BANDS = dict(orders=0.15, loads=0.15, claims=0.40, notes=0.20)


@lru_cache(maxsize=None)
def history():
    return F.make_history(seed=310, incidents=INCIDENTS)


def contracts(monitors=F.MONITORS):
    """Chapter 30's chosen limits: grace 45 minutes, lag 30 and 36
    hours, the four volume bands. The scorecard keeps its own."""
    cs = {
        f: F.Contract(
            f,
            c["owner"],
            c["due"],
            grace=45,
            wm_warn=30.0,
            wm_error=36.0,
            band=BANDS[f],
            monitors=monitors,
        )
        for f, c in F.FEEDS.items()
    }
    cs["scorecard"] = F.scorecard_contract()
    return cs


@lru_cache(maxsize=None)
def scorecard():
    h, _ = history()
    return F.scorecard_batches(h)


@lru_cache(maxsize=None)
def board(monitors=F.MONITORS):
    h, _ = history()
    return F.Board(
        h, contracts(monitors), extra={"scorecard": scorecard()}
    )


def monitor_board(monitor):
    h, _ = history()
    return F.Board(h, contracts((monitor,)), extra={})


def stall():
    h, inc = history()
    return next(x for x in inc if x.start.date() == STALL_FIRST)


def ch30_stall():
    h, inc = history()
    return next(x for x in inc if x.start.date() == CH30_STALL[0])


def day_n(n):
    return STALL_FIRST + dt.timedelta(days=n - 1)


def at(d, hh=0, mm=0):
    return dt.datetime.combine(d, dt.time(hh, mm))


# ------------------------------------------------------------ shipments
CARRIER_P = (
    0.98,
    0.97,
    0.97,
    0.96,
    0.96,
    0.95,
    0.95,
    0.94,
    0.93,
    0.91,
    0.88,
    0.83,
)  # chance a load is delivered by its promise


@lru_cache(maxsize=None)
def carriers():
    D = Q.make_data(290)
    return [dict(c, p=p) for c, p in zip(D["carriers"][:12], CARRIER_P)]


@lru_cache(maxsize=None)
def shipments(seed=312):
    """Every load, with the date it is promised and the date it is
    delivered. One row per load, keyed by carrier as Chapter 1's
    `on_time_figures` reads it."""
    rng = random.Random(seed)
    rows, n = [], 0
    first = D0 - dt.timedelta(days=21)
    for i in range(DAYS + 21):
        d = first + dt.timedelta(days=i)
        wk = 0.4 if d.weekday() >= 5 else 1.0
        for c in carriers():
            for _ in range(round(rng.randint(3, 8) * wk)):
                n += 1
                transit = rng.choice((1, 1, 2, 2, 3))
                promised = d + dt.timedelta(days=transit)
                late = 0 if rng.random() < c["p"] else rng.randint(1, 2)
                rows.append(
                    dict(
                        load_id=f"L{n:05d}",
                        customer=c["carrier_id"],
                        ship_date=d,
                        promised_date=promised,
                        delivered_date=promised
                        + dt.timedelta(days=late),
                    )
                )
    return rows


def warehouse_view(rows, wm):
    """What a table that is complete to `wm` holds: loads shipped
    before that day, and a delivery date only for deliveries before it.
    """
    cut = wm.date()
    return [
        dict(
            r,
            delivered_date=(
                r["delivered_date"]
                if r["delivered_date"] < cut
                else None
            ),
        )
        for r in rows
        if r["ship_date"] < cut
    ]


def on_time(rows, carrier, as_of):
    """Chapter 1's definition: loads promised in the 14 days before
    `as_of`; an undelivered load past its promise is late. Returns the
    rate, the loads delivered and the loads still open."""
    return S.on_time_figures(rows, carrier, as_of)


def table_wm(t):
    """The watermark of the table the report reads at time `t`: the
    scorecard's, which is the older of loads and claims."""
    built = [b for b in scorecard() if b.arrival <= t]
    return built[-1].wm if built else F.START


def figure(carrier, t, wm=None):
    """The figure shown at `t` for one carrier, from the table as it
    stood, and the figure from a table complete to that morning."""
    rows = shipments()
    wm = wm or table_wm(t)
    d = t.date()
    shown = on_time(warehouse_view(rows, wm), carrier, d)
    true = on_time(warehouse_view(rows, F.midnight(d)), carrier, d)
    return shown, true


def network(t, wm=None):
    """The network on-time rate: every carrier's loads pooled."""
    rows = shipments()
    wm = wm or table_wm(t)
    d = t.date()

    def pooled(v):
        ok = n = 0
        for c in carriers():
            r, dl, op = on_time(v, c["carrier_id"], d)
            if dl + op:
                ok += round(r * (dl + op))
                n += dl + op
        return ok / n if n else None

    return pooled(warehouse_view(rows, wm)), pooled(
        warehouse_view(rows, F.midnight(d))
    )


# --------------------------------------------------- the figures served
@dataclass
class Served:
    t: dt.datetime
    audience: str
    product: str
    table: str
    action: str  # serve, label or block, as the path then behaved
    age_h: float  # age of the newest event in the table when shown
    in_breach: bool
    shown: float = None  # the figure shown (None when blocked)
    true: float = None
    acted_on: bool = False
    note: str = ""


AUDIENCES = (
    "claims desk (assistant)",
    "operations managers (dashboard)",
    "executive pack",
    "carriers (weekly report)",
)


def breach_at(t, table="loads"):
    h, inc = history()
    return any(x.feed == table and x.start <= t < x.end for x in inc)


def figure_log(gate_reports=False):
    """Every figure served from `loads` or the scorecard between the
    stall's first morning and its last day, to whom, and what the path
    did with it. The assistant sits behind the gate from 20 December;
    the dashboard, the pack and the weekly report do not, unless
    `gate_reports` puts them behind it."""
    b = board()
    out = []
    lo, hi = at(STALL_FIRST), at(day_n(STALL_DAYS + 1))
    for q in F.make_asks(seed=311, per_day=8):
        t = q["t"]
        if not lo <= t < hi or "loads" not in q["tables"]:
            continue
        act = F.decide(b, q["tables"], t, "contract")
        wm = F.hours(table_wm_loads(t), t)
        out.append(
            Served(
                t,
                AUDIENCES[0],
                q["kind"],
                "loads",
                act,
                wm,
                breach_at(t),
            )
        )
    for i in range(STALL_DAYS):
        d = day_n(i + 1)
        t = at(d, 7)
        out.append(_scheduled(t, 1, "network on-time", b, gate_reports))
        if d == PACK_DAY:
            out.append(
                _scheduled(
                    at(d, 8), 2, "network on-time", b, gate_reports
                )
            )
        if d in REPORT_DAYS:
            out.append(
                _scheduled(
                    at(d, 10), 3, "carrier on-time", b, gate_reports
                )
            )
    return sorted(out, key=lambda s: (s.t, s.audience))


def table_wm_loads(t):
    h, _ = history()
    ok = [
        b
        for b in h["loads"]
        if b.arrival <= t and b.status == "success"
    ]
    return ok[-1].wm


def _scheduled(t, a, product, b, gate_reports):
    lvl = b.at("loads", t)[0]
    lvl = max(lvl, b.at("scorecard", t)[0])
    act = ("serve", "label", "block")[lvl] if gate_reports else "serve"
    wm = table_wm(t)
    s = Served(
        t,
        AUDIENCES[a],
        product,
        "scorecard",
        act,
        F.hours(wm, t),
        breach_at(t),
    )
    if act != "block":
        s.shown, s.true = network(t)
    return s


def unlabelled_if_scorecard_only(log=None):
    """Figures from the scorecard that a gate would let through if it
    read only the scorecard's own flag and not the board of its
    inputs."""
    b = board()
    log = log or figure_log()
    return [
        s
        for s in log
        if s.audience != AUDIENCES[0] and b.at("scorecard", s.t)[0] == 0
    ]


def served_in_breach_unlabelled(log):
    return [s for s in log if s.in_breach and s.action == "serve"]


def by_day_audience(log):
    """Counts of figures per stall day and audience, split by what the
    path did with them."""
    rows = {}
    for s in log:
        n = (s.t.date() - STALL_FIRST).days + 1
        r = rows.setdefault(n, {a: [0, 0, 0] for a in AUDIENCES})
        r[s.audience][("serve", "label", "block").index(s.action)] += 1
    return rows


# ------------------------------------------------------- the report
def weekly_report(d):
    """The weekly carrier report of a Tuesday: for each carrier the
    figure shown, the figure from a table complete to that morning,
    and whether each is under the service level."""
    t = at(d, 10)
    rows = []
    for c in carriers():
        (rs, ds, os), (rt, dtv, ot) = figure(c["carrier_id"], t)
        rows.append(
            dict(
                carrier=c["carrier_id"],
                name=c["name"],
                shown=rs,
                true=rt,
                loads_shown=ds + os,
                loads_true=dtv + ot,
                low_shown=rs is not None and rs < SERVICE_LEVEL,
                low_true=rt is not None and rt < SERVICE_LEVEL,
                rate=c["contract_rate"],
            )
        )
    return rows


def notices(d):
    """A carrier under the service level in two reports running gets a
    notice, and the fortnight's freight bill is withheld at HOLDBACK.
    Returns, per carrier, whether the notice went on the figures shown
    and whether it should have gone on the true ones."""
    prev, cur = (
        weekly_report(d - dt.timedelta(days=7)),
        weekly_report(d),
    )
    return [
        dict(
            c,
            sent=c["low_shown"] and p["low_shown"],
            owed=c["low_true"] and p["low_true"],
        )
        for p, c in zip(prev, cur)
    ]


def holdback(rows):
    """Withheld by notices that should not have gone: the fortnight's
    loads at the contract rate and an assumed haul, at the withholding
    share."""
    return sum(
        HOLDBACK * r["loads_true"] * r["rate"] * LOAD_MILES
        for r in rows
        if r["sent"] and not r["owed"]
    )


# ----------------------------------------------------- the controls
CONTROLS = (
    "job status",
    "arrival",
    "event-time lag",
    "volume",
    "nulls",
    "extract lag to source",
    "replica lag",
    "scorecard lag",
)


CAUSE = {CH30_STALL[0]: "replica", STALL_FIRST: "checkpoint"}


def cause(x):
    """What stopped: the source replica (Chapter 30's four days) or the
    extract's own checkpoint (this chapter's nine)."""
    return CAUSE[x.start.date()]


def extract_lag_flags(x):
    """Half hours at which the newest batch's watermark sits more than
    `EXTRACT_LAG_H` hours behind the newest event at the source. When
    the replica is what stopped, the extract's source is the replica
    and agrees with the extract, so the monitor reads zero."""
    if cause(x) == "replica":
        return []
    h, _ = history()
    out = []
    for t in F.ticks():
        ok = [b for b in h["loads"] if b.arrival <= t]
        if ok and F.hours(ok[-1].wm, ok[-1].source_max) > EXTRACT_LAG_H:
            out.append(t)
    return out


def replica_lag_flags(x):
    """A monitor on the source replica reads its newest event against
    the primary's. It flags from an hour after the replica stops
    (midnight on the first day) and, when the extract's checkpoint is
    at fault, the replica is current and it flags nothing."""
    if cause(x) != "replica":
        return []
    t0 = F.midnight(x.start.date())
    return [
        t for t in F.ticks() if t0 + dt.timedelta(hours=1) <= t < x.end
    ]


def first_flag(control, x=None):
    """Minutes from the start of the breach to the first half hour at
    which `control` flags (negative if it flags before the breach),
    or None if it never flags inside the incident."""
    x = x or stall()
    if control == "extract lag to source":
        ts = extract_lag_flags(x)
    elif control == "replica lag":
        ts = replica_lag_flags(x)
    elif control == "scorecard lag":
        b = board()
        ts = [t for t in F.ticks() if b.at("scorecard", t)[0] >= 1]
    else:
        m = {
            "job status": "status",
            "arrival": "arrival",
            "event-time lag": "watermark",
            "volume": "volume",
            "nulls": "nulls",
        }[control]
        b = monitor_board(m)
        ts = [t for t in b.t if b.at("loads", t)[0] >= 1]
    lo = x.start - dt.timedelta(hours=6)
    ts = [t for t in ts if lo <= t < x.end]
    return None if not ts else (min(ts) - x.start).total_seconds() / 60


# ----------------------------------------------------------- the review
@dataclass
class Action:
    what: str
    owner: str
    due: dt.date = None
    measure: str = ""


def action_problems(a):
    """What is wrong with an action as written."""
    p = []
    if not a.owner:
        p.append("no owner")
    if a.due is None:
        p.append("no date")
    if not a.measure:
        p.append("no measure")
    if (
        re.search(
            r"\b(improve|better|review|consider|monitor more)\b",
            a.what.lower(),
        )
        and not a.measure
    ):
        p.append("a wish, not a change")
    return p


@dataclass
class Review:
    facts: list = field(default_factory=list)
    factors: list = field(default_factory=list)
    went_well: list = field(default_factory=list)
    actions: list = field(default_factory=list)


def ms(t):
    return t.strftime("%a %d %b %H:%M")


def review():
    """The blameless review, generated from the history, the figure log
    and the report."""
    x = stall()
    log = figure_log()
    ung = served_in_breach_unlabelled(log)
    rep = notices(REPORT_DAYS[1])
    wrong = [r for r in rep if r["sent"] and not r["owed"]]
    b = board()
    first_warn = next(
        t
        for t in F.ticks()
        if x.start <= t and b.at("loads", t)[0] >= 1
    )
    first_err = next(
        t
        for t in F.ticks()
        if x.start <= t and b.at("loads", t)[0] >= 2
    )
    r = Review()
    r.facts = [
        f"{ms(x.start)}: the first stalled batch is due; it arrives on "
        "time with the usual rows and its newest event is the one the "
        "last good batch held",
        f"{ms(first_warn)}: the event-time lag passes 30 hours; the "
        f"board warns ({(first_warn - x.start).seconds // 60} minutes "
        "after the breach began)",
        f"{ms(first_err)}: the lag passes 36 hours; the board is at "
        "error and the claims-desk assistant begins to block",
        f"{len(ung)} figures were shown without a label while loads was "
        f"in breach, to {len({s.audience for s in ung})} audiences "
        "outside the gate",
        f"{ms(at(REPORT_DAYS[1], 10))}: the weekly report is followed by "
        f"notices to {sum(1 for q in rep if q['sent'])} carriers; "
        f"{len(wrong)} of them were not under the level on correct "
        "figures",
        f"{ms(x.end)}: the first correct batch lands",
    ]
    r.factors = [
        "the extract kept a checkpoint that stopped moving, and a load "
        "that finds nothing new is a success",
        "the board's flags went to a shared mailbox whose owner was on "
        "leave, with no page route and no deputy",
        "the dashboard, the executive pack and the weekly report read "
        "the derived scorecard, which is outside the gate",
        "a fall in on-time performance in the first fortnight of January "
        "looked like peak season",
    ]
    r.went_well = [
        f"the gate labelled or blocked {sum(1 for s in log if s.audience == AUDIENCES[0] and s.action != 'serve')} "
        "of the claims desk's figures from the first morning",
        "a carrier compared the report with its own delivery receipts "
        "the same afternoon",
        "the history was complete enough to replay the nine days",
    ]
    d = dt.date(2028, 2, 4)
    r.actions = [
        Action(
            "route every error to a page with a named owner and a "
            "deputy for each feed contract",
            "Erik Lundgren",
            d,
            "no error unacknowledged for 30 minutes in the drill",
        ),
        Action(
            "add an extract-lag monitor (watermark against the "
            "source's newest event, 6 hours)",
            "Tomás Reyes",
            dt.date(2028, 2, 11),
            "flags the replayed stall at its " "first batch",
        ),
        Action(
            "put the report path behind the freshness gate",
            "Kasia Dziedzic",
            dt.date(2028, 2, 18),
            "unlabelled figures in breach, all paths, read 0",
        ),
        Action(
            "keep a log of served figures with audience and age, and "
            "build the recall list from it",
            "Ray Marchant",
            dt.date(2028, 2, 11),
            "list built for the replay in " "under a minute",
        ),
        Action(
            "print the loads behind every rate, and the age of its table, "
            "on the report, the dashboard and the pack",
            "Kasia Dziedzic",
            dt.date(2028, 2, 18),
            "no rate leaves without its loads and its age",
        ),
        Action(
            "send the corrected report and withdraw the notices",
            "Kasia Dziedzic",
            dt.date(2028, 1, 13),
            f"{len(wrong)} wrongly noticed carriers have a written "
            "correction",
        ),
        Action(
            "tell the desk which figures read loads between 11 and "
            "15 December and how old the table was",
            "Kasia Dziedzic",
            dt.date(2028, 1, 14),
            f"{len(desk_list())} figures " "listed, each with its age",
        ),
    ]
    return r


# ------------------------------------------------- recall and correction
def acted_on(log):
    """Mark the figures somebody acted on: the 11 January report the
    notices followed, and the Monday pack that was queried."""
    for s in log:
        if (
            s.product == "carrier on-time"
            and s.t.date() == REPORT_DAYS[1]
        ):
            s.acted_on = True
            s.note = "notices and a withholding followed"
        if s.audience == AUDIENCES[2]:
            s.acted_on = True
            s.note = "queried; explained as peak season"
    return log


def recall_list(log=None):
    """Figures to correct: shown, unlabelled, while the table was in
    breach, with the age of the table and the size of the error."""
    log = acted_on(log or figure_log())
    return [s for s in log if s.in_breach and s.action == "serve"]


def desk_list(x=None):
    """Chapter 30's open item: the figures the claims desk was given
    during the four days to 15 December, from the assistant's own log
    (every ask is logged with its session); the gate was not yet on."""
    x = x or ch30_stall()
    out = []
    for q in F.make_asks(seed=311, per_day=8):
        if x.start <= q["t"] < x.end and "loads" in q["tables"]:
            out.append(
                (
                    q["t"],
                    q["kind"],
                    F.hours(table_wm_loads(q["t"]), q["t"]),
                )
            )
    return out


def correction_note(r):
    """What a corrected notice says, as the Code of Practice for
    Statistics asks of a correction: scale, nature, cause and impact."""
    pp = (r["true"] - r["shown"]) * 100
    amt = HOLDBACK * r["loads_true"] * r["rate"] * LOAD_MILES
    return (
        f"{r['carrier']} {r['name']}: reported {r['shown']:.1%}, correct "
        f"{r['true']:.1%} ({pp:.1f} points too low); the table behind "
        f"the report was nine days old; withholding of ${amt:,.0f} "
        f"{'stands' if r['owed'] else 'withdrawn'}"
    )


def route_outcome(fix_at, end=None, gate_reports=False):
    """If the stall had been fixed at `fix_at`, the correct batch lands
    at the next 03:00 (or at `end`, the actual landing). Figures shown
    unlabelled from the stale table before it, and the notices sent."""
    x = stall()
    if end is None:
        end = (fix_at + dt.timedelta(hours=21)).replace(
            hour=3, minute=0, second=0, microsecond=0
        )
    log = [s for s in figure_log(gate_reports) if s.t < end]
    ung = [s for s in log if s.in_breach and s.action == "serve"]
    sent = REPORT_DAYS[1] and end > at(REPORT_DAYS[1], 10)
    n = (
        sum(1 for r in notices(REPORT_DAYS[1]) if r["sent"])
        if sent
        else 0
    )
    return dict(end=end, unlabelled=len(ung), notices=n)
