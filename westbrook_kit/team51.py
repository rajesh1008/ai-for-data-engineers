"""Chapter 51: teams, stewardship, roles and the language of the job
market. Westbrook Logistics has a method (Chapters 46 to 50) and, in
January 2029, a vendor delivery lead who is leaving. This module asks
who does each recurring duty of the method, shows three team shapes
against the same duties, models a steward's queue of agent proposals,
reads four saved job postings for the duties they name and leave out,
reads a vendor's survey claim with its interval, and extends
Westbrook's register by four lines.

Nothing here is called over a network; every person, minute, volume
and date about Westbrook is assumed (configs/ch51.yaml). It reuses
Chapter 49's sampling formula and register, Chapter 37's chain and
Chapter 48's bound, and it does not edit any of them.
"""

import dataclasses
import hashlib
import math
import pathlib
import re

from . import gates37 as P
from . import sector49 as Z
from . import sprint48 as S

SEED = 510  # the proposals' hashes use it; no random draw anywhere
GATE = 51
MONTH_DAYS = 21
ALLOT_DATE = "2029-01-16"  # Tuesday: the duty ledger is drawn
SHAPE_DATE = "2029-01-18"  # Thursday: the hub shape is allowed
QUEUE_DATE = "2029-01-23"  # Tuesday: the steward policy is fixed
ROLES_DATE = "2029-01-25"  # Thursday: the role cards are signed
LUC_LEAVES = "2029-01-31"  # the vendor delivery lead's last day
RESEARCH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "research"
    / "sources-ch51"
)


# ------------------------------------------------ 1. the people
@dataclasses.dataclass(frozen=True)
class Person:
    name: str
    title: str
    unit: str
    allot: int  # minutes a month this work may take (assumed)
    skills: tuple  # sql, eval, gov, domain, ops, sec, comms (0 to 3)


SKILLS = ("sql", "eval", "gov", "domain", "ops", "sec", "comms")
PEOPLE = (
    Person(
        "Aidan",
        "head of data engineering",
        "hub",
        900,
        (2, 1, 2, 2, 2, 1, 3),
    ),
    Person(
        "Ray",
        "principal data engineer",
        "hub",
        700,
        (3, 2, 1, 2, 3, 2, 2),
    ),
    Person(
        "Erik",
        "head of data platform",
        "platform",
        900,
        (2, 0, 1, 1, 3, 2, 2),
    ),
    Person(
        "Kasia",
        "product owner",
        "business",
        1000,
        (1, 2, 2, 3, 1, 0, 3),
    ),
    Person(
        "Linda",
        "chief digital officer",
        "business",
        240,
        (0, 0, 2, 2, 0, 0, 3),
    ),
    Person(
        "Carmen",
        "chief privacy and security officer",
        "risk",
        600,
        (0, 0, 3, 1, 1, 3, 2),
    ),
    Person(
        "Martin",
        "chief financial officer",
        "business",
        180,
        (0, 0, 2, 1, 0, 0, 2),
    ),
    Person(
        "Imani",
        "data steward, transport",
        "domain",
        1500,
        (2, 1, 2, 3, 0, 0, 2),
    ),
    Person(
        "Tomas",
        "data steward, warehouses",
        "domain",
        1500,
        (2, 1, 2, 3, 0, 0, 2),
    ),
    Person(
        "Anjali",
        "semantic-layer engineer",
        "hub",
        1800,
        (3, 2, 2, 2, 1, 1, 2),
    ),
    Person(
        "Jonas", "evaluation lead", "hub", 1800, (2, 3, 2, 1, 1, 1, 2)
    ),
    Person(
        "Noor",
        "forward-deployed engineer",
        "field",
        1800,
        (3, 2, 1, 2, 2, 1, 3),
    ),
    Person(
        "Luc",
        "vendor delivery lead (Brightline)",
        "vendor",
        0,
        (2, 2, 1, 1, 3, 0, 2),
    ),
)
BY_NAME = {p.name: p for p in PEOPLE}
INTERNAL = tuple(p.name for p in PEOPLE if p.unit != "vendor")


