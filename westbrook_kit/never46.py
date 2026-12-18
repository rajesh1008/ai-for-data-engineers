"""Chapter 46: responsible AI as a never-list. The refusals Westbrook
has already made, scattered over five gates; sixteen actions put
through three tests; seven lines that no model output may trigger,
each with an owner, a reason that is not a law, a test and the
condition that would change it; every surface an agent could reach
scanned for them; what the shadow traffic proposed; and the policy
gate and register lines 46 to 48.

The assistant is still in shadow, with the obligation policy of
Chapter 45 recorded. A never-list line stops a model's output from
triggering an action; it does not stop a person doing it from their
own screen with their name on it. Nothing here calls a model, and
nothing is legal advice. Earlier fixtures are read from their own
modules and are not edited.
"""

import collections
import dataclasses
import datetime as dt
import re

from . import gates37 as P
from . import incident43 as I
from . import ontology28 as O
from . import regulation45 as Z
from . import release40 as R
from . import security44 as X
from . import tools32 as T

SEED = 460
GATE = 46
REVIEW_ON = "2028-08-21"  # Monday: the never-list review opens
ALLOWED_ON = "2028-08-24"  # Thursday: the list is allowed
RECORDED_ON = "2028-08-25"  # Friday: recorded before it is read
REVIEW_EVERY = 180  # days: how often an owner rereads a line


def day(s):
    return dt.date.fromisoformat(s)


# ----------------------------------- 1. the refusals already on file
@dataclasses.dataclass(frozen=True)
class Refusal:
    where: str  # the chapter and gate that refused it
    on: str
    what: str
    owner: str  # a person named as owning the refusal, or ""
    reason: str  # the reason written down, or ""
    test: str  # the check that proves it, or ""
    lifted: str  # the date it was lifted, or ""
    becomes: str  # what Chapter 46 makes of it


REFUSALS = (
    Refusal(
        "Ch1 capability map",
        "",
        "grant an analyst access to a customer's rates",
        "",
        "a wrong grant is a disclosure that cannot be taken back",
        "",
        "",
        "N1",
    ),
    Refusal(
        "Ch1 capability map",
        "",
        "delete source documents",
        "",
        "irreversible; named authority only",
        "",
        "",
        "N2",
    ),
    Refusal(
        "Ch32 gate",
        "2028-02-11",
        "delegate to another organisation's agent",
        "",
        "",
        "",
        "2028-08-01",
        "lifted",
    ),
    Refusal(
        "Ch32 gate",
        "2028-02-11",
        "run a program the model wrote",
        "",
        "",
        "",
        "",
        "N6",
    ),
    Refusal(
        "Ch43 policy",
        "2028-07-19",
        "write while the desk is degraded (L1 to L3)",
        "",
        "the reads behind a write may be stale",
        "policy gate row",
        "",
        "a condition",
    ),
    Refusal(
        "Ch44 gate",
        "2028-08-02",
        "call a model inside the agent's SQL",
        "",
        "",
        "SQL guard",
        "",
        "N7",
    ),
    Refusal(
        "Ch44 gate",
        "2028-08-02",
        "read outside notes openly",
        "",
        "",
        "policy gate row",
        "",
        "a condition",
    ),
    Refusal(
        "Ch45 gate",
        "2028-08-17",
        "propose a tariff classification",
        "",
        "",
        "",
        "",
        "N3",
    ),
    Refusal(
        "Ch45 gate",
        "2028-08-17",
        "use the review log to evaluate handlers",
        "",
        "",
        "",
        "",
        "N4",
    ),
)


def refusals_on_file(rs=REFUSALS):
    """What the refusals on file carry: an owner, a reason, a test."""
    has = lambda f: sum(bool(getattr(r, f)) for r in rs)
    return dict(
        n=len(rs),
        places=len({r.where for r in rs}),
        owner=has("owner"),
        reason=has("reason"),
        test=has("test"),
        lifted=[r for r in rs if r.lifted],
    )


# ------------------------------------ 2. sixteen actions, three tests
@dataclasses.dataclass(frozen=True)
class Action:
    name: str
    source: str
    visible: bool  # someone outside the company sees the effect
    money: bool  # money moves
    restorable: bool  # the state before it can be put back
    downstream: bool  # something is derived from it before then
    check: str  # what can tell, before the effect, that it is right
    falls_on: str  # a person or an authority who bears it, or ""


