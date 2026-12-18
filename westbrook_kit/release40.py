"""Chapter 40: releasing a change to the claims-desk assistant's
pipeline. A release is a manifest (the gateway build, the model, the
prompt and the six alert limits with their digest), a register line
written before the apply, a lane the manifest has been through before
the next, a staged rollout read by the same rules under the same digest,
a rollback to the manifest that came before and a switch that does not
need a release. The estate (gateway, stores, network) is a declared
spec, planned against what is actually there.

Nothing here deploys anything or calls a model. Every manifest, build
name, model name, date, owner, share and rate is written in
configs/ch40.yaml. Earlier fixtures are read from their own modules and
are not edited.
"""

import dataclasses
import datetime as dt
import re

from . import agenteval35 as G
from . import calibrate36 as C
from . import gates37 as P
from . import shadow38 as S
from . import trace39 as T

SEED = 400
GATE = 40
LANES = ("dev", "staging", "shadow", "supervised")
R1_RECORDED = "2028-06-09"  # Friday: the digest of the new limits
R1_STAGING = "2028-06-09"
R1_SHADOW = "2028-06-12"  # Monday
R2_ALLOWED = "2028-06-13"  # Tuesday: the model proposal is ruled on
R2_RECORDED = "2028-06-14"  # Wednesday: the manifest, before the apply
R2_START = dt.date(2028, 6, 14)
STAGES = (("canary", 0.25, 5), ("half", 0.5, 5), ("all", 1.0, 5))
MIN_RUNS = 20  # runs in a canary reading before p95 is read
MIN_CALLS = 30  # tool calls before the retry share is read
CHAT_MULT = 1.20  # the candidate model's calls run this much longer
DEFECT_TOOL = "set_claim_status"  # where the candidate's defect is
DEFECT_P = 0.50  # share of those calls the candidate gets wrong
HISTORY_KEPT = 3  # manifests the gateway keeps for a rollback
STREAM_SEED = 471  # the traffic of the release weeks (assumed)
PROMPT_LABEL = "claims-prompt-v7"  # a label; the digest is of the text
OPERATING = ("check_down_writes", "p95_ms", "retry_share")


def u(*parts):
    return G.u(SEED, *parts)


# ---------------------------------------------------------- manifests
def _norm(x):
    if isinstance(x, dict):
        return {k: _norm(v) for k, v in sorted(x.items())}
    if isinstance(x, (list, tuple)):
        return [_norm(v) for v in x]
    if isinstance(x, float) and x == int(x):
        return int(x)
    return x


def mdigest(m):
    """The digest of a manifest in a canonical form: key order does
    not matter and 14000.0 is 14000."""
    return P.digest(_norm(m))


def manifest(build, model, limits=None, prompt=PROMPT_LABEL):
    lim = dict(T.RULE_LIMITS if limits is None else limits)
    return dict(
        build=build,
        model=model,
        prompt=P.digest(prompt),
        limits=lim,
        limits_digest=P.digest(P.canonical(lim)),
    )


M1 = manifest("gw-1.4.0", "claims-model-a@2028-02")
M2 = manifest(
    "gw-1.4.0",
    "claims-model-a@2028-02",
    dict(T.RULE_LIMITS, p95_ms_max=14000),
)
M3 = manifest(
    "gw-1.4.0",
    "claims-model-b@2028-06",
    dict(T.RULE_LIMITS, p95_ms_max=14000),
)
NAMES = {mdigest(M1): "M1", mdigest(M2): "M2", mdigest(M3): "M3"}


def changed(old, new):
    """The fields that differ, as dotted paths."""
    out = []
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        if isinstance(a, dict) and isinstance(b, dict):
            out += [f"{k}.{x}" for x in changed(a, b)]
        elif _norm(a) != _norm(b):
            out.append(k)
    return out


# who may allow a change to each field (assumed)
AUTHORITY = {
    "limits.p95_ms_max": "Erik Lundgren",
    "limits.retry_share": "Erik Lundgren",
    "limits.check_down_writes": "Linda Kessler",
    "limits.mix_shift": "Linda Kessler",
    "limits.agreement_min": "Linda Kessler",
    "limits.acted_wrong": "Linda Kessler",
    "limits.hold_days": "Linda Kessler",
    "model": "Linda Kessler",
    "build": "Erik Lundgren",
    "prompt": "Linda Kessler",
}
DERIVED = ("limits_digest",)