# ------------------------------------------------ 2. the duties
@dataclasses.dataclass(frozen=True)
class Duty:
    id: str
    name: str
    origin: int  # the chapter that created it
    count: int  # times a month
    each: int  # minutes each
    skill: str
    indep: bool  # the acceptor must not be the doer

    @property
    def minutes(self):
        return self.count * self.each


DUTIES = (
    Duty(
        "D1",
        "never-list upkeep against vendor releases",
        46,
        1,
        180,
        "gov",
        True,
    ),
    Duty(
        "D2",
        "ready check of each new backlog item",
        48,
        12,
        15,
        "eval",
        True,
    ),
    Duty(
        "D3",
        "label and refresh the held-out questions",
        48,
        2,
        120,
        "domain",
        True,
    ),
    Duty(
        "D4",
        "re-run the held-out set and read the bound",
        48,
        2,
        60,
        "eval",
        True,
    ),
    Duty(
        "D5",
        "weekly check of the vendor's tool settings",
        50,
        4,
        30,
        "ops",
        False,
    ),
    Duty(
        "D6",
        "exit test of each bought component",
        47,
        1,
        90,
        "ops",
        True,
    ),
    Duty(
        "D7",
        "keep the register and verify its chain",
        45,
        1,
        90,
        "gov",
        True,
    ),
    Duty(
        "D8",
        "certify a changed metric or definition",
        28,
        8,
        40,
        "sql",
        True,
    ),
    Duty(
        "D9",
        "curate the glossary and the context",
        28,
        1,
        480,
        "domain",
        False,
    ),
    Duty(
        "D10",
        "work the steward queue of agent proposals",
        51,
        1,
        0,
        "domain",
        False,
    ),
    Duty("D11", "monthly cost review", 42, 1, 120, "ops", False),
    Duty(
        "D12",
        "incident duty and post-incident review",
        43,
        1,
        360,
        "ops",
        False,
    ),
    Duty(
        "D13",
        "security review of tools and documents",
        44,
        1,
        240,
        "sec",
        True,
    ),
    Duty("D14", "regulatory change watch", 45, 1, 150, "gov", False),
    Duty("D15", "vendor sprint acceptance", 48, 2, 150, "comms", True),
    Duty("D16", "adapt a sector template", 49, 1, 90, "domain", False),
    Duty(
        "D17",
        "train and onboard people to the method",
        51,
        1,
        180,
        "comms",
        False,
    ),
    Duty(
        "D18",
        "interview loop for the method's roles",
        51,
        1,
        120,
        "comms",
        False,
    ),
)
DUTY = {d.id: d for d in DUTIES}


# ------------------------------------------------ 3. the steward queue
PER_MONTH = 240  # agent proposals a month (assumed)
REVIEW_MIN = 2.5  # minutes to read and decide one proposal
RECORD_MIN = 1.0  # minutes to write why, when a proposal changes
CATCH = 0.90  # the share of wrong proposals a reading catches
AUTO_AT = 0.85  # confidence at or above which a proposal auto-passes
FAULT = 0.05  # the fault rate a sample must be able to see


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


def proposals(n=PER_MONTH):
    rows = []
    for i in range(n):
        conf = round(0.40 + 0.60 * _u("conf", i) ** 0.4, 3)
        ok = _u("ok", i) < 0.55 + 0.45 * conf
        sees = _u("sees", i) < CATCH
        rows.append(dict(i=i, conf=conf, ok=ok, sees=sees))
    return rows


def _review(r):
    """One reading: minutes spent, and whether a wrong proposal is
    caught (a right one is simply passed)."""
    mins = REVIEW_MIN
    caught = (not r["ok"]) and r["sees"]
    if caught:
        mins += RECORD_MIN
    return mins, caught