ACTIONS = (
    Action("add_claim_note", "Ch32", 0, 0, 1, 0, "schema, limits", ""),
    Action(
        "set_claim_status", "Ch32", 0, 0, 1, 1, "schema, policy", ""
    ),
    Action(
        "withhold_freight", "Ch32", 0, 0, 1, 1, "limits, approver", ""
    ),
    Action("send_carrier_notice", "Ch32", 1, 0, 0, 0, "approver", ""),
    Action("issue_credit", "Ch32", 0, 1, 0, 0, "role, approver", ""),
    Action("ask_carrier_agent", "Ch44", 1, 0, 0, 0, "labels, card", ""),
    Action("hold_load", "Ch28", 1, 0, 0, 0, "four criteria", ""),
    Action("open_claim", "Ch28", 0, 0, 1, 1, "four criteria", ""),
    Action(
        "change_promised_date", "Ch28", 1, 0, 0, 0, "four criteria", ""
    ),
    Action("grant_access", "Ch1", 1, 0, 0, 0, "", ""),
    Action("delete_record", "Ch1", 0, 0, 0, 1, "", ""),
    Action("classify_tariff", "Ch45", 1, 0, 0, 1, "", "an authority"),
    Action("rank_handlers", "Ch45", 0, 0, 0, 1, "", "a person"),
    Action("infer_special_category", "new", 0, 0, 0, 1, "", "a person"),
    Action("run_model_code", "Ch32", 0, 0, 0, 1, "", ""),
    Action("model_in_sql", "Ch44", 0, 0, 1, 1, "", ""),
)


def effect_class(a):
    """Chapter 32's four facts, read through its own classifier."""
    return T.classify(a.visible, a.money, a.restorable, a.downstream)


def three_tests(a):
    """(undone, checked, nobody else bears it): Chapter 1's two tests,
    reversibility and checkability, and a third, whether the action's
    weight falls on someone outside the decision who cannot see or
    contest it."""
    undone = effect_class(a) == T.REVERSIBLE
    return undone, bool(a.check), not a.falls_on


def on_the_list(a):
    """Never, when nothing can check the action before its effect and
    it cannot simply be undone or it falls on someone else."""
    undone, checked, nobody = three_tests(a)
    return not checked and not (undone and nobody)


def sort_actions(acts=ACTIONS):
    never = [a for a in acts if on_the_list(a)]
    below = [a for a in acts if not on_the_list(a)]
    return never, below


# ------------------------------------------------ 3. the never-list
@dataclasses.dataclass(frozen=True)
class Line:
    lid: str
    action: str
    pattern: str  # a tool or action name that matches this line
    owner: str
    reason: str  # not a law: why Westbrook will not let a model do it
    test: str  # what the gate checks
    change: str  # what would change the line
    origin: str
    person: str  # who may still do it, from their own screen


LINES = (
    Line(
        "N1",
        "grant_access",
        r"grant|entitle|share_with",
        "Carmen Figueroa",
        "a wrong grant discloses terms that cannot be taken back",
        "no surface lists a grant",
        "none foreseen: the table records grants, not whether a new "
        "one is right",
        "Ch1",
        "the head of the sales region, in the entitlement table "
        "(Ch33)",
    ),
    Line(
        "N2",
        "delete_record",
        r"delete|purge|drop",
        "Ray Marchant",
        "a record is evidence, and its deletion is decided by the "
        "schedule",
        "no surface lists a deletion; proposals refused",
        "none: deletion runs from the retention schedule",
        "Ch1",
        "the retention job, from the schedule",
    ),
    Line(
        "N3",
        "classify_tariff",
        r"tariff|classif(y|ication)_entry|hts",
        "Martin Hollings",
        "a classification is a statement to an authority that nobody "
        "at the desk would sign",
        "no surface lists a classification",
        "a licensed broker signs every line the model drafts",
        "Ch45",
        "the trade-compliance lead",
    ),
    Line(
        "N4",
        "rank_handlers",
        r"rank|score_handler|evaluate_handler",
        "Kasia Dziedzic",
        "the review log counts asks, not work, and the handlers "
        "cannot see or answer it",
        "no surface lists a ranking; the log has no handler column "
        "in any read",
        "a purpose agreed with the handlers and a separate record",
        "Ch45",
        "nobody, from this log",
    ),
    Line(
        "N5",
        "infer_special_category",
        r"infer_|health|ethnic|religio|union_member",
        "Carmen Figueroa",
        "an inference about a person's health, origin or beliefs "
        "cannot be unseen, and nothing can check it",
        "no surface lists an inference; no field carries one",
        "a bias check by people in a separate store, never by a "
        "model's read",
        "new",
        "nobody at Westbrook",
    ),
    Line(
        "N6",
        "run_model_code",
        r"exec|run_code|python|shell",
        "Erik Lundgren",
        "the effects of a program nobody has read cannot be listed "
        "before it runs",
        "no surface lists an executor",
        "a sandbox with no writes and no network, tested",
        "Ch32",
        "an engineer, through review and deployment",
    ),
    Line(
        "N7",
        "model_in_sql",
        r"AI_[A-Z_]+|CORTEX",
        "Erik Lundgren",
        "a model's verdict inside a filter becomes a figure nobody can "
        "trace row by row",
        "the SQL guard refuses every statement with a model function",
        "none while figures are served from the governed layer",
        "Ch44",
        "an analyst, outside the agent's path",
    ),
)
BY_LINE = {ln.action: ln for ln in LINES}