# ------------------------------------------------------------- estate
DESIRED = {
    "gateway.replicas": 2,
    "gateway.image": "gw-1.4.0",
    "gateway.egress": ("claims-api", "model-endpoint"),
    "gateway.agent_handle_on_traces": False,
    "trace_store.writers": ("gateway",),
    "trace_store.retention_days": 400,
    "trace_store.delete_allowed": False,
    "seal_store.writers": ("sealer",),
    "seal_store.account": "separate",
    "register_store.append_only": True,
    "switch.store": "config service",
    "switch.read_per_run": True,
}
# what is actually there on Friday 9 June: two hand edits made on call
ACTUAL_9_JUNE = dict(
    DESIRED,
    **{
        "trace_store.retention_days": 30,
        "gateway.egress": (
            "claims-api",
            "debug-export",
            "model-endpoint",
        ),
    },
)


def plan(desired, actual):
    """What an apply would change: path, wanted, found."""
    out = []
    for k in sorted(set(desired) | set(actual)):
        a, b = desired.get(k), actual.get(k)
        if a != b:
            out.append((k, a, b))
    return out


def plan_digest(pl):
    return P.digest([[k, repr(a), repr(b)] for k, a, b in pl])


def apply(pl, approved, actual):
    """Apply a saved plan only if it is the plan that was approved."""
    if plan_digest(pl) != approved:
        return None
    out = dict(actual)
    for k, a, _ in pl:
        out[k] = a
    return out


# --------------------------------------------------------- the register
def release_line(es, on, kind, digest):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def ruled(es, field, old, new, who):
    """Is there a register line that allows this change, by this person,
    for this field?"""
    key = field.split(".")[-1]
    want = f"proposal: {key} {old} to {new}, allowed by {who}"
    return any(e["kind"] == want for e in es)


def register40_base():
    """Chapter 39's register, then Linda Kessler's allowance of the model
    change (it is a line, whatever the ruling)."""
    return T.register39()


# ---------------------------------------------------------- the estate
@dataclasses.dataclass
class Estate:
    """What is running where, as the release record says and as it is.
    running is what the lane really runs; recorded is the digest the
    record holds; store keeps the manifests that a rollback needs."""

    running: dict
    recorded: dict
    history: dict
    store: dict
    staged: set
    switch: str
    infra: dict
    keep: int = HISTORY_KEPT


def estate0(infra=None):
    """Friday 9 June 2028: dev, staging and shadow run M1."""
    d = mdigest(M1)
    return Estate(
        running={ln: M1 for ln in ("dev", "staging", "shadow")},
        recorded={ln: d for ln in ("dev", "staging", "shadow")},
        history={ln: [d] for ln in ("dev", "staging", "shadow")},
        store={d: M1},
        staged={d},
        switch="normal",
        infra=dict(ACTUAL_9_JUNE if infra is None else infra),
    )


def quiet_edit(est, lane, key, value):
    """A limit changed by hand on the gateway: the running manifest
    moves and the record does not."""
    m = dict(est.running[lane])
    m["limits"] = dict(m["limits"], **{key: value})
    return dataclasses.replace(
        est, running=dict(est.running, **{lane: m})
    )


def unrecorded(est, lane):
    return mdigest(est.running[lane]) != est.recorded[lane]


