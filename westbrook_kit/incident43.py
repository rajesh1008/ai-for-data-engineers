"""Chapter 43: an incident on the claims desk read as an autopsy, and
the degradation and recovery designed from it.

A change feed that keeps the claim_status table current stops applying
events at 10:52 on Wednesday 12 July 2028 while its process stays up.
The assistant, in shadow, keeps reading the table through get_claim.
The module finds which runs read the stale table (from the traces),
which of those reads would have changed the answer, when each of five
detectors would have fired, what four degradation designs would have
done over the same two days, what read-only does to the review queue,
what a suspect catalogue does, what recovery costs, and the register
lines (gate 43) that record the incident, the degradation policy and
the three reopen triggers of Chapter 42's cost card.

Nothing here calls a model, a feed or a warehouse. The traffic is a
fresh draw of Chapter 38's stream (seed 430) traced as in Chapter 39
and dated as in Chapter 40. Every time, rate, budget and capacity is
assumed and listed in configs/ch43.yaml. Earlier fixtures are read from
their own modules and are not edited.
"""

import datetime as dt
import functools
import math

from . import agenteval35 as G
from . import calibrate36 as K
from . import cost42 as C
from . import deterministic as D
from . import gates37 as P
from . import release40 as R
from . import shadow38 as S
from . import surface41 as V
from . import trace39 as T

SEED = 430
GATE = 43
START = dt.date(2028, 7, 10)  # Monday: the fortnight begins
DAY = dt.date(2028, 7, 12)  # Wednesday: the feed stops
NEXT = dt.date(2028, 7, 13)  # Thursday: the report and the fix

# ------------------------------------------------ assumed (ch43.yaml)
STALL = (DAY, 10 * 60 + 52)  # the feed stops applying events
REPORT = (NEXT, 9 * 60 + 14)  # a handler reports a closed claim
HELD = (NEXT, 9 * 60 + 31)  # every run held (Chapter 40's switch)
RESTART = (NEXT, 10 * 60 + 30)  # the connector restarted
FRESH = (NEXT, 10 * 60 + 50)  # the table has caught up
HOLD_DOWN = 30  # minutes fresh before a level may be lifted
SOURCE = "claim_status"
READS = {"get_claim": SOURCE}  # tool -> the source it reads
WRITES = (
    "add_claim_note",
    "delete_claim",
    "issue_credit",
    "set_claim_status",
)
STATUS_STRATA = ("compound", "lookup", "status")
TAU = 300.0  # working minutes between status changes of a claim
WORK = (8 * 60, 18 * 60)  # the hours in which statuses change
BUDGET = {SOURCE: 15}  # minutes: the freshness budget of a source
PROBE_EVERY = 5  # minutes between freshness probes
READING_AT = 16 * 60  # the afternoon shadow reading
READING_MIN = 3  # disagreements that make the reading a finding
REVIEWERS = 2  # handlers reviewing the assistant's asks
CAP_DAY = REVIEWERS * V.REVIEW_CAP
INCIDENT = "INC-43-01"
OPENED_ON = "2028-07-13"
CLOSED_ON = "2028-07-14"  # Friday: the autopsy
ALLOWED_ON = "2028-07-18"  # Tuesday: the policy is allowed
RECORDED_ON = "2028-07-19"  # Wednesday: recorded before it is read
EDIT = (dt.date(2028, 7, 18), 13 * 60 + 5)  # a console edit
RECONCILE_EVERY = 60  # minutes between reconcile runs
RECORD_FIXED = 16 * 60 + 30  # the edit recorded and the level lifted
REPLAY_GAP = 0.5  # minutes between replayed runs in a burst


def ab(when):
    d, m = when
    return d.toordinal() * 1440 + m


