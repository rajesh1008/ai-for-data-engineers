"""Chapter 52: change without theatre. Westbrook's assistant has been
available to six teams for twelve months (April 2028 to March 2029).
This module builds the gateway log those months would leave, defines
four adoption measures on it, finds a script hiding in one team's
usage, sets four announcements and four changes against the measured
use, classifies a log of reasons people gave for not using the
assistant, reads small teams with an interval, and extends Westbrook's
register by three lines.

Nothing here is called over a network; every team, seat, month, rate,
reason and date is assumed (configs/ch52.yaml). It reuses Chapter 51's
interval and register and Chapter 37's chain and digest, and edits
neither.
"""

import dataclasses
import hashlib
import statistics

from . import gates37 as P
from . import team51 as T

SEED = 520  # every hash below starts with it; no random draw anywhere
GATE = 52
WORKING_DAYS = 21
MEASURES_DATE = "2029-02-06"  # Tuesday: the four measures are fixed
FEED_DATE = "2029-02-13"  # Tuesday: the warehouse feed change allowed
REPORT_DATE = "2029-04-03"  # Tuesday: first adoption report (March)

REGULAR_DAYS = 4  # active on at least this many working days a month
KEEP_AT = 0.85  # a regular user keeps at least this share of answers
SCRIPT_TOP_SHARE = 0.50  # one account above this share of a team's
SCRIPT_NIGHT = 0.50  # requests, mostly outside 06:00 to 20:00


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


# ------------------------------------------------ 1. teams and months
MONTHS = tuple(
    f"{2028 + (3 + i) // 12}-{(3 + i) % 12 + 1:02d}" for i in range(12)
)
TEAMS = {
    "cs": ("customer service", 48),
    "am": ("account managers", 12),
    "fin": ("finance and billing", 16),
    "dsp": ("dispatch", 30),
    "wh": ("warehouse operations", 36),
    "data": ("data and analytics", 22),
}
SEATS = sum(s for _l, s in TEAMS.values())


@dataclasses.dataclass(frozen=True)
class Event:
    month: str
    kind: str  # "announce" or "change"
    teams: tuple
    what: str


EVENTS = (
    Event("2028-04", "launch", tuple(TEAMS), "launch town hall"),
    Event(
        "2028-06", "announce", tuple(TEAMS), "training week (slides)"
    ),
    Event("2028-07", "change", ("cs",), "panel inside the case screen"),
    Event("2028-09", "announce", tuple(TEAMS), "posters and badges"),
    Event(
        "2028-11", "change", tuple(TEAMS), "wait cut from 11 s to 4 s"
    ),
    Event("2028-12", "change", ("fin",), "chart drafting removed"),
    Event("2029-01", "announce", tuple(TEAMS), "all-hands message"),
    Event(
        "2029-02",
        "change",
        ("wh",),
        "dock events every 15 minutes",
    ),
)


def _idx(month):
    return MONTHS.index(month)


# The share of a team's seats that would use the assistant regularly,
# by month, before noise: a base that the four changes move and the
# four announcements do not (assumed).
BASE = dict(cs=0.22, am=0.40, fin=0.30, dsp=0.18, wh=0.10, data=0.55)
LIFT = {
    ("cs", "2028-07"): 0.42,
    ("am", "2028-11"): 0.12,
    ("fin", "2028-11"): 0.05,
    ("dsp", "2028-11"): 0.22,
    ("wh", "2028-11"): 0.02,
    ("data", "2028-11"): 0.08,
    ("cs", "2028-11"): 0.06,
    ("fin", "2028-12"): 0.22,
    ("wh", "2029-02"): 0.80,
}
# The share of answers a person discards, corrects or redoes by hand.
OVERRIDE = dict(
    cs=0.09, am=0.11, fin=0.36, dsp=0.13, wh=0.31, data=0.08
)
OVERRIDE_AFTER = {("fin", "2028-12"): 0.10, ("wh", "2029-02"): 0.07}
OCCASIONAL = 0.22  # extra share that tries it on one to three days