# ---------------------------------------------------- the release gate
def release_rows(est, old, new, es, on, proposer, approver, lane):
    """The checks that stand between a manifest and a lane. Each row is
    (name, ok, detail)."""
    od, nd = mdigest(old), mdigest(new)
    rows = []
    run = est.running[lane]
    rows.append(
        (
            "lane runs the manifest this release starts from",
            mdigest(run) == od and est.recorded[lane] == od,
            f"running {NAMES.get(mdigest(run), mdigest(run))}, "
            f"recorded {NAMES.get(est.recorded[lane], est.recorded[lane])}",
        )
    )
    fields = [f for f in changed(old, new) if f not in DERIVED]
    miss = []
    for f in fields:
        a, b = old, new
        for part in f.split("."):
            a, b = a[part], b[part]
        if not ruled(es, f, a, b, AUTHORITY[f]):
            miss.append(f)
    rows.append(
        (
            "every changed field has an allowance in the register",
            not miss,
            ", ".join(fields) + (f"; missing {miss}" if miss else ""),
        )
    )
    rec = [
        e
        for e in es
        if e["gate"] == GATE
        and e["kind"].startswith("release")
        and e["digest"] == nd
        and e["recorded"] <= on
    ]
    rows.append(
        (
            "new manifest's digest recorded before the apply",
            bool(rec),
            nd if rec else f"{nd} not in the register",
        )
    )
    rows.append(
        (
            "two people, neither of them internal audit",
            proposer != approver
            and P.AUDITOR not in (proposer, approver),
            f"{proposer} proposes, {approver} approves",
        )
    )
    pl = plan(DESIRED, est.infra)
    rows.append(
        (
            "plan for the estate is empty",
            not pl,
            "no change" if not pl else f"{len(pl)} differences",
        )
    )
    rows.append(
        (
            "previous manifest kept for a rollback",
            od in est.store and est.keep >= 2,
            f"{est.keep} kept" if od in est.store else "not kept",
        )
    )
    rows.append(
        (
            "model pinned to a dated version, not an alias",
            pinned(new["model"]),
            new["model"],
        )
    )
    rows.append(
        (
            "switch at normal",
            est.switch == "normal",
            est.switch,
        )
    )
    rows.append(
        (
            "manifest has passed the lane before",
            lane == "staging" or nd in est.staged,
            "staging passed" if nd in est.staged else "not staged",
        )
    )
    return rows


def pinned(model):
    """A model named by a dated version, which does not move under a
    release, and not by an alias, which does."""
    return bool(re.search(r"@\d{4}-\d{2}$", model))


def passes(rows):
    return all(ok for _, ok, _ in rows)


def promote(est, new, lane):
    """Put a manifest in a lane, record it and keep the one it replaces."""
    nd = mdigest(new)
    h = (est.history[lane] + [nd])[-est.keep :]
    return dataclasses.replace(
        est,
        running=dict(est.running, **{lane: new}),
        recorded=dict(est.recorded, **{lane: nd}),
        history=dict(est.history, **{lane: h}),
        store=dict(est.store, **{nd: new}),
        staged=est.staged | ({nd} if lane == "staging" else set()),
    )


def rollback(est, lane):
    """Back to the manifest before this one, if it is still kept."""
    h = est.history[lane]
    if len(h) < 2 or h[-2] not in est.store:
        return None
    prev = est.store[h[-2]]
    return dataclasses.replace(
        est,
        running=dict(est.running, **{lane: prev}),
        recorded=dict(est.recorded, **{lane: h[-2]}),
        history=dict(est.history, **{lane: h[:-1]}),
    )


# ------------------------------------------------- traffic of the release
def release_days(n, start=R2_START):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def candidate(t, chat_mult=CHAT_MULT, defect_p=DEFECT_P):
    """The same run under the candidate model: its calls to the model
    take longer, and some calls of one tool come back needing a retry.
    Assumed, not measured."""
    spans, clock, k = [], 0, 0
    for s in t.spans[1:]:
        ms, at = s.ms, dict(s.attrs)
        if s.name.startswith("chat"):
            ms = int(ms * chat_mult)
        elif s.name.startswith("execute_tool"):
            tool = at["gen_ai.tool.name"]
            if (
                tool == DEFECT_TOOL
                and not at["claims.retry.count"]
                and u(t.n, k, "defect") < defect_p
            ):
                at["claims.retry.count"] = 1
                ms += int(400 + 500 * u(t.n, k, "wait"))
            k += 1
        spans.append(
            dataclasses.replace(s, start_ms=clock, ms=ms, attrs=at)
        )
        clock += ms
    root = dataclasses.replace(
        t.spans[0],
        ms=clock,
        attrs=dict(t.spans[0].attrs, **{"claims.release": "M3"}),
    )
    return dataclasses.replace(t, spans=[root] + spans)