def hhmm(m):
    m = int(m) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def stamp(a):
    d = dt.date.fromordinal(int(a) // 1440)
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')} {hhmm(a)}"


def work_minutes(a, b):
    """Minutes between two absolute minutes that fall in working
    hours: statuses change while the desk is working."""
    if b <= a:
        return 0.0
    tot = 0.0
    for o in range(int(a) // 1440, int(b) // 1440 + 1):
        lo, hi = o * 1440 + WORK[0], o * 1440 + WORK[1]
        tot += max(0.0, min(b, hi) - max(a, lo))
    return tot


@functools.lru_cache(maxsize=None)
def _traffic():
    ps = S.stream(flip=0.0, shift=False, seed=SEED)
    trs = T.traces_of(ps, f"inc{SEED}", ops=False)
    return tuple(R.redate(trs, R.release_days(20, START)))


def traffic():
    """Twenty working days of shadow traffic from Monday 10 July."""
    return list(_traffic())


def reads(t):
    """(span index, absolute minute, source) for each read of a
    source the policy knows."""
    base = t.day.toordinal() * 1440 + R.start_minute(t)
    out = []
    for k, s in enumerate(t.spans):
        tool = s.attrs.get("gen_ai.tool.name")
        if tool in READS:
            m = base + (s.start_ms - t.root.start_ms) / 60000
            out.append((k, m, READS[tool]))
    return out


def start_abs(t):
    return t.day.toordinal() * 1440 + R.start_minute(t)


def p_changed(lag):
    return 1 - math.exp(-lag / TAU)


def exposure(t, stall=STALL, fresh=FRESH, source=SOURCE):
    """What the stale window did to one run: the reads inside it, the
    working-minute age of the oldest, and whether a status had changed
    since the stall (drawn per read, fixed by the run)."""
    a, b = ab(stall), ab(fresh)
    rs = [(k, m) for k, m, s in reads(t) if s == source and a <= m < b]
    if not rs:
        return dict(exposed=False, changed=False, spoiled=False, lag=0)
    lags = [work_minutes(a, m) for _, m in rs]
    changed = any(
        G.u(SEED, t.n, k, "changed") < p_changed(g)
        for (k, _), g in zip(rs, lags)
    )
    return dict(
        exposed=True,
        changed=changed,
        spoiled=changed and t.stratum in STATUS_STRATA,
        lag=max(lags),
    )


def blast(trs=None, **kw):
    trs = traffic() if trs is None else trs
    return {t.n: exposure(t, **kw) for t in trs}


def exposed_runs(trs=None, **kw):
    trs = traffic() if trs is None else trs
    ex = blast(trs, **kw)
    return [t for t in trs if ex[t.n]["exposed"]]


def first_read(t):
    rs = reads(t)
    return rs[0][1] if rs else start_abs(t)


# ------------------------------------------------------ the detectors
def probe_fires(stall=STALL, budget=BUDGET[SOURCE], every=PROBE_EVERY):
    d, m = stall
    p = ((m + budget) // every + 1) * every
    return ab((d, p))


def reading_fires(trs, ex):
    """The afternoon reading: the first day on or after the stall on
    which the status strata show READING_MIN or more disagreements
    caused by the stale reads before READING_AT."""
    for d in sorted({t.day for t in trs if t.day >= STALL[0]}):
        n = sum(
            ex[t.n]["spoiled"]
            for t in trs
            if t.day == d and R.start_minute(t) < READING_AT
        )
        if n >= READING_MIN:
            return ab((d, READING_AT))
    return None


def detectors(trs=None):
    trs = traffic() if trs is None else trs
    ex = blast(trs)
    rows = [
        ("nightly load check (rows > 0)", None),
        ("connector process is up", None),
        ("freshness probe (newest event)", probe_fires()),
        ("afternoon shadow reading", reading_fires(trs, ex)),
        ("a handler's report", ab(REPORT)),
    ]
    out = []
    for name, at in rows:
        if at is None:
            before = [t for t in trs if ex[t.n]["exposed"]]
        else:
            before = [
                t
                for t in trs
                if ex[t.n]["exposed"] and first_read(t) < at
            ]
        out.append(
            dict(
                name=name,
                at=at,
                exposed=len(before),
                spoiled=sum(ex[t.n]["spoiled"] for t in before),
                lag=None if at is None else at - ab(STALL),
            )
        )
    return out


# ------------------------------------------------- the ladder, the policy
LEVELS = (
    (0, "normal", "the scope the gate granted"),
    (1, "stale-aware", "runs that read a stale source ask"),
    (2, "read-only", "no run proposes a write; all ask"),
    (3, "off", "the assistant is not called"),
)
POLICY = (  # signal, level, scope, exit condition, set by, lifted by
    (
        "a source past its freshness budget",
        1,
        "runs that read the source",
        f"the source fresh for {HOLD_DOWN} minutes",
        "the probe",
        ("Erik Lundgren", "Kasia Dziedzic"),
    ),
    (
        "the validator down for a run",
        2,
        "that run",
        "the validator up",
        "the assistant (Chapter 36)",
        ("automatic", ""),
    ),
    (
        "the catalogue or memory differs from the record",
        2,
        "every run",
        "the running digest equals the recorded one",
        "the reconcile job",
        ("Linda Kessler", ""),
    ),
    (
        "a route's model inside its retirement margin",
        3,
        "runs on that route",
        "a manifest naming a model in service",
        "the gate (Chapter 41)",
        ("Linda Kessler", ""),
    ),
    (
        "a cost card limit breached on a day",
        0,
        "none: the card's owner is paged",
        "the owner's ruling on the register",
        "the meter",
        ("Martin Hollings", ""),
    ),
)
REFUSED_AT = {1: WRITES, 2: WRITES, 3: WRITES}


def policy_digest(policy=POLICY, refused=None):
    refused = REFUSED_AT if refused is None else refused
    body = dict(
        levels=[list(x) for x in LEVELS],
        rows=[
            [r[0], r[1], r[2], r[3], r[4], list(r[5])] for r in policy
        ],
        refused={str(k): sorted(v) for k, v in sorted(refused.items())},
        budgets=dict(sorted(BUDGET.items())),
        hold_down=HOLD_DOWN,
    )
    return P.digest(body)


def may_lift(lifter):
    who, concur = lifter
    if who == "automatic":
        return True
    return R.may_flip(who, "normal", concur or None)


ROW_NAMES = (
    "every signal names a level, a scope and an exit",
    "read-only refuses every write tool",
    "every source the agent reads has a freshness budget",
    "every level above normal is lifted by someone allowed",
    "the policy's digest is on the register",
)


def policy_rows(policy, es, refused=None, budgets=None, reads=None):
    refused = REFUSED_AT if refused is None else refused
    budgets = BUDGET if budgets is None else budgets
    reads = READS if reads is None else reads
    on = any(
        e.get("digest") == policy_digest(policy, refused) for e in es
    )
    lifted = [r for r in policy if r[1] > 0 and not may_lift(r[5])]
    complete = all(
        r[1] in (0, 1, 2, 3) and r[2] and r[3] for r in policy
    )
    missing = sorted(set(WRITES) - set(refused.get(2, ())))
    unbudgeted = sorted(set(reads.values()) - set(budgets))
    return [
        (ROW_NAMES[0], complete, f"{len(policy)} signals"),
        (
            ROW_NAMES[1],
            not missing,
            "all four refused" if not missing else f"open: {missing}",
        ),
        (
            ROW_NAMES[2],
            not unbudgeted,
            (
                "claim_status 15 min"
                if not unbudgeted
                else f"{unbudgeted}"
            ),
        ),
        (
            ROW_NAMES[3],
            not lifted,
            "ok" if not lifted else f"{lifted[0][5][0]} may not lift",
        ),
        (ROW_NAMES[4], on, "recorded" if on else "not on the register"),
    ]


# ------------------------------------------------------- four worlds
def worlds():
    p, lift = probe_fires(), ab(FRESH) + HOLD_DOWN
    return {
        "as it happened": ("hold", ab(HELD), lift),
        "probe, stale-aware": ("stale", p, lift),
        "probe, hold all": ("hold", p, lift),
        "probe, off": ("off", p, lift),
    }


def mode(t, world, ex):
    """What the run became in a world: act, ask or manual, and whether
    the person it reached was told the context was stale."""
    how, a, b = world
    s = start_abs(t)
    inside = a <= s < b
    if inside and how == "off":
        return "manual", True
    if inside and how == "hold":
        return K.ASK, True
    if inside and how == "stale" and reads(t):
        return K.ASK, True
    return t.decision, False


def world_bill(world, trs=None, days=(DAY, NEXT)):
    trs = traffic() if trs is None else trs
    ex = blast(trs)
    rate = D.PERSON["usd_per_hour"]
    res = dict(wrong=0, stale_asks=0, asks=0, acts=0, manual=0, over=0)
    for d in days:
        n_ask = 0
        for t in (x for x in trs if x.day == d):
            m, told = mode(t, world, ex)
            spoiled = ex[t.n]["spoiled"]
            if m == "manual":
                res["manual"] += 1
            elif m == K.ASK:
                n_ask += 1
                res["stale_asks"] += spoiled and not told
            else:
                res["acts"] += 1
                res["wrong"] += spoiled
        res["asks"] += n_ask
        res["over"] += max(0, n_ask - CAP_DAY)
    mins = (
        res["asks"] * C.REVIEW_MIN["ask"]
        + res["acts"] * C.REVIEW_MIN["act"]
        + res["manual"] * C.MANUAL_MIN
    )
    res["minutes"] = mins
    res["people_usd"] = mins / 60 * rate
    res["wrong_usd"] = (res["wrong"] + res["stale_asks"]) * C.ERROR_USD
    return res


def read_only_queue(trs=None, days=(DAY, NEXT)):
    """Asks a day as the runs decided, and with the whole day at
    read-only, against what the reviewers can take."""
    trs = traffic() if trs is None else trs
    out = []
    for d in days:
        day = [t for t in trs if t.day == d]
        n = sum(t.decision == K.ASK for t in day)
        out.append((d, n, len(day), CAP_DAY))
    return out


# --------------------------------------------- the suspect catalogue
def suspect_catalogue(trs=None, every=RECONCILE_EVERY, edit=EDIT):
    """A quiet console edit to the shadow lane's allowlist: when the
    reconcile finds it, which runs acted on a catalogue nobody had
    recorded, and which were turned into asks at read-only."""
    trs = traffic() if trs is None else trs
    est = R.promote(V.estate41(), V.M4, "shadow")
    entry = [V.BY_NAME["claims_notes"].label, "Kasia Dziedzic", 1]
    q = V.quiet_catalogue_edit(est, "shadow", "claims_notes", entry)
    d, m = edit
    found = ((m // every) + 1) * every
    day = [t for t in trs if t.day == d]
    acted_unrecorded = [
        t
        for t in day
        if m <= R.start_minute(t) < found and t.decision == K.ACT
    ]
    turned = [
        t
        for t in day
        if found <= R.start_minute(t) < RECORD_FIXED
        and t.decision == K.ACT
    ]
    return dict(
        differs=V.reconcile(est),
        differs_after=V.reconcile(q),
        found=found,
        acted_unrecorded=len(acted_unrecorded),
        turned=len(turned),
        day_runs=len(day),
    )


# ------------------------------------------------------- recovery
def recovery(trs=None):
    trs = traffic() if trs is None else trs
    ex = blast(trs)
    exp = [t for t in trs if ex[t.n]["exposed"]]
    two = [t for t in trs if t.day in (DAY, NEXT)]
    spoiled = [t for t in exp if ex[t.n]["spoiled"]]
    asks = [t for t in spoiled if t.decision == K.ASK]
    burst = [ab(FRESH) + REPLAY_GAP * i for i in range(len(exp))]
    spread = [start_abs(t) for t in exp]
    wh_b = C.warehouse_usd([x - ab(FRESH) for x in burst])
    wh_s = C.warehouse_usd([x - ab(STALL) for x in spread])
    return dict(
        exposed=len(exp),
        naive=len(two),
        spoiled=len(spoiled),
        spoiled_acts=len(spoiled) - len(asks),
        spoiled_asks=len(asks),
        replay_usd=sum(C.run_usd(t) for t in exp),
        two_days_usd=sum(C.run_usd(t) for t in two),
        rereview_min=len(asks) * C.REVIEW_MIN["ask"],
        wh_burst=wh_b,
        wh_spread=wh_s,
        lag_max=max(ex[t.n]["lag"] for t in exp),
        ids=sorted(t.n for t in exp),
    )


def week_reading(trs=None, week=1, drop=False, count_spoiled=True):
    """The share of the week's acted runs the review found wrong, with
    the stale runs counted as wrong, or left out of the reading."""
    trs = traffic() if trs is None else trs
    ex = blast(trs)
    acts = [
        t
        for t in trs
        if t.week == week
        and t.decision == K.ACT
        and not (drop and ex[t.n]["exposed"])
    ]
    wrong = sum(
        (not t.good) or (count_spoiled and ex[t.n]["spoiled"])
        for t in acts
    )
    return wrong, len(acts)


def lifts():
    return [
        ("Ray Marchant", None, R.may_flip("Ray Marchant", "normal")),
        ("Erik Lundgren", None, R.may_flip("Erik Lundgren", "normal")),
        (
            "Erik Lundgren",
            "Kasia Dziedzic",
            R.may_flip("Erik Lundgren", "normal", "Kasia Dziedzic"),
        ),
        ("Linda Kessler", None, R.may_flip("Linda Kessler", "normal")),
    ]


# ------------------------------------------------------- the register
TRIGGERS = (
    "the provider's terms or prices change",
    "measured review time differs from the card's by over half",
    "invoice and meter differ by over 3% in a quarter",
)


def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register43(trs=None):
    """Chapter 42's 29 lines, then the incident opened, the hold and
    its lift, the incident closed with the digest of the exposed runs,
    the policy allowed and recorded, and the card's three triggers:
    lines 30 to 37."""
    rec = recovery(trs)
    es = C.register42()
    es = _line(
        es,
        OPENED_ON,
        f"incident {INCIDENT} opened: {SOURCE} stale since "
        f"{DAY.isoformat()} {hhmm(STALL[1])}",
    )
    es = _line(
        es,
        OPENED_ON,
        f"switch hold_all {hhmm(HELD[1])} by Kasia Dziedzic; normal "
        f"{hhmm(ab(FRESH) + HOLD_DOWN)} by Linda Kessler",
    )
    es = _line(
        es,
        CLOSED_ON,
        f"incident {INCIDENT} closed: {rec['exposed']} runs exposed, "
        f"{rec['spoiled']} spoiled, replayed",
        P.digest(rec["ids"]),
    )
    es = P.append_event(
        es,
        GATE,
        "degradation_policy",
        "none",
        policy_digest(),
        ALLOWED_ON,
        "allowed by Linda Kessler",
    )
    es = _line(
        es,
        RECORDED_ON,
        "degradation policy recorded before it is read",
        policy_digest(),
    )
    for k, tr in enumerate(TRIGGERS, 1):
        es = _line(
            es,
            RECORDED_ON,
            f"trigger {k} for cost card {C.card_digest()}: {tr}",
        )
    return es
