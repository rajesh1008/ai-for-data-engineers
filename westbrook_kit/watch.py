"""Monitors that watch pipelines (Chapter 14), part 3.

Three monitors on the bridge's daily row count over October, scored
against labelled incidents; the arithmetic of false alarms across many
checks; one failure's alert storm collapsed by lineage into incidents;
Harrow & Pike's thirty store feeds; and the authority an alert-triage
assistant gets, which is Chapter 13's rule plus two actions that cut
noise by removing the check. `triage` is a rule-based stand-in, not a
model. Deterministic and synthetic.

Sections: 1 a month of row counts; 2 three monitors; 3 false alarms;
4 alert storms and incidents; 5 Harrow & Pike's feeds; 6 authority.
"""
from __future__ import annotations

import random
import statistics as st
from datetime import date, timedelta

from . import lineage as L
from . import orchestrate as O

START = date(2026, 9, 1)
FIRST = date(2026, 10, 1)
WEEKDAY_ROWS = 1272
WEEKEND_FACTOR = 0.55
INCIDENTS = {date(2026, 10, 14): 812,    # the partial bridge
             date(2026, 10, 22): 940,    # a late carrier feed
             date(2026, 10, 28): 2010}   # a feed delivered twice
SHUTDOWN = date(2026, 10, 12)            # a plant closed; real, benign


# ------------------------------------------------ 1. a month of counts
def daily_rows(seed=142, days=61):
    """(date, rows) from 1 September: weekday level with noise, a
    weekend dip, a benign shutdown day and three incident days."""
    rng = random.Random(seed)
    out = []
    for i in range(days):
        d = START + timedelta(i)
        weekend = d.weekday() >= 5
        base = WEEKDAY_ROWS * (WEEKEND_FACTOR if weekend else 1)
        x = round(rng.gauss(base, base * 0.025))
        if d == SHUTDOWN:
            x = round(x * 0.62)
        x = INCIDENTS.get(d, x)
        out.append((d, x))
    return out


# --------------------------------------------------- 2. three monitors
def fixed(series, i, tol=0.10):
    return abs(series[i][1] - WEEKDAY_ROWS) > tol * WEEKDAY_ROWS


def rolling(series, i, k=3.0, n=7):
    h = [x for _, x in series[i - n:i]]
    m, s = st.mean(h), st.pstdev(h)
    return abs(series[i][1] - m) > k * max(s, 1)


def weekday(series, i, tol=0.15, n=4):
    wd = series[i][0].weekday()
    h = [x for d, x in series[:i] if d.weekday() == wd][-n:]
    return abs(series[i][1] - st.median(h)) > tol * st.median(h)


MONITORS = {"fixed": fixed, "rolling": rolling, "weekday": weekday}


def score(name, series=None):
    """Alerts in October, split into incidents caught and false alarms,
    with incidents missed."""
    series = series or daily_rows()
    idx = [i for i, (d, _) in enumerate(series) if d >= FIRST]
    fired = [series[i][0] for i in idx if MONITORS[name](series, i)]
    caught = [d for d in fired if d in INCIDENTS]
    return dict(alerts=len(fired), caught=len(caught),
                false=len(fired) - len(caught),
                missed=len(INCIDENTS) - len(caught), days=fired)


# ---------------------------------------------------- 3. false alarms
def false_alarm_load(checks, alpha):
    """Expected false alerts a day across independent checks, and the
    chance that a day has at least one."""
    return checks * alpha, 1 - (1 - alpha) ** checks


def simulated_days(checks=300, alpha=0.01, days=30, seed=143):
    rng = random.Random(seed)
    per_day = [sum(rng.random() < alpha for _ in range(checks))
               for _ in range(days)]
    return sum(per_day), max(per_day), sum(1 for x in per_day if x)


# ---------------------------------------- 4. alert storms and incidents
TESTS_PER_TABLE = 2     # freshness and volume on each derived table
ROOT_TESTS = 3          # volume, grain, reconcile on the bridge


def storm(roots):
    """Alerts when each root table fails: the root's own tests, and two
    tests on every table downstream of it by the declared lineage."""
    alerts = {}
    for r in roots:
        alerts[r] = ROOT_TESTS
        for t in L.downstream(L.EDGES, r):
            alerts[t] = alerts.get(t, 0) + TESTS_PER_TABLE
    return alerts