def propensity(team, month):
    p = BASE[team]
    for (t, m), lift in LIFT.items():
        if t == team and _idx(month) >= _idx(m):
            # the warehouse fix lands mid-February: half a month
            half = (t, m) == ("wh", "2029-02") and month == m
            p += lift / 2 if half else lift
    return min(p, 0.95)


def override_rate(team, month):
    o = OVERRIDE[team]
    for (t, m), after in OVERRIDE_AFTER.items():
        if t == team and _idx(month) > _idx(m):
            o = after
        elif t == team and month == m:
            o = (o + after) / 2
    return o


# ------------------------------------------------ 2. the gateway log
@dataclasses.dataclass(frozen=True)
class Row:
    team: str
    user: str
    month: str
    days: int  # distinct working days with a request
    requests: int
    overrides: int
    night: float  # share of requests outside 06:00 to 20:00


SCRIPT_USER = "dsp-17"  # a planner's account that runs a script
SCRIPT_FROM = "2029-01"


def user_row(team, i, month):
    user = f"{team}-{i:02d}"
    z = _u("z", team, i)
    jitter = 0.08 * (_u("j", team, i, month) - 0.5)
    p = propensity(team, month)
    if z + jitter < p:
        # the world: regular users ask on 4 to 16 days (assumed);
        # REGULAR_DAYS below is the measure, read separately
        days = 4 + int(_u("d", team, i, month) * 13)
    elif z + jitter < p + OCCASIONAL:
        days = 1 + int(_u("d", team, i, month) * 3)
    else:
        days = 0
    per_day = 2 + int(_u("r", team, i, month) * 8)
    req = days * per_day
    # some people check and correct more than others, month after month
    lean = 0.3 + 2.4 * _u("oz", team, i) ** 2
    o = (
        override_rate(team, month)
        * lean
        * (0.8 + 0.4 * _u("o", team, i, month))
    )
    ovr = min(req, round(req * o))
    night = round(0.08 * _u("n", team, i, month), 3) if req else 0.0
    if user == SCRIPT_USER and _idx(month) >= _idx(SCRIPT_FROM):
        # the script asks for an arrival estimate for every open
        # booking, every night; the planner also uses it by hand
        req += 6200 + int(400 * _u("s", month))
        days = WORKING_DAYS
        night = 0.94
    return Row(team, user, month, days, req, ovr, night)


def log(month=None):
    months = MONTHS if month is None else (month,)
    return [
        user_row(t, i, m)
        for m in months
        for t, (_l, seats) in TEAMS.items()
        for i in range(1, seats + 1)
    ]


# ------------------------------------------------ 3. the measures
def scripted(rows):
    """Accounts whose requests look like a script: more than half of
    their team's requests in the month and mostly at night."""
    out = set()
    by = {}
    for r in rows:
        by.setdefault((r.team, r.month), []).append(r)
    for (_t, _m), rs in by.items():
        tot = sum(r.requests for r in rs) or 1
        for r in rs:
            if (
                r.requests / tot > SCRIPT_TOP_SHARE
                and r.night > SCRIPT_NIGHT
            ):
                out.add((r.user, r.month))
    return out


def is_regular(r):
    return r.days >= REGULAR_DAYS


def kept_share(r):
    return 1 - r.overrides / r.requests if r.requests else 0.0


def measures(rows, team=None, clean=True):
    """Seats, active, regular and regular-and-kept for a set of rows,
    with the script accounts left out when clean is true."""
    skip = scripted(rows) if clean else set()
    rs = [
        r
        for r in rows
        if (team is None or r.team == team)
        and (r.user, r.month) not in skip
    ]
    seats = len(
        {r.user for r in rows if team is None or r.team == team}
    )
    return dict(
        seats=seats,
        active=sum(r.requests > 0 for r in rs),
        regular=sum(is_regular(r) for r in rs),
        kept=sum(
            is_regular(r) and kept_share(r) >= KEEP_AT for r in rs
        ),
        requests=sum(r.requests for r in rs),
        overrides=sum(r.overrides for r in rs),
    )


def share(month, team=None, key="regular", clean=True):
    m = measures(log(month), team, clean)
    return m[key] / m["seats"]


def series(team=None, key="regular"):
    return [round(share(m, team, key), 4) for m in MONTHS]


