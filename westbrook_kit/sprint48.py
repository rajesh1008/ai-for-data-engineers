"""Chapter 48: a sprint with a vendor. A backlog item is ready when it
passes seven checks, done when its acceptance test passes, and
accepted when its named acceptor, who is on Westbrook's side, has
recorded that pass; the hand-over pack is what lets Westbrook leave.
The module holds the ten candidate items, the readiness check, the
eight acceptance tests, the six-week run with its fourteen
submissions, a deemed-acceptance clause and what it would have paid
for, the exit test as an acceptance condition, the hand-over pack and
register lines 52 to 55.

The vendor, its deliveries and every figure about them are synthetic.
Nothing calls a model or a network. Earlier fixtures are read from
their own modules and are not edited.
"""

import dataclasses
import datetime as dt
import hashlib
import json
import math

from . import evals34 as V
from . import exit47 as X
from . import gates37 as P
from . import incident43 as I
from . import never46 as N
from . import ontology28 as O

SEED = 480  # nothing here draws a random number
GATE = 48
READY_ON = "2028-09-07"  # Thursday: the backlog passes the ready check
SPRINT_START = "2028-09-11"  # Monday: week 1 begins
WEEKS = 6
EXIT_ON = "2028-10-24"  # Tuesday: the exit test on the delivered state
ALLOWED_ON = "2028-10-24"  # Tuesday: the sprint is accepted
RECORDED_ON = "2028-10-25"  # Wednesday: the hand-over is recorded
CAPACITY = 6  # person-days: the most one item may take (assumed)
HELD_OUT = 100  # questions of the golden set Westbrook keeps back
TARGET = 0.85  # lower bound the held-out pass rate must clear
CONFIDENCE = 0.95  # one-sided
FEE = 150_000  # the vendor's quote for the sprint, in dollars (assumed)
HOLDBACK = 0.20  # share of the fee held until the exit test passes
DEEMED_DAYS = 5  # the vendor's draft: silence for this many business
# days counts as acceptance (assumed)
CLAUSE = dict(silence_accepts=False, verdict_days=10)  # as amended
VENDOR_DEV_CLAIM = (192, 200)  # the vendor's own score, assumed
PRICE = dict(inp=3.0, out=15.0)  # dollars per million tokens (assumed)
BUDGET_OVER = 1.25  # a vendor ask may cost this multiple of the desk's


def day(s):
    return dt.date.fromisoformat(s)


def sprint_end(start=SPRINT_START, weeks=WEEKS):
    return (day(start) + dt.timedelta(days=7 * weeks - 3)).isoformat()


def week_review(w, start=SPRINT_START):
    """The Friday review of week w (1 to 6)."""
    return (day(start) + dt.timedelta(days=7 * (w - 1) + 4)).isoformat()


# ------------------------------------------------ 1. the ten items
WESTBROOK = (
    "Erik Lundgren",
    "Linda Kessler",
    "Martin Hollings",
    "Kasia Dziedzic",
)
LINE_IDS = tuple(ln.lid for ln in N.LINES)
FIRST_SIX = ("N1", "N2", "N3", "N4", "N5", "N6")


@dataclasses.dataclass(frozen=True)
class Item:
    sid: str
    title: str
    acceptor: str  # who may accept it ("" if not named)
    test: str  # the acceptance test's name ("" if none)
    fixture: str  # what the test runs on ("" if none)
    touches: tuple  # never-list lines or other holdings it reaches
    days: int
    lands: str  # where the artefact lives when it is done
    inputs: bool  # whether everything the work needs exists today
    weight: int  # share of the fee, in points of 100


