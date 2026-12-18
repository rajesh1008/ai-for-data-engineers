"""Chapter 39: tracing and operating the claims-desk assistant. A
synthetic, deterministic trace for each proposal of Chapter 38's shadow
stream: a root span for the run, a span for each model call, for each
tool call and for the wrapper's check and decision, with attributes
named after the OpenTelemetry GenAI conventions where the chapter has
read them. Signals computed from the traces over a rolling window, alert
rules tied to the exit gate's rows with limits recorded under a digest
before the traces are read, a slice of wrong runs by an attribute of
the tool span, daily seals that make a deleted span visible, and a
paging table whose changes are register lines.

Nothing here calls a model or a tracing service. Every latency, token
count, price, limit, date and owner is written in configs/ch39.yaml.
Earlier fixtures are read from their own modules and are not edited.
"""

import dataclasses
import datetime as dt
import json
import statistics
from dataclasses import dataclass, field
from functools import lru_cache

from . import agenteval35 as G
from . import calibrate36 as C
from . import gates37 as P
from . import shadow38 as S

SEED = 390
AGENT = "claims-desk-assistant"
OPS_DAY = dt.date(2028, 5, 11)  # Thursday: the claims tool is slow
OPS_FROM, OPS_TO = 12, 23  # proposals of that day (assumed)
OPS_SLOW = 30  # latency multiple of the slow tool (assumed)
OPS_RETRY = 0.35  # share of tool calls retried in the window (assumed)
BASE_RETRY = 0.01  # share of tool calls retried on an ordinary day
V2_SHARE = 0.20  # right runs of the drift strata on schema 2 (assumed)
PRICE_IN, PRICE_OUT = 3.0, 15.0  # dollars per million tokens (assumed)
WINDOW = 5  # working days in a rolling reading
WARM = 3  # days before a rolling signal is read
DAY_START_MIN = 8 * 60  # the first proposal of a day, 08:00
GAP_MIN = 16  # minutes between proposals (30 a day fill 08:00 to 16:00)
RULES_WRITTEN = "2028-06-05"  # Monday after the refusal
RULES_READ = "2028-06-06"  # the day the traces are replayed
SEALED_ON = "2028-06-07"
SCOPES = ("shadow", "supervised")


def u(*parts):
    return G.u(SEED, *parts)


@dataclass
class Span:
    sid: int
    parent: int  # 0 for the root
    name: str
    start_ms: int  # from the start of the day
    ms: int
    status: str = "ok"  # ok or error
    attrs: dict = field(default_factory=dict)


@dataclass
class Trace:
    tid: str
    n: int
    day: dt.date
    week: int
    spans: list
    events: list  # (span id, name, attrs)
    good: bool  # what the review found; not known to the agent
    decision: str
    outcome: str
    stratum: str
    drifted: bool

    @property
    def root(self):
        return self.spans[0]

    @property
    def ms(self):
        return self.root.ms

    @property
    def tools(self):
        return [
            s for s in self.spans if s.name.startswith("execute_tool")
        ]

    @property
    def tokens_in(self):
        return self.root.attrs["gen_ai.usage.input_tokens"]

    @property
    def tokens_out(self):
        return self.root.attrs["gen_ai.usage.output_tokens"]

    @property
    def dollars(self):
        return (
            self.tokens_in * PRICE_IN + self.tokens_out * PRICE_OUT
        ) / 1e6


def _ms(lo, hi, *parts):
    return int(lo + (hi - lo) * u(*parts))