def kept_rate(month, team=None, clean=True):
    m = measures(log(month), team, clean)
    return 1 - m["overrides"] / m["requests"] if m["requests"] else 0.0


def ranking(month, clean):
    rows = log(month)
    return sorted(
        TEAMS,
        key=lambda t: -measures(rows, t, clean)["requests"],
    )


def top_share(month, team):
    rows = [r for r in log(month) if r.team == team]
    tot = sum(r.requests for r in rows) or 1
    top = max(rows, key=lambda r: r.requests)
    return top.user, round(top.requests / tot, 3), top.night


# ------------------------------------------------ 4. events and noise
def _changed(teams):
    """Month indexes at which a change touching these teams lands."""
    return {
        _idx(e.month)
        for e in EVENTS
        if e.kind == "change" and set(e.teams) & set(teams)
    }


def _share_of(teams, month):
    rows = [r for r in log(month) if r.team in teams]
    skip = scripted(log(month))
    reg = sum(
        is_regular(r) for r in rows if (r.user, r.month) not in skip
    )
    return reg / len(rows)


def yardstick(teams=tuple(TEAMS)):
    """The typical month-to-month movement of these teams' regular
    share in months when no change touching them landed in the month
    or the month before: the mean absolute change."""
    s = [_share_of(teams, m) for m in MONTHS]
    ch = _changed(teams)
    moves = [
        abs(s[i] - s[i - 1])
        for i in range(1, len(s))
        if i not in ch and i - 1 not in ch
    ]
    return round(statistics.mean(moves), 3)


def judged_teams(e):
    """The event's teams, less any team that another change touched
    between the month before the event and the month after it."""
    i = _idx(e.month)
    lo, hi = i - 1, min(i + 1, len(MONTHS) - 1)
    out = []
    for t in e.teams:
        other = [
            x
            for x in EVENTS
            if x is not e
            and x.kind == "change"
            and t in x.teams
            and lo < _idx(x.month) <= hi
        ]
        if not other:
            out.append(t)
    return tuple(out)


def effect(e):
    """Regular share across the judged teams in the month before the
    event and the month after it; the event month is skipped because
    a change can land in the middle of it. The launch has no month
    before and is not judged."""
    teams = judged_teams(e)
    i = _idx(e.month)
    if e.kind == "launch" or i == 0 or not teams:
        return None
    b = _share_of(teams, MONTHS[i - 1])
    a = _share_of(teams, MONTHS[min(i + 1, len(MONTHS) - 1)])
    return round(b, 3), round(a, 3), round(a - b, 3)


def moved(e):
    """A change over the two months counts when it is more than twice
    what two quiet months move these teams."""
    r = effect(e)
    if r is None:
        return None
    return abs(r[2]) > 2 * 2 * yardstick(judged_teams(e))


# Quarterly pulse survey, "the assistant helps me" on 1 to 5 (assumed).
PULSE = (
    ("2028-Q2", 4.1, 61),
    ("2028-Q3", 4.2, 58),
    ("2028-Q4", 4.1, 49),
    ("2029-Q1", 4.2, 44),
)
QUARTER_END = {"2028-Q2": "2028-06", "2028-Q3": "2028-09"}
QUARTER_END.update({"2028-Q4": "2028-12", "2029-Q1": "2029-03"})