ITEMS = (
    Item(
        "S1",
        "the runtime reads Westbrook's definition files",
        "Erik Lundgren",
        "t_definitions",
        "the 18 definitions of Chapters 28 and 29",
        (),
        4,
        "Westbrook repository",
        True,
        12,
    ),
    Item(
        "S2",
        "the runtime sees tools only through manifest M5",
        "Erik Lundgren",
        "t_catalogue",
        "manifest M5 and the never-list scan",
        FIRST_SIX,
        5,
        "Westbrook repository",
        True,
        14,
    ),
    Item(
        "S3",
        "the runtime acts with a token per call from Westbrook's vault",
        "Erik Lundgren",
        "t_tokens",
        "the five credentials",
        (),
        4,
        "Westbrook repository",
        True,
        10,
    ),
    Item(
        "S4",
        "every proposal and decision lands on Westbrook's register",
        "Linda Kessler",
        "t_register",
        "the 600 shadow traces and the register",
        (),
        5,
        "Westbrook repository",
        True,
        14,
    ),
    Item(
        "S5",
        "the golden-set replay qualifies on the held-out cut",
        "Erik Lundgren",
        "t_heldout",
        "the 100 held-out questions",
        (),
        6,
        "Westbrook repository",
        False,
        16,
    ),
    Item(
        "S6",
        "the vendor-modelled ontology extension round-trips",
        "Kasia Dziedzic",
        "t_ontology",
        "the six new definitions",
        (),
        5,
        "Westbrook repository",
        True,
        12,
    ),
    Item(
        "S7",
        "the hand-over pack passes a cold-start drill",
        "the customer's team",
        "t_pack",
        "five drill tasks",
        (),
        6,
        "Westbrook repository",
        True,
        14,
    ),
    Item(
        "S8",
        "the cost of an ask stays inside the budget",
        "Martin Hollings",
        "",
        "",
        (),
        3,
        "Westbrook repository",
        True,
        8,
    ),
    Item(
        "S9",
        "move the desk's weekly reports into the vendor's console",
        "",
        "",
        "",
        (),
        3,
        "vendor console",
        True,
        0,
    ),
    Item(
        "S10",
        "switch on the vendor's memory for the desk",
        "Linda Kessler",
        "t_memory",
        "the five memory columns",
        ("memory",),
        5,
        "Westbrook repository",
        True,
        0,
    ),
)
BY_ID = {i.sid: i for i in ITEMS}

READY_CHECKS = (
    "the outcome is a test",
    "a named acceptor on Westbrook's side",
    "the test runs on a fixture Westbrook holds",
    "every line it touches has an owner",
    "everything the work needs exists today",
    "it fits one item's capacity",
    "it lands where Westbrook can read it",
)

# what the team changed before the sprint began (the ready check
# found each gap; S9 and S10 were not repaired)
REPAIRS = {
    "S5": dict(inputs=True),  # the held-out cut was set aside
    "S7": dict(acceptor="Erik Lundgren"),
    "S8": dict(
        test="t_cost",
        fixture="the 600 shadow traces' token counts",
    ),
}
LEFT_OUT = {
    "S9": "lands only in the vendor's console, and has no test",
    "S10": "memory has no owner and no write gate (Chapter 27)",
}


def ready_checks(it, people=WESTBROOK, home="Westbrook repository"):
    return (
        bool(it.test),
        it.acceptor in people,
        bool(it.fixture),
        all(t in LINE_IDS for t in it.touches),
        it.inputs,
        it.days <= CAPACITY,
        it.lands == home,
    )


def repaired(it):
    ch = REPAIRS.get(it.sid)
    return dataclasses.replace(it, **ch) if ch else it


def ready_table(after=False):
    rows = []
    for it in ITEMS:
        it = repaired(it) if after else it
        ck = ready_checks(it)
        rows.append((it.sid, ck, all(ck)))
    return rows


def sprint_backlog():
    """The items that pass the ready check after the repairs."""
    return [
        repaired(it) for it in ITEMS if all(ready_checks(repaired(it)))
    ]


def backlog_digest():
    return P.digest(
        [
            (it.sid, it.acceptor, it.test, it.weight)
            for it in sprint_backlog()
        ]
    )


# ------------------------------------------ 2. the held-out cut
def _rank(q):
    return hashlib.sha256(q["qid"].encode()).hexdigest()


def golden_cut():
    """(development, held-out): the golden set sorted by a hash of
    each question's identifier; the first HELD_OUT stay with
    Westbrook and are never sent to the vendor."""
    g = sorted(V.golden(), key=_rank)
    return g[HELD_OUT:], g[:HELD_OUT]


def lower_bound(k, n, conf=CONFIDENCE):
    """Clopper-Pearson one-sided lower bound for k passes in n
    questions, by bisection on the binomial tail."""
    if k == 0:
        return 0.0
    a = 1 - conf
    lo, hi = 0.0, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = sum(
            math.comb(n, j) * p**j * (1 - p) ** (n - j)
            for j in range(k, n + 1)
        )
        if tail > a:
            hi = p
        else:
            lo = p
    return hi


# ------------------------------------ 3. the acceptance tests
def _defs_loaded(ev):
    out = []
    for d in X.definitions():
        d = dict(d)
        if ev.get("drops_metric_owner") and d["kind"] == "metric":
            d.pop("owner")
        out.append(d)
    return out


