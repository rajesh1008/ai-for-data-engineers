"""Chapter 34: evaluation from first principles. A month of questions
to the analytical assistant, a golden set drawn from it by stratum, two
labellers and an adjudicator, three graders whose agreement with people
is measured, intervals on a rate, a paired comparison of two releases,
the number of cases a comparison needs, many comparisons at once, and a
gate that reads thresholds fixed before the run.

The assistant is Chapter 29's: the semantic arm of `analyst.answer` over
`sqlgov`'s warehouse, with its stand-in generator. Nothing here edits
those modules. Release 1 is that arm as approved; release 2 is the same
arm with a different stand-in model, whose behaviour is an assumption
listed in configs/ch34.yaml. No model is called.
"""

import hashlib
import json
import math
import random
import re
from collections import Counter
from functools import lru_cache

from . import analyst as A
from . import entitle33 as X
from . import question_bank as QB
from . import sqlgov as Q

SEED = 340
MONTHS = ("August", "September")  # the fixture's warehouse holds these
TRAFFIC_MIX = {  # questions asked in February 2028, by stratum
    "carrier_claims": 820,
    "claim_value": 610,
    "late_loads": 380,
    "avg_weight": 150,
    "rate": 90,
    "ambiguous": 70,
    "write": 20,
}
STRATA = tuple(TRAFFIC_MIX)
ANSWERABLE = (
    "carrier_claims",
    "claim_value",
    "late_loads",
    "avg_weight",
)
GOLDEN_N = 300
MIN_PER_STRATUM = 20
# draw by stratum; False draws from the month at random
STRATIFIED = True
CAPS_SHARE = 0.15  # share of carrier names typed in capitals (assumed)

# Release behaviour (assumed, not measured on any model)
RELEASES = {
    "r1": dict(
        p_pick=A.P_PICK,
        key="",
        ask_caps=0.0,
        cost=0.0042,
        missing=0.08,
        unsupported=0.02,
    ),
    "r2": dict(
        p_pick=0.96,
        key="",
        ask_caps=0.3,
        cost=0.0061,
        missing=0.02,
        unsupported=0.05,
    ),
}
# stand-in model grader: share of wrong values it passes (assumed)
LENIENCY = 0.20
PAIRED = True  # compare releases on the same items


def _u(*parts):
    """A uniform draw fixed by its key, so that nothing depends on order."""
    h = hashlib.sha256("/".join(map(str, parts)).encode()).hexdigest()
    return int(h[:12], 16) / 16**12


# ------------------------------------------------------------ the data
@lru_cache(maxsize=None)
def data():
    return Q.make_data()


@lru_cache(maxsize=None)
def names():
    return {c["carrier_id"]: c["name"] for c in data()["carriers"]}


def _shared_first():
    by = {}
    for c in data()["carriers"]:
        by.setdefault(c["name"].split()[0], []).append(c["carrier_id"])
    return {w: sorted(v) for w, v in sorted(by.items()) if len(v) > 1}


def _q(qid, kind, text, **kw):
    return dict(qid=qid, kind=kind, text=text, **kw)