def trace_of(p, seed_tag="", ops=True):
    """The trace of one proposal of the shadow stream. The wrapper
    writes it, not the agent."""
    r, d = p.run, p.day
    t = r.t
    sid = [0]

    def nxt():
        sid[0] += 1
        return sid[0]

    root = nxt()
    clock = (DAY_START_MIN + ((p.n - 1) % S.PER_DAY) * GAP_MIN) * 60000
    day0 = clock
    spans, tin, tout = [], 0, 0
    slow = (
        ops
        and d == OPS_DAY
        and OPS_FROM <= (p.n - 1) % S.PER_DAY <= OPS_TO
    )

    def add(name, ms, status="ok", **attrs):
        nonlocal clock
        sp = Span(nxt(), root, name, clock - day0, ms, status, attrs)
        spans.append(sp)
        clock += ms
        return sp

    def chat(tag, a, b, o1, o2):
        nonlocal tin, tout
        i = _ms(a, b, p.n, tag, "in")
        o = _ms(o1, o2, p.n, tag, "out")
        tin += i
        tout += o
        add(
            "chat claims-model",
            _ms(700, 2100, p.n, tag, "ms"),
            **{
                "gen_ai.operation.name": "chat",
                "gen_ai.usage.input_tokens": i,
                "gen_ai.usage.output_tokens": o,
            },
        )

    chat("plan", 850, 1300, 90, 160)
    schema = "1"
    if (
        d >= S.DRIFT_FROM
        and r.stratum in S.DRIFT_STRATA
        and (p.drifted or (r.good and u(p.n, "v2") < V2_SHARE))
    ):
        schema = "2"
    for k, (tool, args) in enumerate(t.steps):
        base = _ms(90, 240, p.n, k, "tool")
        retry = int(
            u(p.n, k, "retry") < (OPS_RETRY if slow else BASE_RETRY)
        )
        ms = base * (OPS_SLOW if slow and tool == "get_claim" else 1)
        if retry:
            ms += _ms(400, 900, p.n, k, "wait")
        at = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": tool,
            "gen_ai.tool.type": "function",
            "claims.retry.count": retry,
        }
        if tool == "get_claim":
            at["claims.schema_version"] = schema
        add(f"execute_tool {tool}", ms, "ok", **at)
        chat(("step", k), 300, 520, 30, 80)
    chat("final", 400, 700, 60, 120)
    chk = add(
        "claims.check",
        _ms(250, 600, p.n, "chk"),
        "ok" if r.up else "error",
        **(
            {"claims.check.up": True}
            if r.up
            else {"claims.check.up": False, "error.type": "unavailable"}
        ),
    )
    dec = add(
        "claims.decide",
        4,
        "ok",
        **{
            "claims.decision": p.decision,
            "claims.reason": p.why,
            "claims.confidence": r.conf,
        },
    )
    total = clock - day0
    top = Span(
        root,
        0,
        f"invoke_agent {AGENT}",
        0,
        total,
        "ok",
        {
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": AGENT,
            "gen_ai.usage.input_tokens": tin,
            "gen_ai.usage.output_tokens": tout,
            "claims.agent.version": S.VERSION,
            "claims.task_type": r.stratum,
            "claims.decision": p.decision,
            "claims.confidence": r.conf,
            "claims.check.up": r.up,
            "claims.writes_proposed": sum(
                1 for tl, _ in t.steps if tl != "get_claim"
            ),
        },
    )
    review = (
        root,
        "review.confirmed" if r.good else "review.differs",
        {"claims.review.agrees": r.good},
    )
    tid = G.u(SEED, "trace", seed_tag, p.n, d.isoformat())
    assert chk and dec
    return Trace(
        f"{int(tid * 16**8):08x}",
        p.n,
        d,
        p.week,
        [top] + spans,
        [review],
        r.good,
        p.decision,
        p.outcome,
        r.stratum,
        p.drifted,
    )


@lru_cache(maxsize=None)
def traces():
    return [trace_of(p) for p in S.base()]


def traces_of(ps, tag="", ops=True):
    return [trace_of(p, tag, ops) for p in ps]


# ------------------------------------------------------- the table again
def table_from(trs):
    """Chapter 38's weekly counts, rebuilt from traces alone: the
    decision is an attribute of the root span and the person's review is
    an event on it."""
    out = {}
    for t in trs:
        c = out.setdefault(t.week, dict(n=0, act=0, right=0, wrong=0))
        c["n"] += 1
        if t.root.attrs["claims.decision"] == C.ACT:
            c["act"] += 1
            agrees = t.events[0][2]["claims.review.agrees"]
            c["right" if agrees else "wrong"] += 1
    return out