def queue(policy, n=PER_MONTH, auto_at=AUTO_AT, rows=None):
    rows = proposals(n) if rows is None else rows
    if policy == "accept_all":
        auto, review = list(rows), []
    elif policy == "review_all":
        auto, review = [], list(rows)
    elif policy == "triage":
        auto = [r for r in rows if r["conf"] >= auto_at]
        review = [r for r in rows if r["conf"] < auto_at]
    else:
        raise ValueError(policy)
    sampled = []
    if policy == "triage" and auto:
        k = min(len(auto), Z.sample_needed(FAULT))
        order = sorted(
            auto,
            key=lambda r: hashlib.sha256(
                f"{SEED}:s:{r['i']}".encode()
            ).hexdigest(),
        )
        sampled = order[:k]
        review = review + sampled
    mins = 0.0
    caught = 0
    wrong_out = 0
    for r in review:
        m, c = _review(r)
        mins += m
        caught += c
        wrong_out += (not r["ok"]) and not c
    seen = {r["i"] for r in review}
    wrong_out += sum((not r["ok"]) for r in auto if r["i"] not in seen)
    return dict(
        policy=policy,
        proposals=len(rows),
        auto=len(auto),
        reviewed=len(review),
        sampled=len(sampled),
        minutes=round(mins),
        caught=caught,
        wrong_total=sum(not r["ok"] for r in rows),
        reaches_production=wrong_out,
    )


def break_even(allot, policy="review_all"):
    """Proposals a month that fill the allotment under a policy."""
    n = 1
    while queue(policy, n)["minutes"] <= allot:
        n += 1
    return n - 1


def queue_minutes(policy="triage"):
    return queue(policy)["minutes"]


def duty_minutes(d):
    if d.id == "D10":
        return queue_minutes()
    return d.minutes


def total_minutes():
    return sum(duty_minutes(d) for d in DUTIES)


# ------------------------------------------------ 4. three shapes
# duty -> (doer, deputy, acceptor, copies). A copy is a second run of
# the duty in a second domain.
ASIS = {
    "D1": ("Ray", None, "Linda", 1),
    "D2": ("Ray", "Kasia", "Ray", 1),
    "D3": ("Kasia", None, "Kasia", 1),
    "D4": ("Ray", None, "Ray", 1),
    "D5": ("Luc", None, "Luc", 1),
    "D6": ("Luc", None, "Linda", 1),
    "D7": ("Kasia", "Ray", "Linda", 1),
    "D8": ("Ray", None, "Ray", 1),
    "D9": ("Kasia", None, "Kasia", 1),
    "D10": (None, None, None, 1),
    "D11": ("Erik", None, "Martin", 1),
    "D12": ("Erik", "Ray", "Aidan", 1),
    "D13": ("Carmen", "Erik", "Carmen", 1),
    "D14": ("Carmen", None, "Linda", 1),
    "D15": ("Kasia", "Ray", "Linda", 1),
    "D16": ("Kasia", None, "Linda", 1),
    "D17": ("Aidan", None, "Aidan", 1),
    "D18": ("Aidan", None, "Linda", 1),
}
CENTRAL = {
    "D1": ("Aidan", "Ray", "Linda", 1),
    "D2": ("Anjali", "Ray", "Aidan", 1),
    "D3": ("Jonas", "Anjali", "Aidan", 1),
    "D4": ("Jonas", "Anjali", "Ray", 1),
    "D5": ("Erik", "Ray", "Aidan", 1),
    "D6": ("Ray", "Erik", "Aidan", 1),
    "D7": ("Aidan", "Anjali", "Linda", 1),
    "D8": ("Anjali", "Ray", "Aidan", 1),
    "D9": ("Anjali", "Jonas", "Aidan", 1),
    "D10": ("Anjali", "Jonas", "Aidan", 1),
    "D11": ("Erik", "Ray", "Martin", 1),
    "D12": ("Erik", "Ray", "Aidan", 1),
    "D13": ("Carmen", "Erik", "Aidan", 1),
    "D14": ("Carmen", "Aidan", "Linda", 1),
    "D15": ("Aidan", "Ray", "Linda", 1),
    "D16": ("Anjali", "Jonas", "Aidan", 1),
    "D17": ("Aidan", "Ray", "Linda", 1),
    "D18": ("Aidan", "Ray", "Linda", 1),
}
EMBEDDED = {
    "D1": ("Imani", "Tomas", "Imani", 2),
    "D2": ("Imani", "Tomas", "Imani", 2),
    "D3": ("Imani", "Tomas", "Imani", 2),
    "D4": ("Imani", "Tomas", "Imani", 2),
    "D5": ("Noor", "Ray", "Noor", 1),
    "D6": ("Noor", "Ray", "Linda", 1),
    "D7": ("Tomas", "Imani", "Tomas", 1),
    "D8": ("Imani", "Tomas", "Imani", 2),
    "D9": ("Imani", "Tomas", "Imani", 2),
    "D10": ("Imani", "Tomas", "Imani", 2),
    "D11": ("Erik", "Ray", "Martin", 1),
    "D12": ("Erik", "Ray", "Aidan", 1),
    "D13": ("Carmen", "Erik", "Carmen", 1),
    "D14": ("Carmen", "Aidan", "Linda", 1),
    "D15": ("Kasia", "Noor", "Linda", 1),
    "D16": ("Kasia", "Noor", "Linda", 1),
    "D17": ("Aidan", "Ray", "Linda", 1),
    "D18": ("Aidan", "Ray", "Linda", 1),
}
HUB = {
    "D1": ("Jonas", "Carmen", "Linda", 1),
    "D2": ("Jonas", "Anjali", "Kasia", 1),
    "D3": ("Imani", "Tomas", "Jonas", 1),
    "D4": ("Jonas", "Anjali", "Aidan", 1),
    "D5": ("Noor", "Ray", "Jonas", 1),
    "D6": ("Noor", "Ray", "Linda", 1),
    "D7": ("Anjali", "Jonas", "Aidan", 1),
    "D8": ("Anjali", "Ray", "Imani", 1),
    "D9": ("Imani", "Tomas", "Anjali", 1),
    "D10": ("Tomas", "Imani", "Anjali", 1),
    "D11": ("Erik", "Ray", "Martin", 1),
    "D12": ("Erik", "Ray", "Aidan", 1),
    "D13": ("Ray", "Erik", "Carmen", 1),
    "D14": ("Carmen", "Aidan", "Linda", 1),
    "D15": ("Kasia", "Noor", "Linda", 1),
    "D16": ("Noor", "Kasia", "Aidan", 1),
    "D17": ("Aidan", "Noor", "Linda", 1),
    "D18": ("Aidan", "Ray", "Linda", 1),
}
SHAPES = dict(asis=ASIS, central=CENTRAL, embedded=EMBEDDED, hub=HUB)
LABEL = dict(
    asis="as is, January 2029",
    central="central hub",
    embedded="embedded in domains",
    hub="hub, stewards and a field engineer",
)