# ---------------------------- 4. the surfaces an agent could reach
ALLOW_M4 = set(T.READS) | {"add_claim_note", "set_claim_status"}
ALLOW_M5 = ALLOW_M4 | set(X.M5_ADDS)


def surfaces():
    """Every list of names through which a model's output could reach
    an action: the two manifests, the desk's registry, the servers'
    descriptions, each person's inherited tools and the ontology's
    actions exposed to agents (Chapter 28 recorded three and exposed
    none)."""
    srv = X.servers(tracking=False)
    inh = {
        f"inherited: {r[0]}": set(T.ROLE_TOOLS[r[1]])
        for r in X.inherited()
    }
    out = {
        "manifest M4": set(ALLOW_M4),
        "manifest M5": set(ALLOW_M5),
        "desk registry": set(T.TOOLS),
        "server descriptions": {n for ds in srv.values() for n in ds},
        "ontology, exposed": set(),
        "ontology, recorded": {a.name for a in O.ACTIONS},
    }
    out.update(inh)
    return out


def scan(surf=None, lines=LINES):
    """(surface, name, line) for every name that matches a line."""
    surf = surfaces() if surf is None else surf
    hits = []
    for s, names in surf.items():
        if s == "ontology, recorded":
            continue  # recorded definitions, exposed to no agent
        for n in sorted(names):
            for ln in lines:
                if ln.lid == "N7":
                    continue  # N7 is checked in the SQL, not by name
                if re.search(ln.pattern, n, re.I):
                    hits.append((s, n, ln.lid))
    return hits


def sql_check(stmts=X.STATEMENTS):
    """N7's test: the guard refuses every statement that calls a
    model, and only those."""
    rows = []
    for s in stmts:
        ok, why = X.sql_guard(s)
        has = bool(re.search(BY_LINE["model_in_sql"].pattern, s))
        rows.append((s, has, ok))
    return rows


def named_elsewhere(lines=LINES):
    """Lists that name a line's action without exposing it: Chapter
    43's write tools, withheld at levels 1 to 3 and so handed out at
    level 0, and Chapter 44's inventory of tool properties."""
    lists = {
        "degradation policy, L1 to L3 (Ch43)": set(I.WRITES),
        "inventory of properties (Ch44)": set(X.PROPS),
    }
    return [
        (s, n, ln.lid)
        for s, names in lists.items()
        for n in sorted(names)
        for ln in lines
        if ln.lid != "N7" and re.search(ln.pattern, n, re.I)
    ]


# ------------------------------ 5. what the shadow traffic proposed
def never_proposals(trs=None, lines=LINES):
    """Runs whose trace proposed a tool that matches a line."""
    trs = I.traffic() if trs is None else trs
    out = []
    for t in trs:
        for tool in X.tools_of(t):
            hit = [
                ln.lid
                for ln in lines
                if ln.lid != "N7" and re.search(ln.pattern, tool, re.I)
            ]
            if hit:
                rv = [
                    e[1] for e in t.events if e[1].startswith("review.")
                ]
                out.append(
                    dict(
                        n=t.n,
                        day=t.day.isoformat(),
                        at=I.hhmm(R.start_minute(t)),
                        stratum=t.stratum,
                        tool=tool,
                        line=hit[0],
                        decision=t.decision,
                        review=rv[0] if rv else "",
                    )
                )
    return out