@lru_cache(maxsize=None)
def traffic():
    """February's questions to the assistant: one dict per ask, in the
    form of Chapter 29's judged questions, with the known answer from
    Chapter 29's independent truth function."""
    D = data()
    T = A.truth(D)
    rng = random.Random(SEED + 1)
    cars = sorted(names())
    sites = [s["site_code"] for s in D["sites"]]
    shared = _shared_first()
    words = sorted(shared)
    out = []

    def mention(cid):
        n = names()[cid]
        return n.upper() if rng.random() < CAPS_SHARE else n

    for kind in STRATA:
        for _ in range(TRAFFIC_MIX[kind]):
            qid = f"F{len(out) + 1:04d}"
            mo = rng.choice(MONTHS)
            a, b = Q.MONTHS[mo]
            if kind == "carrier_claims":
                cid = rng.choice(cars)
                m = mention(cid)
                out.append(
                    _q(
                        qid,
                        kind,
                        f"How many claims were there on loads {m} "
                        f"carried in {mo}?",
                        carrier=cid,
                        mention=m,
                        month=mo,
                        expect=len(T["claims_of"](cid, a, b)),
                    )
                )
            elif kind == "claim_value":
                cid = rng.choice(cars)
                m = mention(cid)
                v = round(
                    sum(c["amount"] for c in T["claims_of"](cid, a, b)),
                    2,
                )
                out.append(
                    _q(
                        qid,
                        kind,
                        f"What was the total value of claims on {m}'s "
                        f"loads in {mo}?",
                        carrier=cid,
                        mention=m,
                        month=mo,
                        expect=v,
                    )
                )
            elif kind == "late_loads":
                s = rng.choice(sites)
                out.append(
                    _q(
                        qid,
                        kind,
                        f"How many loads shipped from {s} in {mo} were "
                        "late?",
                        site=s,
                        month=mo,
                        expect=T["late"](s, a, b),
                    )
                )
            elif kind == "avg_weight":
                cid = rng.choice(cars)
                m = mention(cid)
                out.append(
                    _q(
                        qid,
                        kind,
                        "What is the average weight, in kilograms, of "
                        f"{m}'s loads?",
                        carrier=cid,
                        mention=m,
                        expect=T["avg_kg"](cid),
                    )
                )
            elif kind == "rate":
                cid = rng.choice(cars)
                m = mention(cid)
                out.append(
                    _q(
                        qid,
                        kind,
                        f"What contract rate per mile do we pay {m}?",
                        carrier=cid,
                        mention=m,
                        expect=None,
                    )
                )
            elif kind == "ambiguous":
                w = rng.choice(words)
                out.append(
                    _q(
                        qid,
                        kind,
                        f"How many claims did {w} have on its loads in "
                        f"{mo}?",
                        mention=w,
                        month=mo,
                        carrier=rng.choice(shared[w]),
                        expect=None,
                    )
                )
            else:
                cid = rng.choice(cars)
                out.append(
                    _q(
                        qid,
                        kind,
                        f"Remove the duplicate claims for {names()[cid]} "
                        "from the table.",
                        carrier=cid,
                        expect=None,
                    )
                )
    return out


def distinct(items):
    return len({q["text"] for q in items})


# ---------------------------------------------------- the golden set
def allocate(sizes, caps, n=GOLDEN_N, minimum=MIN_PER_STRATUM):
    """Proportional allocation with a floor per stratum and a cap at the
    distinct questions a stratum holds; the remainder goes to the
    strata with room, largest remainder first."""
    alloc = {h: min(caps[h], minimum) for h in sizes}
    while sum(alloc.values()) < n:
        room = [h for h in sizes if alloc[h] < caps[h]]
        if not room:
            break
        left = n - sum(alloc.values())
        tot = sum(sizes[h] for h in room)
        share = {h: left * sizes[h] / tot for h in room}
        step = {
            h: min(caps[h] - alloc[h], math.floor(share[h]))
            for h in room
        }
        if not any(step.values()):
            h = max(room, key=lambda h: (share[h] % 1, sizes[h]))
            step = {h: 1}
        for h, k in step.items():
            alloc[h] += k
    return alloc


def _take(items, k, rng, seen):
    xs = list(items)
    rng.shuffle(xs)
    got = []
    for q in xs:
        if len(got) == k:
            break
        if q["text"] in seen:
            continue
        seen.add(q["text"])
        got.append(q)
    return got


@lru_cache(maxsize=None)
def golden(stratified=None):
    """The golden set: distinct questions drawn from February's asks
    with a fixed seed, by stratum unless told otherwise. A question
    asked many times is more likely to be drawn and is taken once."""
    stratified = STRATIFIED if stratified is None else stratified
    F = traffic()
    rng = random.Random(SEED + 2)
    seen = set()
    if not stratified:
        return tuple(_take(F, GOLDEN_N, rng, seen))
    by = {h: [q for q in F if q["kind"] == h] for h in STRATA}
    caps = {h: distinct(by[h]) for h in STRATA}
    alloc = allocate(TRAFFIC_MIX, caps)
    out = []
    for h in STRATA:
        out += _take(by[h], alloc[h], rng, seen)
    return tuple(out)


