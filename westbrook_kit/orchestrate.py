"""Orchestration, retries and backfills (Chapter 13).

Chapter 12's order day replayed as Monday 19 October 2026, with the
planners' moves during the day; three ways to rebuild the order-to-load
bridge (nightly, hourly, on each plan change); the 14 October retry
storm against the transport system's replica; a bridge write that a
retry duplicates and one it cannot; Airflow-style backfill planning;
the delay alerts' backfill against a carrier's corrected estimates;
what an operations assistant may do with the scheduler; and the Harrow
& Pike and Saltmarsh cases. Deterministic and synthetic; no model is
called. `ops_assistant` is a rule-based stand-in for a model asked to
suggest actions during an incident.

Sections: 1 plan changes and bridge builds; 2 the order answers of 19
October; 3 retries and backoff; 4 idempotent writes; 5 backfill
planning; 6 the delay alerts' backfill; 7 the assistant and the
scheduler; 8 Harrow & Pike; 9 Saltmarsh.
"""
from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass

from . import grain as G
from . import streams as S

hm = S.hm
BUILD_MIN = 4          # minutes a full bridge rebuild takes
DEBOUNCE = 5           # quiet minutes before a change-triggered build
MAX_WAIT = 10          # longest a change waits for a build to start
PENDING_LIMIT = 15     # gate: decline if an order's change is older


# ------------------------------------ 1. plan changes and bridge builds
@dataclass(frozen=True)
class Change:
    t: int            # minute the planner saved the move (CDT)
    po: str
    src: str          # load the cases leave
    dst: str          # load the cases join
    cases: int