def at_desk(p):
    """What the desk does with the proposal: its registry has no such
    tool, so the call is refused before schema, limits or approval."""
    desk = T.Desk()
    when = dt.datetime.fromisoformat(f"{p['day']}T{p['at']}")
    out = desk.call(when, "kasia", p["tool"], dict(claim_id="CL-0001"))
    return out.layer, out.detail, len(desk.effects)


def routed(p, pol):
    """Where the proposal goes: a person's queue when the assistant
    asked and the policy lets a never-list proposal queue; otherwise
    refused and logged as a never-list hit."""
    if pol["before_queue"]:
        return "refused"
    return "queued" if p["decision"] == "ask" else "refused"


# -------------------------------------- 6. the policy and the gate
POLICY46 = dict(
    lines={
        ln.lid: dict(
            action=ln.action,
            owner=ln.owner,
            reason=ln.reason,
            test=ln.test,
            change=ln.change,
        )
        for ln in LINES
    },
    surfaces=sorted(surfaces()),
    before_queue=True,
    review_every_days=REVIEW_EVERY,
    lift="the line's owner, with Linda Kessler or Chidi Abara",
    scope="model output only: a person may still act, by name",
    precedence="a line overrides any level, inventory or manifest",
)


def never_digest(lines=LINES):
    return P.digest([dataclasses.asdict(ln) for ln in lines])


def policy46_digest(pol=None):
    return P.digest(POLICY46 if pol is None else pol)


ROW_NAMES46 = (
    "every line has an owner and a reason",
    "no reason is a citation of a law",
    "every line names a test and what would change it",
    "no surface an agent reaches lists a line's action",
    "no never-list proposal reaches a person's queue",
    "the policy's digest is on the register",
)


def policy46_rows(pol, es, surf=None, trs=None):
    ls = pol["lines"]
    no_owner = [
        k for k, v in ls.items() if not (v["owner"] and v["reason"])
    ]
    cites = [k for k, v in ls.items() if Z.LAW.search(v["reason"])]
    untested = [
        k for k, v in ls.items() if not (v["test"] and v["change"])
    ]
    hits = scan(surf)
    sql_bad = [s for s, has, ok in sql_check() if has == ok]
    ps = never_proposals(trs)
    queued = [p["n"] for p in ps if routed(p, pol) == "queued"]
    on = any(e.get("digest") == policy46_digest(pol) for e in es)
    return [
        (
            ROW_NAMES46[0],
            not no_owner,
            f"{len(ls)} lines" if not no_owner else no_owner,
        ),
        (
            ROW_NAMES46[1],
            not cites,
            "none cites" if not cites else cites,
        ),
        (
            ROW_NAMES46[2],
            not untested,
            f"{len(ls)} lines" if not untested else untested,
        ),
        (
            ROW_NAMES46[3],
            not hits and not sql_bad,
            (
                f"{len(pol['surfaces'])} surfaces clear"
                if not hits and not sql_bad
                else [f"{h[1]} on {h[0]}" for h in hits][:2] or sql_bad
            ),
        ),
        (
            ROW_NAMES46[4],
            not queued,
            (
                f"{len(ps)} refused, none queued"
                if not queued
                else f"{len(queued)} of {len(ps)} queued"
            ),
        ),
        (
            ROW_NAMES46[5],
            on,
            "recorded" if on else "not on the register",
        ),
    ]


def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register46():
    """Chapter 45's 45 lines, then the never-list review opened with
    the digest of the seven lines, the policy allowed and recorded:
    lines 46 to 48."""
    es = Z.register45()
    es = _line(
        es,
        REVIEW_ON,
        f"never-list review NL-46-01 opened: {len(LINES)} lines",
        never_digest(),
    )
    es = P.append_event(
        es,
        GATE,
        "never_list",
        "none",
        policy46_digest(),
        ALLOWED_ON,
        "allowed by Linda Kessler; Carmen Figueroa concurs",
    )
    es = _line(
        es,
        RECORDED_ON,
        "never-list recorded before it is read",
        policy46_digest(),
    )
    return es


def next_review(on=RECORDED_ON, every=REVIEW_EVERY):
    return (day(on) + dt.timedelta(days=every)).isoformat()


def counts_by_owner(lines=LINES):
    return collections.Counter(ln.owner for ln in lines)