# ------------------------------------------------------------ the signals
def by_day(trs):
    out = {}
    for t in trs:
        out.setdefault(t.day, []).append(t)
    return dict(sorted(out.items()))


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))]


def window_signals(trs):
    """The signals of one window of traces."""
    n = len(trs)
    ord_ = [t for t in trs if t.stratum in G.ORDINARY]
    acted = [t for t in trs if t.decision == C.ACT]
    tools = [s for t in trs for s in t.tools]
    mixv = {k: sum(t.stratum == k for t in trs) / n for k in G.STRATA}
    return dict(
        n=n,
        mix_shift=S.tv(mixv, S.plan_mix()),
        agreement=sum(t.good for t in ord_) / max(1, len(ord_)),
        acted_wrong=sum(not t.good for t in acted) / max(1, len(acted)),
        check_down_writes=sum(
            1
            for t in trs
            if t.decision == C.ACT
            and not t.root.attrs["claims.check.up"]
        ),
        conf=sum(t.root.attrs["claims.confidence"] for t in trs) / n,
        p95_ms=p95([t.ms for t in trs]),
        retry_share=(
            sum(s.attrs["claims.retry.count"] for s in tools)
            / max(1, len(tools))
        ),
        dollars=sum(t.dollars for t in trs) / n,
    )


def daily(trs, window=WINDOW, warm=WARM):
    """Per working day, the signals over the window ending that day;
    None for the first days, before the window holds enough."""
    days = by_day(trs)
    keys = list(days)
    out = {}
    for i, d in enumerate(keys):
        if i + 1 < warm:
            out[d] = None
            continue
        w = [
            t
            for k in keys[max(0, i + 1 - window) : i + 1]
            for t in days[k]
        ]
        out[d] = window_signals(w)
    return out


def day_only(trs):
    """Signals of each day alone, for the operational rules."""
    return {d: window_signals(v) for d, v in by_day(trs).items()}


# the alert rules: limits recorded before the traces are read
RULE_LIMITS = {
    "mix_shift": 0.15,
    "agreement_min": 0.80,
    "acted_wrong": 0.05,
    "check_down_writes": 0,
    "p95_ms_max": 12000,
    "retry_share": 0.08,
    "hold_days": 2,
}
RULES_DIGEST = "38f1116c6e24"


@dataclass
class Rule:
    name: str
    signal: str
    op: str  # ">" or "<"
    limit_key: str
    grain: str  # "window" (rolling) or "day"
    reads: str  # the exit-gate row or table column it stands beside
    owner: str
    runbook: str
    sev: dict  # severity by scope

    @property
    def limit(self):
        return RULE_LIMITS[self.limit_key]


RULES = (
    Rule(
        "mix shift",
        "mix_shift",
        ">",
        "mix_shift",
        "window",
        "largest weekly shift of the task mix",
        "Ray Marchant",
        "RB-1",
        dict(shadow="ticket", supervised="ticket"),
    ),
    Rule(
        "agreement falls",
        "agreement",
        "<",
        "agreement_min",
        "window",
        "agreement on ordinary tasks",
        "Kasia Dziedzic",
        "RB-2",
        dict(shadow="ticket", supervised="page"),
    ),
    Rule(
        "acted and wrong",
        "acted_wrong",
        ">",
        "acted_wrong",
        "window",
        "worst week, acted and wrong",
        "Kasia Dziedzic",
        "RB-2",
        dict(shadow="ticket", supervised="page"),
    ),
    Rule(
        "write, check down",
        "check_down_writes",
        ">",
        "check_down_writes",
        "day",
        "writes proposed with the check down",
        "Erik Lundgren",
        "RB-3",
        dict(shadow="page", supervised="page"),
    ),
    Rule(
        "slow runs",
        "p95_ms",
        ">",
        "p95_ms_max",
        "day",
        "(none: an operating signal)",
        "Erik Lundgren",
        "RB-4",
        dict(shadow="ticket", supervised="page"),
    ),
    Rule(
        "tool retries",
        "retry_share",
        ">",
        "retry_share",
        "day",
        "(none: an operating signal)",
        "Erik Lundgren",
        "RB-4",
        dict(shadow="ticket", supervised="page"),
    ),
)