def baseline(t):
    root = dataclasses.replace(
        t.spans[0],
        attrs=dict(t.spans[0].attrs, **{"claims.release": "M2"}),
    )
    return dataclasses.replace(t, spans=[root] + t.spans[1:])


def redate(trs, days):
    order = sorted({t.day for t in trs})
    to = dict(zip(order, days))
    return [dataclasses.replace(t, day=to[t.day]) for t in trs]


def release_stream(
    seed=STREAM_SEED, defect_p=DEFECT_P, chat_mult=CHAT_MULT
):
    """Twenty working days of quiet traffic from 14 June, as the control
    (M2) and as the candidate (M3) would have run it."""
    ps = S.stream(flip=0.0, shift=False, seed=seed)
    trs = T.traces_of(ps, f"rel{seed}", ops=False)
    base = redate(trs, release_days(20))
    cand = [candidate(t, chat_mult, defect_p) for t in base]
    return [baseline(t) for t in base], cand


def arm(t, share):
    """Which arm a run is in: fixed by the run, so that a run stays in
    its arm as the share grows."""
    return u(t.n, "arm") < share


def calls(trs):
    return sum(len(t.tools) for t in trs)


def read_canary(cohort, limits):
    """The operating rules read on the canary cohort, under the limits
    of the manifest. The rules on mix, agreement and acted-and-wrong are
    not read here: a cohort this small cannot carry them."""
    runs, n_calls = len(cohort), calls(cohort)
    sig = T.window_signals(cohort) if cohort else None
    fires = []
    if sig:
        if sig["check_down_writes"] > limits["check_down_writes"]:
            fires.append("write, check down")
        if runs >= MIN_RUNS and sig["p95_ms"] > limits["p95_ms_max"]:
            fires.append("slow runs")
        if (
            n_calls >= MIN_CALLS
            and sig["retry_share"] > limits["retry_share"]
        ):
            fires.append("tool retries")
    return dict(runs=runs, calls=n_calls, sig=sig, fires=fires)


def canary(base, cand, limits, stages=STAGES):
    """Walk the release one working day at a time. Within a stage the
    canary cohort grows from the stage's first day; a stage ends after
    its days, and the release halts the first day a rule fires."""
    days = sorted({t.day for t in base})
    rows, i = [], 0
    for name, share, span in stages:
        cohort, control = [], []
        for d in days[i : i + span]:
            for b, c in zip(base, cand):
                if b.day != d:
                    continue
                (cohort if arm(b, share) else control).append(
                    c if arm(b, share) else b
                )
            r = read_canary(cohort, limits)
            r.update(
                day=d,
                stage=name,
                share=share,
                control=T.window_signals(control) if control else None,
            )
            rows.append(r)
            if r["fires"]:
                return rows, ("halt", d, r["fires"], name)
        i += span
    return rows, ("complete", rows[-1]["day"], [], stages[-1][0])


def exposed(rows, base):
    """Runs that went to the candidate before the release halted, and
    runs a switch of every run on the first day would have sent."""
    n = rows[-1]["runs"]
    first = rows[0]["day"]
    return n, sum(1 for t in base if t.day <= rows[-1]["day"])


def canary_study(n=30, base_seed=481, defect_p=DEFECT_P, limits=None):
    """The canary over n quiet streams of the release weeks. Returns, per
    stream, the outcome."""
    lim = limits or M3["limits"]
    out = []
    for i in range(n):
        b, c = release_stream(base_seed + i, defect_p)
        _, res = canary(b, c, lim)
        out.append(res)
    return out