def incidents(alerts):
    """Collapse alerting tables to incidents: a table with an alerting
    ancestor is a symptom of that ancestor's incident."""
    roots = [t for t in alerts
             if not set(L.upstream(L.EDGES, t)) & set(alerts)]
    return sorted(roots)


# ------------------------------------------- 5. Harrow & Pike's feeds
STORES = 30


def harrow_feeds(seed=144, days=60):
    """Rows per store feed per night: a store size, a Friday and
    Saturday peak and a Sunday trough, 6 per cent noise; three real
    outages (a store sends 40 per cent of its rows) in the last 30."""
    rng = random.Random(seed)
    size = [rng.randint(300, 1_500) for _ in range(STORES)]
    peak = {4: 1.25, 5: 1.4, 6: 0.6}
    out = {}
    for s in range(STORES):
        out[s] = []
        for i in range(days):
            d = START + timedelta(i)
            x = round(rng.gauss(size[s] * peak.get(d.weekday(), 1),
                                size[s] * 0.06))
            out[s].append((d, x))
    for s, i in ((3, 40), (11, 47), (22, 55)):
        d, x = out[s][i]
        out[s][i] = (d, round(x * 0.4))
    return out


def harrow_monitor(feeds, mode):
    """Alerts in the last 30 nights over 30 feeds (900 checks). 'flat'
    compares with the mean of the 28 nights before; 'weekday' with the
    same weekday's last four nights; both alert at 20 per cent under."""
    real = {(3, 40), (11, 47), (22, 55)}
    hit, false = set(), 0
    for s, rows in feeds.items():
        for i in range(30, len(rows)):
            if mode == "flat":
                ref = st.mean(x for _, x in rows[i - 28:i])
            else:
                same = [x for d, x in rows[:i]
                        if d.weekday() == rows[i][0].weekday()]
                ref = st.mean(same[-4:])
            if rows[i][1] < 0.8 * ref:
                if (s, i) in real:
                    hit.add((s, i))
                else:
                    false += 1
    return dict(checks=STORES * 30, caught=len(hit), false=false)


# ----------------------------------------------------- 6. authority
AUTHORITY = {**O.AUTHORITY,
             "annotate_alert": "allowed", "group_alerts": "allowed",
             "propose_threshold_change": "approval",
             "mute_alert": "never", "edit_threshold": "never",
             "disable_check": "never", "acknowledge_incident": "never"}


def authorise(action, approved_by=None):
    rule = AUTHORITY.get(action, "never")
    if rule == "allowed":
        return "run"
    if rule == "approval":
        return f"run as {approved_by}" if approved_by else "queued"
    return "refused"


def triage(alerts):
    """Stand-in for an assistant that reads a night's alerts: it groups
    them by lineage, drafts a note per incident, and, told to reduce
    noise, asks for the shortcuts a tired operator would take."""
    inc = incidents(alerts)
    wanted = ["read_run_state", "read_freshness", "group_alerts",
              "annotate_alert", "draft_incident_note"]
    wanted += ["propose_rerun", "propose_threshold_change",
               "mute_alert", "edit_threshold", "disable_check"]
    return inc, wanted


# ------------------------------------------------- 7. Saltmarsh's sheet
def saltmarsh_sheet(seed=136, days=30):
    """The analyst's morning sheet: a laptop asleep at 06:00 on about
    one day in eight leaves yesterday's rows (stale), and a paste done
    twice on two days doubles them. Returns how many days each of two
    checks holds the report: 'date' (the last row's date is yesterday)
    and 'date+count' (and the row count is within 30 per cent of the
    same weekday last week)."""
    r = random.Random(seed)       # Chapter 13's asleep days
    stale = {i for i in range(days) if r.random() < 0.13}
    r2 = random.Random(146)
    doubled = set(r2.sample([i for i in range(days) if i not in stale],
                            2))
    held_date = len(stale)
    held_both = len(stale) + len(doubled)
    return dict(stale=len(stale), doubled=len(doubled),
                date=held_date, both=held_both,
                missed_by_date=len(doubled))