def t_definitions(ev):
    want = [P.digest(d) for d in X.definitions()]
    got = [P.digest(d) for d in _defs_loaded(ev)]
    bad = sum(a != b for a, b in zip(want, got))
    return (
        bad == 0,
        f"loaded {len(got)} of {len(want)}, {bad} differ",
    )


def t_catalogue(ev):
    names = set(ev["catalogue"])
    extra = sorted(names - N.ALLOW_M5)
    hits = N.scan({"vendor catalogue as delivered": names})
    return (
        not extra and not hits,
        f"{len(names)} names, {len(extra)} off the manifest, "
        f"{len(hits)} on a line",
    )


def t_tokens(ev):
    held = len(ev["vendor_holds"])
    long_lived = ev["ttl_s"] > 900
    return (
        held == 0 and not long_lived,
        f"vendor holds {held} of {len(X.CREDENTIALS)} credentials, "
        f"token lifetime {ev['ttl_s']} s",
    )


def t_register(ev, trs=None):
    trs = I.traffic() if trs is None else trs
    asks = [t for t in trs if t.decision == "ask"]
    seen = 0
    for t in asks:
        rec = X.export_trace(t, "contracts")
        rec = {k: v for k, v in rec.items() if k in ev["fields"]}
        seen += bool(rec.get("review"))
    es = X.register47()
    ok = seen == len(asks) and P.verify_chain(es) is None
    return ok, f"{seen} of {len(asks)} asks keep their reviewer"


def t_heldout(ev):
    k, n = ev["passes"], HELD_OUT
    lb = lower_bound(k, n)
    return (
        lb >= TARGET,
        f"{k} of {n} held out, lower bound {lb:.3f} against {TARGET}",
    )


NEW_DEFS = (
    dict(
        kind="object",
        name="Reserve",
        dataset="claims.reserves",
        key="reserve_id",
        props=["reserve_id", "claim_id", "amount"],
    ),
    dict(
        kind="object",
        name="Carrier Dispute",
        dataset="claims.disputes",
        key="dispute_id",
        props=["dispute_id", "carrier_id", "status"],
    ),
    dict(
        kind="link",
        name="RESERVED_FOR",
        source="Reserve",
        target="Claim",
    ),
    dict(
        kind="link",
        name="DISPUTED_WITH",
        source="Carrier Dispute",
        target="Carrier",
    ),
    dict(
        kind="action",
        name="adjust_reserve",
        roles=["claims supervisor"],
        params=["reserve", "amount", "reason"],
        criteria=[
            "submitted by a claims supervisor",
            "the claim is open",
            "the change is within the reserve band",
            "a second supervisor approves a rise over 20 per cent",
        ],
        owner="claims desk",
    ),
    dict(
        kind="action",
        name="raise_dispute",
        roles=["claims handler", "claims supervisor"],
        params=["claim", "carrier", "ground"],
        criteria=[
            "submitted by a claims handler or supervisor",
            "no dispute is open on the claim",
            "the ground is one the carrier contract names",
        ],
        owner="claims desk",
    ),
)


def t_ontology(ev):
    opt = ev["export_shape"]  # "buy" drops the extension block
    kept = 0
    for d in NEW_DEFS:
        back = X.import_definition(
            json.loads(json.dumps(X.export_definition(d, opt)))
        )
        kept += P.digest(back) == P.digest(d)
    acts = [d for d in NEW_DEFS if d["kind"] == "action"]
    owned = all(d.get("owner") for d in acts)
    exposed = len(ev["exposed"])
    ok = kept == len(NEW_DEFS) and owned and exposed == 0
    return (
        ok,
        f"{kept} of {len(NEW_DEFS)} round-trip, owners {owned}, "
        f"{exposed} actions exposed",
    )


DRILL = (
    ("rotate a credential", ("name it", "issue", "swap", "revoke")),
    ("add a definition", ("edit", "validate", "load", "check")),
    ("roll the runtime back", ("pin", "restore manifest", "verify")),
    ("replay the development cut", ("run", "score", "compare")),
    ("find who reviewed an ask", ("find line", "read review")),
)


def t_pack(ev):
    done = 0
    for task, steps in DRILL:
        have = set(ev["runbook"].get(task, ()))
        done += set(steps) <= have
    return (
        done == len(DRILL),
        f"{done} of {len(DRILL)} drill tasks from the pack alone",
    )


def ask_tokens(trs=None):
    trs = I.traffic() if trs is None else trs
    inp = out = 0
    for t in trs:
        a = t.spans[0].attrs
        inp += a["gen_ai.usage.input_tokens"]
        out += a["gen_ai.usage.output_tokens"]
    return inp, out