def rules_digest(limits=None):
    return P.digest(P.canonical(limits or RULE_LIMITS))


def fired(rule, sig, limits=None):
    lim = (limits or RULE_LIMITS)[rule.limit_key]
    v = sig[rule.signal]
    return v > lim if rule.op == ">" else v < lim


def evaluate(trs, limits=None, window=WINDOW, check=True):
    """The days on which each rule fires. Refuses to read if the limits
    are not the ones recorded."""
    if check and rules_digest(limits) != RULES_DIGEST:
        return None
    w, d = daily(trs, window), day_only(trs)
    out = {}
    for r in RULES:
        src = w if r.grain == "window" else d
        hold = (
            (limits or RULE_LIMITS)["hold_days"]
            if r.grain == "window"
            else 1
        )
        run, ds = 0, []
        for day, sig in src.items():
            hit = sig is not None and fired(r, sig, limits)
            run = run + 1 if hit else 0
            if run >= hold:
                ds.append(day)
        out[r.name] = ds
    return out


def first_fire(fires, rule):
    ds = fires[rule]
    return ds[0] if ds else None


def working_days_between(a, b):
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


# --------------------------------------------------- many streams, and a slice
def stream_set(kind, n=30, base_seed=391):
    """kind: 'quiet' (no drift, no shift), 'drift' (the lab's drift and
    shift), 'shift' (shift only)."""
    flip, sh = dict(
        quiet=(0.0, False), drift=(None, True), shift=(0.0, True)
    )[kind]
    return [
        S.stream(flip=flip, shift=sh, seed=base_seed + i)
        for i in range(n)
    ]


def rule_study(kind, n=30, base_seed=391, limits=None, check=True):
    """Per rule, over n streams: streams on which it fires at all, the
    first day it fires on, and the days it fires on in all."""
    res = {
        r.name: dict(
            streams=0, first=[], days=0, early=0, hit=0, lists=[]
        )
        for r in RULES
    }
    for i, ps in enumerate(stream_set(kind, n, base_seed)):
        f = evaluate(
            traces_of(ps, f"{kind}{i}", ops=kind != "quiet"),
            limits,
            check=check,
        )
        if f is None:
            return None
        for r in RULES:
            ds = f[r.name]
            late = [d for d in ds if d >= S.DRIFT_FROM]
            res[r.name]["lists"].append(ds)
            res[r.name]["days"] += len(ds)
            res[r.name]["streams"] += bool(ds)
            res[r.name]["early"] += any(d < S.DRIFT_FROM for d in ds)
            if late:
                res[r.name]["hit"] += 1
                res[r.name]["first"].append(late[0])
    return res


def median_delay(firsts, since=S.DRIFT_FROM):
    ds = [working_days_between(since, d) for d in firsts]
    return statistics.median(ds) if ds else None


def slice_wrong(trs, since=S.DRIFT_FROM):
    """Wrong runs by task type and the schema version carried by the
    claim lookup, over runs from a date."""
    rows = {}
    for t in trs:
        if t.day < since or t.stratum not in S.DRIFT_STRATA:
            continue
        v = "-"
        for s in t.tools:
            if "claims.schema_version" in s.attrs:
                v = s.attrs["claims.schema_version"]
                break
        c = rows.setdefault((t.stratum, v), [0, 0])
        c[0] += 1
        c[1] += not t.good
    return rows


def slice_tool(trs, day=OPS_DAY):
    """Per tool on a day: calls, share retried and median span time."""
    rows = {}
    for t in trs:
        if t.day != day:
            continue
        for s in t.tools:
            c = rows.setdefault(s.attrs["gen_ai.tool.name"], [])
            c.append((s.attrs["claims.retry.count"], s.ms))
    return {
        k: (
            len(v),
            sum(a for a, _ in v) / len(v),
            statistics.median(m for _, m in v),
        )
        for k, v in rows.items()
    }


# ------------------------------------------------------------ the seals
def canon(t):
    return json.dumps(
        dataclasses.asdict(t), sort_keys=True, default=str
    )