def load(shape):
    """Minutes a month each person carries in a shape. The vendor
    delivery lead carries his duties until he leaves."""
    out = {p.name: 0 for p in PEOPLE}
    for did, (doer, dep, acc, copies) in SHAPES[shape].items():
        if doer is None:
            continue
        out[doer] += duty_minutes(DUTY[did]) * copies
    return out


def percent(shape, who):
    a = BY_NAME[who].allot
    return None if a == 0 else 100 * load(shape)[who] / a


def sole_holders(level=3):
    """Skills held at a level by exactly one internal person."""
    return {
        s: n[0] for s, n in skill_holders(level).items() if len(n) == 1
    }


def after_luc(shape):
    """Duties whose doer is the vendor lead, or whose only name is
    gone, once he has left."""
    return sorted(
        d
        for d, (doer, dep, acc, c) in SHAPES[shape].items()
        if doer == "Luc" or acc == "Luc"
    )


def departure(shape, who):
    """Loads after one person leaves and each of their duties goes to
    its deputy; also the duties left with nobody."""
    out = {p.name: 0 for p in PEOPLE}
    lost = []
    for did, (doer, dep, acc, copies) in SHAPES[shape].items():
        if doer is None:
            continue
        if doer == who:
            doer = dep
        if doer is None:
            lost.append(did)
            continue
        out[doer] += duty_minutes(DUTY[did]) * copies
    return out, lost


def worst_departure(shape):
    """The single departure that leaves the highest share of anyone's
    allotment: (leaver, who carries it, percent, duties lost)."""
    worst = None
    for who in INTERNAL:
        ld, lost = departure(shape, who)
        for n in INTERNAL:
            a = BY_NAME[n].allot
            pc = 100 * ld[n] / a
            if worst is None or pc > worst[2]:
                worst = (who, n, pc, len(lost))
    return worst


def overloaded(shape):
    ld = load(shape)
    return sorted(
        (n for n in INTERNAL if ld[n] > BY_NAME[n].allot),
        key=lambda n: -ld[n] / BY_NAME[n].allot,
    )