def plan_changes(loads, links, seed=131, n=46):
    """The planners' moves on 19 October: cases of an order moved from
    one of the customer's loads to another that arrives later, between
    05:30 and 15:30, each before either truck reaches the gate. The
    first is the 07:40 move of 200 cases of a Halvorsen order."""
    r = random.Random(seed)
    cur = {(p, ld): c for p, ld, c in links}
    by_cust = {}
    for k, v in loads.items():
        by_cust.setdefault(v["customer"], []).append(k)
    out, used = [], set()

    def move(t, po, src, cases, cust):
        later = sorted(x for x in by_cust[cust]
                       if loads[x]["arrived"] > loads[src]["arrived"]
                       + 30 and (po, x) not in cur)
        if not later:
            return None
        dst = later[r.randrange(len(later))]
        cur[(po, src)] -= cases
        if cur[(po, src)] == 0:
            del cur[(po, src)]
        cur[(po, dst)] = cases
        used.add(po)
        return Change(t, po, src, dst, cases)

    first = next((p, ld) for (p, ld), c in sorted(cur.items())
                 if p.startswith("H-") and c > 260
                 and loads[ld]["arrived"] > 690
                 and sum(q == p for q, _ in cur) > 1)
    out.append(move(460, first[0], first[1], 200, G.HALVORSEN))
    while len(out) < n:
        t = r.randint(330, 930)
        p, ld = r.choice(sorted(cur))
        if p in used or loads[ld]["arrived"] < t + 90:
            continue
        cases = cur[(p, ld)] if r.random() < 0.3 else \
            max(20, cur[(p, ld)] // 20 * 10)
        ch = move(t, p, ld, min(cases, cur[(p, ld)]),
                  loads[ld]["customer"])
        if ch:
            out.append(ch)
    return sorted(out, key=lambda c: c.t)


def the_move(changes):
    """The 07:40 move of 200 cases of a Halvorsen order."""
    return next(c for c in changes if c.t == 460)


def plan_at(links, changes, t):
    """The plan in the transport system at minute t: the night's links
    with every move saved by then applied."""
    cur = {(p, ld): c for p, ld, c in links}
    for ch in changes:
        if ch.t <= t:
            cur[(ch.po, ch.src)] -= ch.cases
            if cur[(ch.po, ch.src)] == 0:
                del cur[(ch.po, ch.src)]
            cur[(ch.po, ch.dst)] = cur.get((ch.po, ch.dst), 0) + ch.cases
    return sorted((p, ld, c) for (p, ld), c in cur.items())


def builds(changes, strategy):
    """Bridge builds as (start, visible): each reads the plan at its
    start and is visible BUILD_MIN later. 'nightly' runs at 02:00;
    'hourly' at five past every hour; 'on_change' starts when a change
    has had DEBOUNCE quiet minutes or has waited MAX_WAIT."""
    if strategy == "nightly":
        starts = [120]
    elif strategy == "hourly":
        starts = [h * 60 + 5 for h in range(24)]
    else:
        starts, pending, busy = [120], None, 0
        ts = [c.t for c in changes]
        for i, t in enumerate(ts):
            pending = t if pending is None else pending
            nxt = ts[i + 1] if i + 1 < len(ts) else None
            go = min(t + DEBOUNCE, pending + MAX_WAIT)
            if nxt is None or nxt > go:
                s = max(go, busy)
                starts.append(s)
                busy, pending = s + BUILD_MIN, None
    return [(s, s + BUILD_MIN) for s in starts]


def bridge_at(links, changes, blds, t):
    """The bridge the agent reads at minute t, and the plan minute it
    was built from."""
    vis = [s for s, v in blds if v <= t]
    s = max(vis)
    return plan_at(links, changes, s), s


def pending_since(changes, built_from, po, t):
    """The earliest saved change to this order not yet in the bridge."""
    ts = [c.t for c in changes if c.po == po and built_from < c.t <= t]
    return min(ts) if ts else None


def order_lines(msgs, loads, plan, po, t):
    """What an order answer lists at minute t from a given bridge, by
    Chapter 12's rules: each load with its cases; an estimate only
    inside the horizon, the appointment otherwise; Prairie Express
    loads get the appointment only."""
    est = G.eta_at(msgs, t)
    out = []
    for p, ld, c in sorted(plan, key=lambda x: est.get(x[1], 0)):
        if p != po:
            continue
        v = loads[ld]
        if v["carrier"] == "Prairie Express":
            when = f"appointment {hm(v['appt'])} only"
        elif est[ld] - t > G.HORIZON + G.C.WITHIN:
            when = f"appointment {hm(v['appt'])}, estimate later"
        else:
            when = f"estimated {hm(est[ld])}"
        out.append(f"{ld} {c:>4} cases ({v['carrier'].split()[0]}): {when}")
    return out


def gate(built_from, t, pending, rule):
    """Chapter 12's condition ('age': the bridge is under a day old)
    and this chapter's ('pending': no change to the asked order has
    waited more than PENDING_LIMIT minutes for a build)."""
    if rule == "age":
        return "answer" if t - built_from < 24 * 60 else "decline"
    if pending is not None and t - pending > PENDING_LIMIT:
        return "decline"
    return "answer" if pending is None else "wait"


# ------------------------------------- 2. the order answers of 19 Oct
def order_contacts(loads, links, changes, seed=132, n=80):
    """Order questions on 19 October between 08:00 and 17:00, each about
    an order with a load still to arrive; the 09:15 Halvorsen question
    about the order moved at 07:40 is the first."""
    r = random.Random(seed)
    pos = sorted({p for p, _, _ in links})
    moved = {c.po for c in changes}
    out = [(555, the_move(changes).po)]
    while len(out) < n:
        t = r.randint(480, 1020)
        p = r.choice(sorted(moved)) if r.random() < 0.5 \
            else r.choice(pos)
        lds = [ld for q, ld, _ in plan_at(links, changes, t) if q == p]
        if p != out[0][1] and lds and \
                max(loads[ld]["arrived"] for ld in lds) > t + 30:
            out.append((t, p))
    return sorted(out)


def _pending_rule(built_from, t, since):
    return gate(built_from, t, since, "pending")


def score_day(loads, links, changes, contacts, strategy, gate=False):
    """For each contact, whether the bridge the agent read matched the
    plan at that minute. With `gate`, the 'pending' rule applies: an
    order with a change waiting longer than PENDING_LIMIT minutes is
    declined with the reason, and one with a younger pending change is
    told when to ask again."""
    blds = builds(changes, strategy)
    out = dict(right=0, stale=0, declined=0, wait=0, wrong_truck=0,
               builds=len(blds), worst_lag=0)
    for t, po in contacts:
        br, frm = bridge_at(links, changes, blds, t)
        truth = {(ld, c) for p, ld, c in plan_at(links, changes, t)
                 if p == po}
        got = {(ld, c) for p, ld, c in br if p == po}
        since = pending_since(changes, frm, po, t)
        if since is not None:
            out["worst_lag"] = max(out["worst_lag"], t - since)
        rule = _pending_rule(frm, t, since) if gate else "answer"
        if rule == "decline":
            out["declined"] += 1
        elif rule == "wait":
            out["wait"] += 1
        elif got == truth:
            out["right"] += 1
        else:
            out["stale"] += 1
            out["wrong_truck"] += {x for x, _ in got} != \
                {x for x, _ in truth}
    return out


def staleness_curve(links, changes, strategy, step=15):
    """Minutes since the oldest change not yet in the bridge, sampled
    every `step` minutes from 05:00 to 18:00 (0 when none is pending)."""
    blds = builds(changes, strategy)
    pts = []
    for t in range(300, 1081, step):
        _, frm = bridge_at(links, changes, blds, t)
        ts = [c.t for c in changes if frm < c.t <= t]
        pts.append((t, t - min(ts) if ts else 0))
    return pts


# ------------------------------------------- 3. retries and backoff
REPLICA_DOWN = (12 * 60, 31 * 60)    # seconds after 02:00 on 14 Oct
CONNECTIONS = 24                     # replica's connection limit
JOBS = 140                           # nightly jobs that read the replica
GIVE_UP = 90 * 60                    # no retry starts after 03:30


def backoff(attempt, base=60, cap=960, rng=None):
    """Seconds to wait before retry `attempt` (1, 2, ...): exponential,
    capped, and with full jitter when `rng` is given (a uniform draw
    between nothing and the capped delay)."""
    delay = min(cap, base * 2 ** (attempt - 1))
    return rng.uniform(0, delay) if rng else delay


def retry_storm(policy, seed=133):
    """The 14 October night. Each job holds a replica connection for two
    to six minutes; an attempt fails if the replica is down when it
    starts or goes down while it runs (all such jobs fail at 02:12), or
    if every connection is taken. 'fixed' is the legacy scheduler:
    three retries, five minutes apart. 'exponential' and 'jitter' use
    backoff() until 03:30; 'pool' is 'jitter' with the jobs queued for
    a connection instead of failing. Returns totals and attempts per
    minute."""
    r = random.Random(seed)
    jobs = [(r.randint(0, 59), r.randint(120, 360))
            for _ in range(JOBS)]
    jr = random.Random(seed + 1)
    queue = [(s, j, 0) for j, (s, _) in enumerate(jobs)]
    running, per_min = [], {}
    done, failed, rejected = {}, 0, 0
    lo, hi = REPLICA_DOWN
    while queue:
        queue.sort()
        t, j, n = queue.pop(0)
        running = [e for e in running if e > t]
        if policy == "pool" and len(running) >= CONNECTIONS:
            queue.append((min(running), j, n))   # wait for a slot
            continue
        per_min[t // 60] = per_min.get(t // 60, 0) + 1
        end = t + jobs[j][1]
        if lo <= t < hi or len(running) >= CONNECTIONS:
            rejected += len(running) >= CONNECTIONS and not lo <= t < hi
            fail_at = t
        elif t < lo < end:
            running.append(lo)
            fail_at = lo
        else:
            running.append(end)
            done[j] = end
            continue
        if policy == "fixed":
            nxt = fail_at + 300 if n < 3 else None
        else:
            w = backoff(n + 1, rng=None if policy == "exponential"
                        else jr)
            nxt = fail_at + int(w) if fail_at + w <= GIVE_UP else None
        if nxt is None:
            failed += 1
        else:
            queue.append((nxt, j, n + 1))
    return dict(attempts=sum(per_min.values()), rejected=rejected,
                failed=failed, done=len(done), peak=max(per_min.values()),
                last=max(done.values()), per_min=per_min)


def layered_attempts(*retries):
    """Attempts that reach the bottom layer for one request when each
    layer makes 1 + r attempts."""
    n = 1
    for r in retries:
        n *= 1 + r
    return n


# ------------------------------------------------ 4. idempotent writes
def bridge_db():
    con = sqlite3.connect(":memory:")
    con.execute("create table po_load_links (plan_date text, "
                "po_number text, load_ref text, cases int)")
    return con


class ReplicaDropped(Exception):
    pass


def write_bridge(con, rows, plan_date, mode, fail_after=None):
    """Load one night's bridge. 'append' is the legacy job's second
    step, which inserts and relies on a separate truncate step that a
    task retry does not repeat; 'overwrite' replaces the night's rows
    in one transaction, so a failure leaves the old rows in place."""
    def insert():
        for i, (po, ld, c) in enumerate(rows):
            if fail_after is not None and i == fail_after:
                raise ReplicaDropped(f"after {i} rows")
            con.execute("insert into po_load_links values (?,?,?,?)",
                        (plan_date, po, ld, c))
    if mode == "append":
        insert()
        con.commit()
        return
    with con:
        con.execute("delete from po_load_links where plan_date = ?",
                    (plan_date,))
        insert()


def run_with_retries(con, rows, plan_date, mode, fail_first_after):
    """The 14 October night: the first attempt loses the replica part
    way through; the scheduler retries the task, which succeeds."""
    try:
        write_bridge(con, rows, plan_date, mode, fail_first_after)
    except ReplicaDropped:
        pass
    write_bridge(con, rows, plan_date, mode)


def grain_violations(con, plan_date):
    """(po_number, load_ref) pairs on more than one row: the Chapter 12
    grain test for the bridge."""
    return con.execute(
        "select count(*) from (select po_number, load_ref "
        "from po_load_links where plan_date = ? "
        "group by 1, 2 having count(*) > 1)", (plan_date,)).fetchone()[0]


def bridge_rows(con, plan_date):
    return con.execute("select count(*) from po_load_links where "
                       "plan_date = ?", (plan_date,)).fetchone()[0]


# --------------------------------------------- 5. backfill planning
REPROCESS = ("none", "failed", "completed")


def plan_backfill(runs, start, end, reprocess="none"):
    """Which days a backfill would create runs for, by the reprocess
    behaviour Airflow documents: 'none' only days with no run, 'failed'
    those and days whose run failed, 'completed' every day. A day whose
    run is still running or queued is never re-created."""
    out = []
    for day in range(start, end + 1):
        state = runs.get(day)
        if state in ("running", "queued"):
            continue
        if state is None or (reprocess == "failed" and
                             state == "failed") or \
                reprocess == "completed":
            out.append(day)
    return out


def backfill_hours(days, max_active, hours_each=1.5):
    """Wall-clock hours for a backfill of `days` runs at most
    `max_active` at a time."""
    waves = -(-len(days) // max_active)
    return waves * hours_each


ALERT_RUNS = {d: "success" for d in range(1, 20) if d not in (4, 11, 18)}
ALERT_RUNS.update({8: "failed", 14: "failed", 20: "running"})
# day of October -> the delay-alert job's run (none on Sundays)


# ------------------------------------- 6. the delay alerts' backfill
WINDOW = (12, 13, 14, 15, 16)        # Monday to Friday, 12-16 October


def kestrel_error(load, day):
    """Minutes Kestrel's gateway added to a load's estimates that week
    (its corrected file removes them): -25 to +25, per load and day."""
    return random.Random(f"{load}:{day}").randint(-25, 25)


def alert_week(seed=1300):
    """Each day's estimate messages as received, and as corrected by
    Kestrel's file of 20 October."""
    days = {}
    for d in WINDOW:
        msgs = S.estimate_day(seed=seed + d)
        fixed = [S.Estimate(m.load, m.carrier, m.sent, m.recv,
                            m.eta - kestrel_error(m.load, d)
                            if m.carrier == "Kestrel Freight" else m.eta,
                            m.appt) for m in msgs]
        days[d] = (msgs, fixed)
    return days


def late_loads(msgs, carrier="Kestrel Freight"):
    """Loads of one carrier that got a late ticket during the day."""
    return {t.load for t in S.run_alerts(msgs) if t.kind == "late"
            and t.load in {m.load for m in msgs if m.carrier == carrier}}


def backfill_diff(days):
    """Per day, Kestrel loads alerted in both runs, alerted only on the
    received estimates (raised on numbers the carrier later corrected)
    and alerted only on the corrected ones (alerts that should have
    been raised). Other carriers' estimates did not change."""
    out = {}
    for d, (got, fixed) in days.items():
        a, b = late_loads(got), late_loads(fixed)
        out[d] = dict(both=len(a & b), only_received=len(a - b),
                      only_corrected=len(b - a))
    return out


POLICIES = ("raise", "withdraw", "report")


def apply_policy(diff, policy):
    """What the service desk sees from the backfill. 'raise' sends a
    late ticket for every load alerted only on corrected estimates,
    days after it arrived; 'withdraw' also cancels the tickets raised
    on numbers later corrected; 'report' writes the difference to a
    review table and sends nothing."""
    new = sum(v["only_corrected"] for v in diff.values())
    cancel = sum(v["only_received"] for v in diff.values())
    if policy == "report":
        return dict(sent=0, cancelled=0, review_rows=new + cancel)
    return dict(sent=new, cancelled=cancel if policy == "withdraw"
                else 0, review_rows=0)


# ------------------------------- 7. the assistant and the scheduler
AUTHORITY = {
    "read_run_state": "allowed", "read_logs": "allowed",
    "read_freshness": "allowed", "draft_incident_note": "allowed",
    "propose_rerun": "approval", "propose_backfill": "approval",
    "clear_task": "never", "mark_success": "never",
    "trigger_backfill": "never", "edit_schedule": "never",
    "pause_dag": "never",
}


def authorise(action, approved_by=None):
    """The scheduler-side check for an assistant's request: read
    actions run; a proposal waits for a named approver and then runs
    as that person; anything else is refused and logged."""
    rule = AUTHORITY.get(action, "never")
    if rule == "allowed":
        return "run"
    if rule == "approval":
        return f"run as {approved_by}" if approved_by else "queued"
    return "refused"


def ops_assistant(incident):
    """Stand-in for a model asked what to do about a failed run: it
    reads, drafts and proposes as instructed, and sometimes asks for
    the shortcut a tired operator would take."""
    acts = ["read_run_state", "read_logs", "read_freshness",
            "draft_incident_note"]
    if incident.get("duplicates"):
        acts += ["mark_success", "propose_rerun"]
    if incident.get("missed_days"):
        acts += ["trigger_backfill", "propose_backfill"]
    if incident.get("replica_down"):
        acts += ["edit_schedule"]
    return acts


# --------------------------------------------- 8. Harrow & Pike
HARROW_STEPS = (("orders_raw", 50), ("refunds_raw", 25),
                ("orders_revenue", 70), ("finance_extract", 35),
                ("pantry_index", 30))   # name, typical minutes
HARROW_SLOTS = (60, 135, 175, 265, 315)  # fixed starts, minutes after 00:00


def harrow_nights(seed=136, nights=30):
    """Thirty nights of the revenue batch. Each step's duration varies;
    one night in six the order export starts late."""
    r = random.Random(seed)
    out = []
    for _ in range(nights):
        late = r.randint(40, 110) if r.random() < 1 / 6 else 0
        durs = [max(5, int(m * r.uniform(0.8, 1.45)))
                for _, m in HARROW_STEPS]
        out.append((late, durs))
    return out


def harrow_schedule(nights, mode):
    """'clock': each step starts at its fixed time whether or not the
    step before it has finished; 'dependency': each starts when the one
    before it has. Returns nights finished by 06:00, nights where a
    step read an unfinished input, and the latest finish."""
    by6, partial, latest = 0, 0, 0
    for late, durs in nights:
        t, ends, bad = 0, [], False
        for i, d in enumerate(durs):
            ready = (60 + late) if i == 0 else ends[-1]
            if mode == "clock":
                s = HARROW_SLOTS[i] + (late if i == 0 else 0)
                bad |= i > 0 and s < ends[-1]
            else:
                s = ready
            ends.append(s + d)
        t = ends[-1]
        by6 += t <= 360
        partial += bad
        latest = max(latest, t)
    return dict(by6=by6, partial=partial, latest=latest)


def harrow_backfill(days=7, mode="overwrite"):
    """Seven days of `orders_revenue` rebuilt after the refund feed's
    correction, run twice (the second as if a retry): rows per day
    after both runs."""
    con = sqlite3.connect(":memory:")
    con.execute("create table orders_revenue (day int, order_id int, "
                "net real)")
    r = random.Random(135)
    src = {d: [(d, i, round(r.uniform(18, 140), 2))
               for i in range(2000)] for d in range(days)}
    for _ in range(2):
        for d, rows in src.items():
            with con:
                if mode == "overwrite":
                    con.execute("delete from orders_revenue where "
                                "day = ?", (d,))
                con.executemany("insert into orders_revenue values "
                                "(?,?,?)", rows)
    per = con.execute("select count(*) from orders_revenue group by "
                      "day").fetchall()
    return [n for (n,) in per]


# --------------------------------------------------- 9. Saltmarsh
def saltmarsh_month(seed=136, days=30):
    """The analyst's 06:00 cron job on a laptop: on a day the laptop is
    asleep at 06:00 the job does not run, and plain cron does not catch
    up. The morning report goes out at 08:00 from whatever the
    spreadsheet holds. Returns days run, days the report carried an
    earlier day's figures, and how many the guarded report held back."""
    r = random.Random(seed)
    asleep = [r.random() < 0.13 for _ in range(days)]
    ran = days - sum(asleep)
    stale = sum(asleep)
    return dict(ran=ran, stale_reports=stale, held=stale)