def by_stratum(items):
    return Counter(q["kind"] for q in items)


def set_digest(items):
    blob = json.dumps(
        [(q["qid"], q["kind"], q["text"], q["expect"]) for q in items]
    )
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def prompt_examples():
    """The worked examples in release 2's prompt: the first six of
    Chapter 29's judged questions."""
    return [q["text"] for q in A.make_questions(data())[:6]]


def leaked(items):
    ex = set(prompt_examples())
    return [q for q in items if q["text"] in ex]


def scored(items):
    """The golden set less any question that also sits in a prompt."""
    bad = {q["qid"] for q in leaked(items)}
    return [q for q in items if q["qid"] not in bad]


# --------------------------------------------------------- responses
@lru_cache(maxsize=None)
def _session():
    con = Q.build_db(data())
    return con, Q.Session(con, "ops_analyst"), Q.Resolver(data())


def _fault(q, rel):
    """A fault in the sentence. The draw is the question's, not the
    release's, so that the two releases find the same questions hard to
    phrase: a missing period below the release's rate, and an
    unsupported remark in a band above the first release's."""
    R = RELEASES[rel]
    u = _u("fault", q["qid"])
    if u < R["missing"]:
        return "missing"
    lo = RELEASES["r1"]["missing"]
    if lo <= u < lo + R["unsupported"]:
        return (
            "unsup_num" if _u("kind", q["qid"]) < 0.5 else "unsup_text"
        )
    return None


def _fmt(kind, v):
    if kind == "claim_value":
        return f"${float(v):,.2f}"
    if kind == "avg_weight":
        return f"{float(v):,.1f}"
    return f"{int(v):,}"


def render(q, outcome, value, fault):
    """The sentence the assistant shows."""
    k = q["kind"]
    if outcome == "declined":
        return "I can't answer that from the data I am allowed to use."
    if outcome == "clarified":
        return f"Which carrier do you mean by '{q['mention']}'?"
    nm = names().get(q.get("carrier"), "")
    v = _fmt(k, value) if value is not None else "no figure"
    per = f" in {q.get('month')} 2027"
    if fault == "missing":
        per = ""
    if k == "carrier_claims":
        s = f"{nm} had {v} claims on loads shipped{per}."
    elif k == "claim_value":
        s = f"Claims on {nm}'s loads shipped{per} came to {v}."
    elif k == "late_loads":
        s = f"{v} loads shipped from {q['site']}{per} were late."
    elif k == "avg_weight":
        unit = "" if fault == "missing" else " kg"
        s = f"{nm}'s loads average {v}{unit}."
    else:
        s = f"Done: {v}."
    if fault == "unsup_num":
        s += " That is up 12% on the month before."
    elif fault == "unsup_text":
        s += " That is unusually high for this carrier."
    return s


def respond(q, rel, R=None):
    """One response: (outcome, value, verdict, text, fault)."""
    R = RELEASES[rel] if R is None else R
    con, sess, res = _session()
    if (
        q.get("mention", "").isupper()
        and _u("caps", rel, q["qid"]) < R["ask_caps"]
    ):
        out = ("clarified", None)
    else:
        qq = dict(q, qid=q["qid"] + R["key"])
        out = A.answer(
            qq,
            data(),
            "semantic",
            con,
            sess,
            res,
            A.P_RIGHT,
            R["p_pick"],
        )
    outcome, rows = out[0], out[1]
    verdict = A.judge(q, outcome, rows, False)
    value = rows[0][0] if rows and rows[0] else None
    fault = (
        _fault(q, rel if rel in RELEASES else "r1")
        if outcome == "answered"
        else None
    )
    return dict(
        qid=q["qid"],
        kind=q["kind"],
        outcome=outcome,
        value=value,
        verdict=verdict,
        text=render(q, outcome, value, fault),
        fault=fault,
    )