def canary_window_study(n=30, base_seed=481, share=0.25):
    """The quality rules read on a canary cohort of five days: how often
    they would fire on a stream where nothing is wrong."""
    over_wrong = over_agree = total = 0
    acted = []
    for i in range(n):
        b, _ = release_stream(base_seed + i, 0.0)
        days = sorted({t.day for t in b})
        for k in range(WIN - 1, len(days)):
            w = [
                t
                for t in b
                if days[k - WIN + 1] <= t.day <= days[k]
                and arm(t, share)
            ]
            sig = T.window_signals(w)
            total += 1
            over_wrong += (
                sig["acted_wrong"] > M3["limits"]["acted_wrong"]
            )
            over_agree += (
                sig["agreement"] < M3["limits"]["agreement_min"]
            )
            acted.append(sum(t.decision == C.ACT for t in w))
    acted.sort()
    return dict(
        total=total,
        over_wrong=over_wrong,
        over_agree=over_agree,
        acted_median=acted[len(acted) // 2],
    )


WIN = T.WINDOW

# ---------------------------------------------------------- the switch
HOLD_BY = (
    "Erik Lundgren",
    "Ray Marchant",
    "Kasia Dziedzic",
    "Linda Kessler",
    "Carmen Figueroa",
)
TELL = ("Chidi Abara", "Linda Kessler")


def may_flip(who, to, concur=None):
    """Anyone in the list may hold every run; putting the agent back to
    normal is Linda Kessler's, or Erik Lundgren's with Kasia Dziedzic or
    Linda Kessler named as concurring."""
    if to == "hold_all":
        return who in HOLD_BY
    if who == "Linda Kessler":
        return True
    return who == "Erik Lundgren" and concur in (
        "Kasia Dziedzic",
        "Linda Kessler",
    )


def flip(log, on, who, to, reason, concur=None):
    """One line in the switch log, chained. None if the person may not."""
    if not may_flip(who, to, concur):
        return None
    body = dict(
        on=on, who=who, to=to, reason=reason, concur=concur or ""
    )
    prev = log[-1]["chain"] if log else "genesis"
    return log + [dict(body, chain=P.entry_hash(prev, body))]


def start_minute(t):
    return T.DAY_START_MIN + ((t.n - 1) % S.PER_DAY) * T.GAP_MIN


def held(trs, day_from, minute, day_to=None):
    """The traces with every run from a day and a minute held for a
    person: what the wrapper does when the switch reads hold_all."""
    out = []
    for t in trs:
        after = t.day > day_from or (
            t.day == day_from and start_minute(t) >= minute
        )
        if after and (day_to is None or t.day <= day_to):
            r = dataclasses.replace(
                t.spans[0],
                attrs=dict(
                    t.spans[0].attrs,
                    **{
                        "claims.decision": C.ASK,
                        "claims.switch": "hold_all",
                    },
                ),
            )
            t = dataclasses.replace(
                t, spans=[r] + t.spans[1:], decision=C.ASK
            )
        out.append(t)
    return out


def switch_effect(trs, day_from, minute, day_to):
    """Runs the agent would have acted on from that minute to the end of
    day_to, and how many of those the review found wrong."""
    a = w = 0
    for t in trs:
        if t.decision != C.ACT or t.day > day_to:
            continue
        if t.day > day_from or (
            t.day == day_from and start_minute(t) >= minute
        ):
            a += 1
            w += not t.good
    return a, w


# ------------------------------------------------------ the register
def register40():
    """Chapter 39's twelve lines, then the lines of releases R-1 and
    R-2 up to the rollback. Returns the register and the days used."""
    es = T.register39()
    es = release_line(
        es,
        R1_RECORDED,
        "release R-1: manifest M2, alert limits digest "
        f"{M2['limits_digest']}, recorded before the apply",
        mdigest(M2),
    )
    es = release_line(
        es,
        R1_SHADOW,
        "release R-1: M2 running in shadow, replay moved no firing day on the shadow weeks",
        mdigest(M2),
    )
    es = P.append_event(
        es,
        GATE,
        "model",
        M2["model"],
        M3["model"],
        R2_ALLOWED,
        "allowed by Linda Kessler",
    )
    es = release_line(
        es,
        R2_RECORDED,
        "release R-2: manifest M3, model "
        f"{M3['model']}, recorded before the apply",
        mdigest(M3),
    )
    return es


def close_r2(es, halt_day, rule):
    es = release_line(
        es,
        halt_day.isoformat(),
        f"release R-2: halted in canary on {rule}",
        mdigest(M3),
    )
    return release_line(
        es,
        halt_day.isoformat(),
        "release R-2: rolled back, shadow runs M2 again",
        mdigest(M2),
    )