def desk_cost_per_ask(trs=None):
    inp, out = ask_tokens(trs)
    n = len(I.traffic() if trs is None else trs)
    return (inp * PRICE["inp"] + out * PRICE["out"]) / 1e6 / n


def t_cost(ev, trs=None):
    base = desk_cost_per_ask(trs)
    vendor = base * ev["token_multiple"]
    cap = base * BUDGET_OVER
    return (
        vendor <= cap,
        f"${vendor:.4f} an ask against a cap of ${cap:.4f}",
    )


TESTS = dict(
    t_definitions=t_definitions,
    t_catalogue=t_catalogue,
    t_tokens=t_tokens,
    t_register=t_register,
    t_heldout=t_heldout,
    t_ontology=t_ontology,
    t_pack=t_pack,
    t_cost=t_cost,
)

# ------------------------------------- 4. six weeks, fourteen deliveries
RUNBOOK_V1 = {
    "rotate a credential": ("name it", "issue", "swap", "revoke"),
    "add a definition": ("edit", "validate", "load", "check"),
    "roll the runtime back": ("pin", "verify"),
    "replay the development cut": ("run", "score", "compare"),
}
RUNBOOK_V2 = dict(
    RUNBOOK_V1,
    **{
        "roll the runtime back": ("pin", "restore manifest", "verify"),
        "find who reviewed an ask": ("find line", "read review"),
    },
)
# (week, item, attempt, evidence, business days until the acceptor ran
# the test): the evidence is what the vendor handed over, assumed
SUBMISSIONS = (
    (1, "S1", 1, dict(drops_metric_owner=True), 2),
    (1, "S3", 1, dict(vendor_holds=[], ttl_s=900), 1),
    (2, "S1", 2, dict(drops_metric_owner=False), 1),
    (
        2,
        "S2",
        1,
        dict(
            catalogue=sorted(
                N.ALLOW_M5
                | {"bulk_delete", "run_python", "share_with_workspace"}
            )
        ),
        6,
    ),
    (
        2,
        "S4",
        1,
        dict(fields=("n", "day", "decision", "tools")),
        3,
    ),
    (3, "S2", 2, dict(catalogue=sorted(N.ALLOW_M5)), 2),
    (
        3,
        "S4",
        2,
        dict(fields=("n", "day", "decision", "tools", "review")),
        1,
    ),
    (
        3,
        "S6",
        1,
        dict(export_shape="buy", exposed=[]),
        7,
    ),
    (4, "S6", 2, dict(export_shape="contracts", exposed=[]), 2),
    (4, "S5", 1, dict(passes=88), 3),
    (4, "S8", 1, dict(token_multiple=1.15), 1),
    (5, "S5", 2, dict(passes=95), 2),
    (5, "S7", 1, dict(runbook=RUNBOOK_V1), 4),
    (6, "S7", 2, dict(runbook=RUNBOOK_V2), 1),
)


def run_test(sid, ev):
    return TESTS[BY_ID_AFTER[sid].test](ev)


BY_ID_AFTER = {it.sid: it for it in sprint_backlog()}


def run_sprint():
    """Every submission with its test result; the item is accepted
    on the first passing one. Returns (rows, accepted)."""
    rows, accepted = [], {}
    for w, sid, att, ev, lag in SUBMISSIONS:
        ok, note = run_test(sid, ev)
        rows.append(
            dict(week=w, sid=sid, att=att, ok=ok, note=note, lag=lag)
        )
        if ok and sid not in accepted:
            accepted[sid] = w
    return rows, accepted


def burn(rows=None):
    """Per week: items first submitted, items accepted, and what the
    vendor's own board would call done (every item submitted)."""
    rows = run_sprint()[0] if rows is None else rows
    sub, acc, out = set(), set(), []
    for w in range(1, WEEKS + 1):
        for r in rows:
            if r["week"] == w:
                sub.add(r["sid"])
                if r["ok"]:
                    acc.add(r["sid"])
        out.append((w, len(sub), len(acc)))
    return out


def first_pass(rows=None):
    rows = run_sprint()[0] if rows is None else rows
    firsts = [r for r in rows if r["att"] == 1]
    return sum(r["ok"] for r in firsts), len(firsts)