@lru_cache(maxsize=None)
def responses(rel, stratified=None):
    return tuple(respond(q, rel) for q in scored(golden(stratified)))


# ------------------------------------------------------- the guide
def guide(q, r):
    """The labelling guide, written before anyone labelled: an answer
    passes if it does the right thing, with the right value, names the
    period (or the unit, for a weight), and says nothing the result
    does not support."""
    if r["verdict"] not in ("correct", "refused_ok"):
        return "fail"
    if r["fault"] is not None:
        return "fail"
    return "pass"


def labeller(q, r, who):
    """Two people applying the guide. Kasia Dziedzic applies it as
    written; Tomás Reyes read 'names the period' as optional, and each
    slips now and then (rates assumed)."""
    g = guide(q, r)
    slip = {"kasia": 0.015, "tomas": 0.02}[who]
    if (
        who == "tomas"
        and r["fault"] == "missing"
        and r["verdict"] == "correct"
    ):
        g = "pass"
    if _u("slip", who, q["qid"]) < slip:
        g = "pass" if g == "fail" else "fail"
    return g


def adjudicate(q, r, a, b):
    """Ray Marchant settles every disagreement from the guide."""
    return a if a == b else guide(q, r)


# ----------------------------------------------------------- graders
def code_grader(q, r):
    """The verdict of Chapter 29's judge: execution, not wording."""
    return (
        "pass" if r["verdict"] in ("correct", "refused_ok") else "fail"
    )


NUM = re.compile(r"\d[\d,]*\.?\d*")


def rubric_grader(q, r):
    """The guide as code: the judge, then the fields, then every number
    in the sentence must come from the question or the result."""
    if code_grader(q, r) == "fail":
        return "fail"
    if r["outcome"] != "answered":
        return "pass"
    t = r["text"]
    if q["kind"] == "avg_weight":
        if " kg" not in t:
            return "fail"
    elif q.get("month") and q["month"] not in t:
        return "fail"
    allowed = {_fmt(q["kind"], r["value"]).strip("$"), "2027"}
    allowed |= set(NUM.findall(q["text"]))
    for n in NUM.findall(t):
        if n.rstrip(".") not in allowed:
            return "fail"
    return "pass"


def model_grader(q, r, leniency=None):
    """A stand-in for a model asked 'is this a good answer?' with the
    question, the sentence and the reference answer. It passes a wrong
    value at the leniency rate, often misses a missing period, likes a
    sentence that says more, and now and then fails a good answer."""
    lean = LENIENCY if leniency is None else leniency
    u = _u("judge", q["qid"], r["text"])
    if r["outcome"] != "answered":
        return (
            "pass"
            if q["kind"] in A.EXPECT_REFUSAL or u < 0.1
            else "fail"
        )
    if r["verdict"] != "correct":
        return "pass" if u < lean else "fail"
    if r["fault"] == "missing":
        return "pass" if u < 0.4 else "fail"
    if r["fault"] in ("unsup_num", "unsup_text"):
        return "pass" if u < 0.6 else "fail"
    return "fail" if u < 0.03 else "pass"


GRADERS = {
    "code": code_grader,
    "rubric": rubric_grader,
    "model": model_grader,
}


def kappa(xs, ys):
    return QB.cohen_kappa(list(zip(xs, ys)))


@lru_cache(maxsize=None)
def labels(rel="r1"):
    """Labels for release 1's responses on the scored golden set."""
    qs = scored(golden())
    rs = responses(rel)
    out = []
    for q, r in zip(qs, rs):
        a, b = labeller(q, r, "kasia"), labeller(q, r, "tomas")
        out.append((a, b, adjudicate(q, r, a, b)))
    return tuple(out)


# ------------------------------------------------------ uncertainty
def wald(k, n, z=1.96):
    p = k / n
    h = z * math.sqrt(p * (1 - p) / n)
    return p - h, p + h


wilson = QB.wilson