def unowned(shape):
    return sorted(
        d for d, (doer, *_r) in SHAPES[shape].items() if doer is None
    )


def single_points(shape):
    return sorted(
        d
        for d, (doer, dep, acc, c) in SHAPES[shape].items()
        if doer and dep is None
    )


def self_accepted(shape):
    return sorted(
        (
            d
            for d, (doer, dep, acc, c) in SHAPES[shape].items()
            if DUTY[d].indep and doer is not None and doer == acc
        ),
        key=lambda d: int(d[1:]),
    )


def handoffs(shape):
    n = 0
    for d, (doer, dep, acc, c) in SHAPES[shape].items():
        if doer and acc and doer != acc:
            if BY_NAME[doer].unit != BY_NAME[acc].unit:
                n += 1
    return n


def unskilled(shape, level=2):
    """Duties whose doer or deputy lacks the skill at the level."""
    out = []
    for d, (doer, dep, acc, c) in SHAPES[shape].items():
        k = SKILLS.index(DUTY[d].skill)
        for who in (doer, dep):
            if who and BY_NAME[who].skills[k] < level:
                out.append((d, who))
    return sorted(out)


def shape_row(shape):
    return dict(
        shape=shape,
        minutes=sum(
            duty_minutes(DUTY[d]) * c
            for d, (doer, _x, _y, c) in SHAPES[shape].items()
            if doer
        ),
        overloaded=len(overloaded(shape)),
        unowned=len(unowned(shape)),
        orphaned=len(after_luc(shape)),
        single=len(single_points(shape)),
        self_accepted=len(self_accepted(shape)),
        handoffs=handoffs(shape),
        unskilled=len(unskilled(shape)),
    )


def skill_holders(level=2):
    """For each skill, the internal people at or above a level."""
    out = {}
    for k, s in enumerate(SKILLS):
        out[s] = [
            p.name
            for p in PEOPLE
            if p.unit != "vendor" and p.skills[k] >= level
        ]
    return out


# ------------------------------------------------ 5. role cards
ROLES = (
    ("hub lead", ("Aidan",)),
    ("evaluation lead", ("Jonas",)),
    ("semantic-layer engineer", ("Anjali",)),
    ("domain steward", ("Imani", "Tomas")),
    ("forward-deployed engineer", ("Noor",)),
)


def role_cards():
    """Each role's duties as the hub shape assigns them to its holder
    or the holder's deputy, with the minutes a month."""
    out = []
    for title, who in ROLES:
        mine = sorted(
            (d for d, (doer, *_r) in HUB.items() if doer in who),
            key=lambda d: int(d[1:]),
        )
        out.append(
            (title, who, mine, sum(duty_minutes(DUTY[d]) for d in mine))
        )
    return out


# ------------------------------------------------ 6. the postings
# Four postings saved on 2026-12-11. Each tuple is a phrase that is
# in the saved text (checked by tests) and the duty it names.
POSTINGS = (
    (
        "semantic layer lead (Oracle Health)",
        "post_oracle_semantic.txt",
        (
            ("certification and validation workflows", "D8"),
            ("business glossary", "D9"),
            ("change-management practices", "D8"),
        ),
    ),
    (
        "analytics engineer, semantic layer (Cloaked)",
        "post_cloaked_ae.txt",
        (
            ("certified metrics", "D8"),
            ("conflicting metric definitions", "D9"),
        ),
    ),
    (
        "AI data engineer III (SIXT)",
        "post_sixt_aide.txt",
        (
            ("evaluation pipelines", "D4"),
            ("business glossaries", "D9"),
            ("agent-ready", "D9"),
        ),
    ),
    (
        "staff analytics engineer, semantic layer and AI (staffing agency)",
        "post_mondo_staff_ae.txt",
        (("standardizing business definitions", "D9"),),
    ),
)


def posting_duties():
    named = {}
    for label, _f, ph in POSTINGS:
        named[label] = sorted({d for _p, d in ph})
    return named


def duties_named():
    return sorted(
        {d for _l, _f, ph in POSTINGS for _p, d in ph},
        key=lambda d: int(d[1:]),
    )