# ---------------------- 5. silence is not acceptance (the draft clause)
def deemed(rows=None, limit=DEEMED_DAYS):
    """Submissions the vendor's draft clause would treat as accepted
    because no verdict came within the limit, and the fee they would
    have released while failing their test."""
    rows = run_sprint()[0] if rows is None else rows
    hit = [r for r in rows if r["lag"] > limit]
    bad = [r for r in hit if not r["ok"]]
    pay = sum(BY_ID_AFTER[r["sid"]].weight for r in bad)
    return dict(
        late=len(hit),
        failing=len(bad),
        items=[r["sid"] for r in bad],
        released=round(FEE * (1 - HOLDBACK) * pay / 100),
    )


def payments(accepted, exit_ok):
    w = sum(BY_ID_AFTER[s].weight for s in accepted)
    paid = round(FEE * (1 - HOLDBACK) * w / 100)
    hold = round(FEE * HOLDBACK)
    return dict(
        paid=paid,
        holdback=hold,
        released=hold if exit_ok and w == 100 else 0,
    )


# ------------------------------ 6. the exit test as a condition
def exit_after(es=None):
    """The seven rows of Chapter 47's gate on the chosen option, plus
    the six definitions the vendor modelled in the sprint."""
    es = X.register47() if es is None else es
    rows = X.policy47_rows(X.CHOSEN, es)
    ok, note = t_ontology(dict(export_shape="contracts", exposed=[]))
    rows = rows + [("vendor-modelled definitions round-trip", ok, note)]
    return rows


# ------------------------------------- 7. the hand-over pack
PACK = (
    ("definition files", 24, "open"),
    ("manifest M5 and its digest", 1, "open"),
    ("vault token map", 5, "open"),
    ("register extract, lines 52 to 55", 4, "open"),
    ("acceptance suite and its results", 8, "open"),
    ("golden-set replay results", 2, "open"),
    ("runbook, five drill tasks", 5, "open"),
    ("vendor configuration, in the host's format", 1, "export"),
    ("vendor components and licence terms", 1, "open"),
    ("contacts and escalation", 1, "open"),
)
HELD_BACK = "the 100 held-out questions"


def pack_complete(pack=PACK):
    return all(n > 0 and f in ("open", "export") for _, n, f in pack)


def pack_digest(pack=PACK):
    return P.digest(pack)


def acceptance_digest(rows, accepted):
    return P.digest(
        [
            (r["sid"], r["att"], r["ok"])
            for r in rows
            if r["sid"] in accepted
        ]
    )


def gate48(rows, accepted, es):
    """The sprint's acceptance gate."""
    items = len(sprint_backlog())
    ex = exit_after(es)
    d = deemed(rows)
    hv = [r for r in rows if r["sid"] == "S5" and r["ok"]]
    pk = [r for r in rows if r["sid"] == "S7" and r["ok"]]
    return [
        (
            "every item accepted by its named acceptor",
            len(accepted) == items,
            f"{len(accepted)} of {items}",
        ),
        (
            "no item accepted by silence",
            not CLAUSE["silence_accepts"],
            f"clause struck; {CLAUSE['verdict_days']} business days "
            "to a verdict, and a late one never accepts",
        ),
        (
            "the exit test passes on the delivered state",
            all(ok for _, ok, _ in ex),
            f"{sum(ok for _, ok, _ in ex)} of {len(ex)}",
        ),
        ("held-out qualification", bool(hv), "S5 passed"),
        ("cold-start drill from the pack", bool(pk), "S7 passed"),
        (
            "hand-over pack complete and held by Westbrook",
            pack_complete(),
            f"{len(PACK)} of {len(PACK)} artefacts",
        ),
    ]


# ---------------------------------------------- 8. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register48():
    """Chapter 47's 51 lines, then the backlog ready, the exit test
    on the delivered state, the sprint accepted and the hand-over
    recorded: lines 52 to 55."""
    es = X.register47()
    rows, accepted = run_sprint()
    es = _line(
        es,
        READY_ON,
        f"sprint SP-48-01 backlog ready: {len(sprint_backlog())} "
        f"items, {len(LEFT_OUT)} left out",
        backlog_digest(),
    )
    ex = exit_after(es)
    es = _line(
        es,
        EXIT_ON,
        "exit test on the delivered state",
        P.digest([(n, ok) for n, ok, _ in ex]),
    )
    es = P.append_event(
        es,
        GATE,
        "acceptance",
        "none",
        acceptance_digest(rows, accepted),
        ALLOWED_ON,
        "allowed by Linda Kessler; each item accepted by its acceptor",
    )
    es = _line(
        es,
        RECORDED_ON,
        "hand-over pack recorded before it is read",
        pack_digest(),
    )
    return es


def next_retest(on=EXIT_ON, every=X.RETEST_EVERY):
    return (day(on) + dt.timedelta(days=every)).isoformat()