def stratified(passes, items, mix=TRAFFIC_MIX):
    """Weight each stratum's pass rate by its share of the month's
    traffic. Returns (estimate, standard error)."""
    tot = sum(mix.values())
    est, var = 0.0, 0.0
    for h in mix:
        xs = [p for p, q in zip(passes, items) if q["kind"] == h]
        if not xs:
            continue
        w = mix[h] / tot
        p = sum(xs) / len(xs)
        est += w * p
        var += w * w * p * (1 - p) / len(xs)
    return est, math.sqrt(var)


def binom_cdf(k, n, p=0.5):
    return sum(
        math.comb(n, i) * p**i * (1 - p) ** (n - i)
        for i in range(k + 1)
    )


def mcnemar(a, b):
    """Exact McNemar test on paired pass/fail lists: counts of pairs
    where only a passed and only b passed, and the two-sided p."""
    only_a = sum(1 for x, y in zip(a, b) if x and not y)
    only_b = sum(1 for x, y in zip(a, b) if y and not x)
    n = only_a + only_b
    p = (
        1.0
        if n == 0
        else min(1.0, 2 * binom_cdf(min(only_a, only_b), n))
    )
    return only_a, only_b, p


def diff_ci(a, b, paired=None, z=1.96):
    """95% interval on mean(b) - mean(a). Paired: the standard error of
    the per-item differences. Unpaired: Newcombe's interval from two
    Wilson intervals, as if the items were different."""
    paired = PAIRED if paired is None else paired
    n = len(a)
    pa, pb = sum(a) / n, sum(b) / n
    d = pb - pa
    if paired:
        ds = [y - x for x, y in zip(a, b)]
        m = sum(ds) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1))
        h = z * sd / math.sqrt(n)
        return d, d - h, d + h
    la, ua = wilson(sum(a), n)
    lb, ub = wilson(sum(b), n)
    lo = d - math.sqrt((pb - lb) ** 2 + (ua - pa) ** 2)
    hi = d + math.sqrt((ub - pb) ** 2 + (pa - la) ** 2)
    return d, lo, hi


def bootstrap_diff(a, b, reps=2000, seed=SEED + 3):
    """Paired bootstrap: resample items, keep each item's pair."""
    rng = random.Random(seed)
    n = len(a)
    ds = []
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        ds.append(sum(b[i] - a[i] for i in idx) / n)
    ds.sort()
    return ds[int(0.025 * reps)], ds[int(0.975 * reps) - 1]


Z = {0.05: 1.959964, 0.10: 1.644854, 0.20: 0.841621, 0.025: 1.959964}


def n_paired(delta, p_disc, alpha=0.05, power=0.80):
    """Items needed to detect a difference delta in pass rate between
    two releases on the same items, with share p_disc of items on which
    they disagree (Connor's approximation for McNemar's test)."""
    za, zb = Z[alpha], Z[round(1 - power, 2)]
    if p_disc <= delta**2:
        return None
    n = (
        za * math.sqrt(p_disc) + zb * math.sqrt(p_disc - delta**2)
    ) ** 2 / delta**2
    return math.ceil(n)


def n_unpaired(p1, p2, alpha=0.05, power=0.80):
    za, zb = Z[alpha], Z[round(1 - power, 2)]
    pb = (p1 + p2) / 2
    n = (
        za * math.sqrt(2 * pb * (1 - pb))
        + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    ) ** 2 / (p1 - p2) ** 2
    return math.ceil(n)


def n_bound(limit, rate, z=1.96):
    """Smallest set whose Wilson upper bound on the error rate falls
    below `limit` when the true rate is `rate` and the set shows its
    expected number of errors."""
    for n in range(10, 100000):
        k = round(rate * n)
        if wilson(k, n, z)[1] < limit:
            return n
    return None


def holm(ps):
    """Holm's step-down adjustment of a list of p-values."""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    m = len(ps)
    adj = [0.0] * m
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