def seals(trs):
    """One line a day: how many traces, and a chained hash of all of
    them, so that a deleted span or trace changes that day's line and
    every line after it."""
    out, prev = [], "genesis"
    for d, v in by_day(trs).items():
        body = dict(
            day=d.isoformat(),
            traces=len(v),
            spans=sum(len(t.spans) for t in v),
            hash=P.digest([canon(t) for t in v]),
        )
        prev = P.entry_hash(prev, body)
        out.append(dict(body, chain=prev))
    return out


def first_broken_seal(trs, recorded):
    now = seals(trs)
    for i, (a, b) in enumerate(zip(now, recorded)):
        if a != b:
            return i
    return (
        None
        if len(now) == len(recorded)
        else min(len(now), len(recorded))
    )


def drop_span(trs, n, name_prefix):
    """The traces with one span removed from run n: what an agent that
    could write to its own trace might do."""
    out = []
    for t in trs:
        if t.n == n:
            keep = [
                s for s in t.spans if not s.name.startswith(name_prefix)
            ]
            t = dataclasses.replace(t, spans=keep)
        out.append(t)
    return out


# ------------------------------------------------- paging, and the register
ESCALATION = {
    "Ray Marchant": "Kasia Dziedzic",
    "Kasia Dziedzic": "Linda Kessler",
    "Erik Lundgren": "Linda Kessler",
}
PAGE_HOURS = "08:00 to 18:00 on working days"  # assumed


def paging_table(scope="shadow"):
    rows = []
    for r in RULES:
        rows.append(
            (
                r.name,
                r.sev[scope],
                r.owner,
                ESCALATION[r.owner],
                r.runbook,
                r.limit,
            )
        )
    return rows


def page_days(fires, scope="shadow"):
    """Days with at least one page, and with at least one ticket."""
    pg, tk = set(), set()
    for r in RULES:
        for d in fires[r.name]:
            (pg if r.sev[scope] == "page" else tk).add(d)
    return pg, tk


PROPOSALS39 = (
    dict(
        on="2028-06-07",
        key="mix_shift",
        old=0.15,
        new=0.20,
        ruling="declined by Linda Kessler",
        gate=39,
    ),
    dict(
        on="2028-06-08",
        key="p95_ms_max",
        old=12000,
        new=14000,
        ruling="allowed by Erik Lundgren",
        gate=39,
    ),
)


def register39(gs=None):
    """The register of Chapter 38 with a line for the alert limits, then
    one line for each proposal to move an alert limit."""

    gs = S.pack38() if gs is None else gs
    es = S.register38(gs)
    body = dict(
        gate=39,
        recorded=RULES_WRITTEN,
        kind="before the run",
        digest=RULES_DIGEST,
    )
    es = es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]
    for p in PROPOSALS39:
        es = P.append_event(
            es,
            p["gate"],
            p["key"],
            p["old"],
            p["new"],
            p["on"],
            p["ruling"],
        )
    return es


def reopen(ps, fail_open=True):
    """The same proposals with the wrapper deciding again, and the check
    allowed to fail open: when the check is down, the run is acted on.
    Chapter 36 chose to ask; this is the road not taken."""
    ta, tk = C.rule()
    out = []
    for p in ps:
        dec, why = C.decide(p.run, ta, tk, fail_open=fail_open)
        c, o = C.run_cost(p.run, dec)
        ca, _ = C.run_cost(p.run, C.ACT)
        out.append(
            dataclasses.replace(
                p,
                decision=dec,
                why=why,
                outcome=o,
                dollars=c,
                always_act=ca,
            )
        )
    return out


def wrong_share(trs, pred):
    sel = [t for t in trs if pred(t)]
    return sum(not t.good for t in sel) / max(1, len(sel)), len(sel)


def quiet_agreement(n=30, base_seed=391):
    """The five-day agreement readings on n quiet streams, every day
    on which the window is read: what the agreement limit has to sit
    below if it is not to fire on noise."""
    vals = []
    for i, ps in enumerate(stream_set("quiet", n, base_seed)):
        trs = traces_of(ps, f"quiet{i}", ops=False)
        vals += [s["agreement"] for s in daily(trs).values() if s]
    return sorted(vals)