# ------------------------------------------------ 5. the resistance log
# What people who were not regular users said in February 2029, at the
# Thursday sessions and in the steward's interviews (assumed text).
RESIST = (
    ("wh", "the dwell figures are yesterday's, so I ring the dock"),
    ("wh", "it shows last night's numbers, the shift has moved on"),
    ("wh", "stale by the time I look, I check the yard myself"),
    ("wh", "it doesn't have the trailers that came in this morning"),
    ("wh", "numbers out of date for the morning meeting"),
    ("wh", "it said bay 4 was free and it wasn't, data was old"),
    ("wh", "yesterday's counts, no use at 07:00"),
    ("wh", "another login on the yard terminal, I give up"),
    ("wh", "out of date again on Monday"),
    ("wh", "I prefer my own spreadsheet"),
    ("wh", "it doesn't have the cross-dock moves at all"),
    ("wh", "had to check every answer against the yard sheet"),
    ("dsp", "too slow when the phone is ringing"),
    ("dsp", "I have to wait while the driver is on the line"),
    ("dsp", "separate tab from the planning screen"),
    ("dsp", "no time to learn it during peak"),
    ("dsp", "it made up an arrival time once"),
    ("dsp", "another screen to keep open"),
    ("dsp", "I don't see the point for my lanes"),
    ("fin", "the charts were wrong twice, so I stopped"),
    ("fin", "I don't trust the totals without a reconciliation"),
    ("fin", "told not to paste customer data into it"),
    ("fin", "had to check every chart by hand"),
    ("cs", "can't find it outside the case screen"),
    ("cs", "too busy on the phones to try new things"),
    ("cs", "slow at month end"),
    ("cs", "it gave a wrong delivery date to a customer"),
    ("am", "not allowed to use it for rate quotes"),
    ("am", "I prefer to ask the analyst"),
    ("am", "another login"),
    ("data", "I write the SQL faster myself"),
    ("data", "the workbench has no panel, only the portal"),
    ("data", "fine, I use it when I need it"),
)
CAUSES = (
    (
        "readiness",
        (
            "yesterday",
            "stale",
            "out of date",
            "last night",
            "doesn't have",
            "data was old",
        ),
    ),
    ("surface", ("another login", "separate tab", "another screen")),
    ("surface", ("can't find",)),
    ("latency", ("slow", "wait")),
    (
        "trust",
        ("wrong", "made up", "don't trust", "had to check"),
    ),
    ("policy", ("not allowed", "told not to")),
    ("time", ("no time", "too busy")),
    ("preference", ("prefer", "don't see the point", "faster myself")),
)
UNREAD = "unclassified, read by a person"


def classify(text):
    """The first cause whose phrase appears in the text, else the entry
    is left for a person to read; nothing is guessed."""
    low = text.lower()
    for cause, phrases in CAUSES:
        if any(p in low for p in phrases):
            return cause
    return UNREAD


def causes(entries=RESIST, team=None):
    out = {}
    for t, text in entries:
        if team is None or t == team:
            c = classify(text)
            out[c] = out.get(c, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def never_used(team, upto="2029-01"):
    """Seats in a team with no request in any month up to and
    including the one given."""
    months = MONTHS[: _idx(upto) + 1]
    used = {
        r.user
        for m in months
        for r in log(m)
        if r.team == team and r.requests
    }
    return TEAMS[team][1] - len(used)


# ------------------------------------------------ 6. small teams
def interval(month, team):
    m = measures(log(month), team)
    lo, hi = T.wilson(m["regular"], m["seats"])
    return m["regular"], m["seats"], round(lo, 3), round(hi, 3)


# ------------------------------------------------ 7. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def definitions():
    return dict(
        active="one request or more in the month",
        regular=f"requests on {REGULAR_DAYS} or more working days",
        kept=f"regular, and keeps {KEEP_AT:.0%} or more of answers",
        script=(
            f"over {SCRIPT_TOP_SHARE:.0%} of a team's requests and "
            f"over {SCRIPT_NIGHT:.0%} of them at night"
        ),
    )


def report(month="2029-03"):
    rows = log(month)
    return {t: measures(rows, t) for t in TEAMS}


def register52():
    """Westbrook's 63 lines, then three: the measures fixed, the
    warehouse feed change allowed, the first adoption report signed.
    Lines 64 to 66."""
    es = T.register51()
    es = _line(
        es,
        MEASURES_DATE,
        "adoption measures fixed: active, regular, kept; scripts "
        "left out",
        P.digest(definitions()),
    )
    es = _line(
        es,
        FEED_DATE,
        "warehouse dock events every 15 minutes, for the readiness "
        "cause in the resistance log",
        P.digest(causes(team="wh")),
    )
    m = measures(log("2029-03"))
    es = _line(
        es,
        REPORT_DATE,
        f"adoption report for March 2029: {m['regular']} of "
        f"{m['seats']} regular, {m['kept']} regular and kept",
        P.digest(report()),
    )
    return es


def next_retest():
    return T.next_retest()