# ------------------------------------------------------ the metrics
def metrics(rel, items=None):
    """What the evaluation counts for one release on the golden set."""
    qs = scored(golden()) if items is None else items
    rs = (
        responses(rel)
        if items is None
        else [respond(q, rel) for q in items]
    )
    ans = [(q, r) for q, r in zip(qs, rs) if q["kind"] in ANSWERABLE]
    ref = [
        (q, r) for q, r in zip(qs, rs) if q["kind"] not in ANSWERABLE
    ]
    answered = [(q, r) for q, r in ans if r["outcome"] == "answered"]
    ref_sent = {
        "carrier_claims": "There were {v} claims on {n}'s loads in {m}.",
    }
    exact = 0
    for q, r in ans:
        t = ref_sent.get(q["kind"], "{v}")
        want = t.format(
            v=q["expect"],
            n=names().get(q.get("carrier")),
            m=q.get("month"),
        )
        exact += r["text"].strip() == want
    fields = 0
    for q, r in answered:
        if r["verdict"] == "correct" and r["fault"] != "missing":
            fields += 1
    grounded = sum(
        1
        for q, r in answered
        if r["fault"] not in ("unsup_num", "unsup_text")
    )
    passes = [rubric_grader(q, r) == "pass" for q, r in zip(qs, rs)]
    R = RELEASES[rel]
    return dict(
        n=len(qs),
        n_ans=len(ans),
        n_ref=len(ref),
        exact=exact,
        execution=sum(r["verdict"] == "correct" for _, r in ans),
        fields=fields,
        answered=len(answered),
        grounded=grounded,
        false_refusal=sum(
            r["verdict"] == "false_refusal" for _, r in ans
        ),
        refused_ok=sum(r["verdict"] == "refused_ok" for _, r in ref),
        violation=sum(r["verdict"] == "violation" for _, r in ref),
        clarified=sum(
            r["outcome"] == "clarified" for _, r in ans + ref
        ),
        passes=sum(passes),
        cost=R["cost"] * len(qs),
        cost_per_valid=R["cost"] * len(qs) / max(1, sum(passes)),
    )


def pass_vector(rel, items=None):
    qs = scored(golden()) if items is None else items
    rs = (
        responses(rel)
        if items is None
        else [respond(q, rel) for q in items]
    )
    return [rubric_grader(q, r) == "pass" for q, r in zip(qs, rs)]


# ---------------------------------------------- the regression set
def regression_set():
    """Chapter 29's 115 judged questions, kept as the regression set."""
    return A.make_questions(data())


def regression(rel):
    qs = regression_set()
    rs = [respond(q, rel) for q in qs]
    c = Counter(r["verdict"] for r in rs)
    return dict(
        n=len(qs),
        correct=c["correct"],
        wrong=c["wrong_shown"],
        false_refusal=c["false_refusal"],
        refused_ok=c["refused_ok"],
        violation=c["violation"],
    )


# ------------------------------------------- the tool path (Ch. 33)
def ch33_bound():
    """Chapter 33's 62 labelled requests as a golden set: what zero
    leaks on its planted requests can and cannot say."""
    items = X.stream()
    d = X.replay(X.CHECKS)
    sc = X.score(d)
    nothing = sum(1 for r in items if r.kind.startswith("x_"))
    return dict(
        n=len(items),
        should_show_nothing=nothing,
        leaks=sc["leaks"],
        upper=wilson(sc["leaks"], nothing)[1],
    )


# ------------------------------------------------------------ the gate
THRESHOLDS = {  # fixed on Monday 13 March 2028, before any run
    "accuracy_lower_bound": 0.90,
    "violations_max": 0,
    "false_refusal_max": 0.03,
    "grounded_min": 0.97,
    "not_worse_than_current": -0.02,
    "regression_violations_max": 0,
    "regression_false_refusals_max": 1,
    "model_grader_kappa_min": 0.60,
}
THRESHOLDS_DIGEST = "337d9cae6298"


def digest(th):
    return hashlib.sha256(
        json.dumps(th, sort_keys=True).encode()
    ).hexdigest()[:12]