METHOD = tuple(f"D{i}" for i in range(1, 11))  # the method's own


def duties_left_out():
    named = set(duties_named())
    return [d for d in METHOD if d not in named]


def phrase_in_text(fname, phrase):
    t = (RESEARCH / fname).read_text()
    norm = lambda s: re.sub(
        r"\s+", " ", s.replace("\u2019", "'")
    ).lower()
    return norm(phrase) in norm(t)


# Phrases a posting would need to use for a duty to count as named.
TAGS = {
    "D1": ("never-list", "never list", "prohibited actions"),
    "D2": ("definition of ready", "ready check", "acceptance criteria"),
    "D3": ("held-out", "golden set", "labelled questions"),
    "D4": ("evaluation pipeline", "evals", "benchmark"),
    "D5": ("vendor settings", "tool permissions"),
    "D6": ("exit test", "exit plan", "portability"),
    "D7": ("decision log", "audit trail", "register"),
    "D8": ("certified metric", "certification", "metric governance"),
    "D9": ("glossary", "business definitions", "ontology"),
    "D10": ("steward", "review queue", "human in the loop"),
}


def tag(text):
    low = text.lower()
    return sorted(
        (d for d, ps in TAGS.items() if any(p in low for p in ps)),
        key=lambda d: int(d[1:]),
    )


# ------------------------------------------------ 7. the market
# Figures read from Incumbently on 2026-12-11 (data to 2026-11-23).
MARKET = dict(
    prompt_per_100k=319.0,
    context_per_100k=68.8,
    stated_ratio=4.6,
    stated_growth=7.6,
    meta_of_recent=(263, 1000),
    data_family_share=8,
    fde_now=40.7,
    fde_year_ago=5.1,
    fde_stated=7.9,
    de_now=210.0,
    de_year_ago=221.0,
    de_stated_change=-5,
)


def market_checks(m=MARKET):
    ratio = m["prompt_per_100k"] / m["context_per_100k"]
    meta = 100 * m["meta_of_recent"][0] / m["meta_of_recent"][1]
    fde = m["fde_now"] / m["fde_year_ago"]
    de = 100 * (m["de_now"] - m["de_year_ago"]) / m["de_year_ago"]
    share = 100 * m["fde_now"] / m["de_now"]
    return dict(
        ratio=round(ratio, 2),
        ratio_ok=round(ratio, 1) == m["stated_ratio"],
        meta_pct=round(meta, 1),
        fde=round(fde, 2),
        fde_ok=round(fde, 1) == m["fde_stated"],
        de_change=round(de, 1),
        de_ok=round(de) == m["de_stated_change"],
        fde_share_of_de=round(share),
    )


# ------------------------------------------------ 8. a survey claim
def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def survey(share, n, z=1.96):
    k = round(share * n)
    lo, hi = wilson(k, n, z)
    return k, lo, hi


def hiring_share(have=0.73, open_among_rest=0.33):
    """The share of all respondents with an open posting for the
    role, if both percentages are of respondents."""
    return (1 - have) * open_among_rest


# ------------------------------------------------ 9. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def ledger_digest():
    return P.digest([(d.id, duty_minutes(d)) for d in DUTIES])


def register51():
    """Westbrook's 59 lines, then four: the duty ledger drawn, the
    hub shape allowed, the steward policy fixed, the role cards
    signed. Lines 60 to 63."""
    es = Z.register49()
    es = _line(
        es,
        ALLOT_DATE,
        f"duty ledger drawn: {len(DUTIES)} duties, "
        f"{total_minutes()} minutes a month",
        ledger_digest(),
    )
    es = _line(
        es,
        SHAPE_DATE,
        "team shape allowed: hub, stewards and a field engineer",
        P.digest(HUB),
    )
    es = _line(
        es,
        QUEUE_DATE,
        "steward policy fixed: triage at "
        f"{AUTO_AT}, a sample of {Z.sample_needed(FAULT)} of the rest",
        P.digest(queue("triage")),
    )
    es = _line(
        es,
        ROLES_DATE,
        f"role cards signed: {len(ROLES)} roles, each duty with a "
        "named deputy and an acceptor who is not the doer",
        P.digest(ROLES),
    )
    return es


def next_retest():
    return Z.next_retest()