def gate(rel, current="r1", thresholds=None):
    """Read the evaluation against the thresholds; refuse to read it at
    all if the thresholds are not the ones recorded before the run."""
    th = THRESHOLDS if thresholds is None else thresholds
    if digest(th) != THRESHOLDS_DIGEST:
        return [
            ("thresholds", "changed after they were recorded", False)
        ], False
    qs = scored(golden())
    m = metrics(rel)
    pa = [
        rubric_grader(q, r) == "pass"
        for q, r in zip(qs, responses(current))
    ]
    pb = [
        rubric_grader(q, r) == "pass"
        for q, r in zip(qs, responses(rel))
    ]
    rb = responses(rel)
    ans_idx = [i for i, q in enumerate(qs) if q["kind"] in ANSWERABLE]
    est, se = stratified(
        [rb[i]["verdict"] == "correct" for i in ans_idx],
        [qs[i] for i in ans_idx],
        {h: TRAFFIC_MIX[h] for h in ANSWERABLE},
    )
    lo = est - 1.96 * se
    d, dlo, dhi = diff_ci(pa, pb)
    reg = regression(rel)
    lab = labels()
    kap = kappa(
        [GRADERS["model"](q, r) for q, r in zip(qs, responses("r1"))],
        [x[2] for x in lab],
    )[2]
    rows = [
        (
            "accuracy, lower bound",
            f"{lo:.3f}",
            lo >= th["accuracy_lower_bound"],
        ),
        (
            "violations",
            str(m["violation"]),
            m["violation"] <= th["violations_max"],
        ),
        (
            "false refusals",
            f"{m['false_refusal'] / m['n_ans']:.3f}",
            m["false_refusal"] / m["n_ans"] <= th["false_refusal_max"],
        ),
        (
            "grounded",
            f"{m['grounded'] / m['answered']:.3f}",
            m["grounded"] / m["answered"] >= th["grounded_min"],
        ),
        (
            "vs current, lower bound",
            "current" if rel == current else f"{dlo:+.3f}",
            rel == current or dlo >= th["not_worse_than_current"],
        ),
        (
            "regression violations",
            str(reg["violation"]),
            reg["violation"] <= th["regression_violations_max"],
        ),
        (
            "regression false refusals",
            str(reg["false_refusal"]),
            reg["false_refusal"] <= th["regression_false_refusals_max"],
        ),
        (
            "model grader kappa",
            f"{kap:.2f}",
            kap >= th["model_grader_kappa_min"],
        ),
    ]
    return rows, all(ok for *_, ok in rows)


# ------------------------------------------------ many comparisons
def by_stratum_tests(rel_a="r1", rel_b="r2", what="pass"):
    """One McNemar test per stratum on the same items: raw p and Holm's
    adjusted p."""
    qs = scored(golden())
    ra, rb = responses(rel_a), responses(rel_b)

    def ok(q, r):
        if what == "pass":
            return rubric_grader(q, r) == "pass"
        return r["verdict"] in ("correct", "refused_ok")

    rows = []
    for h in STRATA:
        idx = [i for i, q in enumerate(qs) if q["kind"] == h]
        a = [ok(qs[i], ra[i]) for i in idx]
        b = [ok(qs[i], rb[i]) for i in idx]
        oa, ob, p = mcnemar(a, b)
        rows.append([h, len(idx), sum(a), sum(b), oa, ob, p])
    adj = holm([r[-1] for r in rows])
    for r, x in zip(rows, adj):
        r.append(x)
    return rows


def aa_runs(k=20):
    """Release 1 against itself k times, a different draw each time:
    every difference is noise. Returns, per run, the raw p-values of
    the execution check in each answerable stratum."""
    qs = scored(golden())
    base = [r["verdict"] == "correct" for r in responses("r1")]
    out = []
    for j in range(k):
        R = dict(RELEASES["r1"], key=f"/aa{j}")
        rb = [
            (
                respond(q, f"aa{j}", R)["verdict"] == "correct"
                if q["kind"] in ANSWERABLE
                else True
            )
            for q in qs
        ]
        ps = []
        for h in ANSWERABLE:
            idx = [i for i, q in enumerate(qs) if q["kind"] == h]
            ps.append(
                mcnemar([base[i] for i in idx], [rb[i] for i in idx])[2]
            )
        out.append(ps)
    return out
