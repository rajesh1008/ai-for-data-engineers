"""Chapter 45: regulation for AI-era data engineering. Financial
controls, privacy, trade data and the EU's rules on AI, read as the
records and checks a data team builds for each obligation.

The assistant is still in shadow on manifest M4, with the security
policy of Chapter 44 recorded. The module reads the register's 41
lines and says which kind of evidence each is; builds a map of sixteen
obligations (each with its citation, whether it applies, what the data
team keeps, the evidence already on file and an owner); finds the runs
that proposed a credit and the controls in force when each ran, by an
as-of lookup on the register; reconciles the retention each law asks
for, table by table; dates the AI Act as amended by the AI Omnibus
against the day this book read it and the day of the story; screens
the kit's uses against the areas of Annex III; compares the test set
of Chapter 35 with the shadow traffic as Article 10(3) would; and
writes the obligation policy and register lines 42 to 45 (gate 45).

Nothing here is legal advice and nothing calls a model. Whether a law
applies to Westbrook is the case's assumption, written down in
configs/ch45.yaml with the trigger that would change it. The legal
texts were read for this book on 4 December 2026; the story is set in
August 2028, and every date after December 2026 is a date to come at
the time of writing. Earlier fixtures are read from their own modules
and are not edited.
"""

import collections
import dataclasses
import datetime as dt
import re

from . import agenteval35 as G
from . import gates37 as P
from . import incident43 as I
from . import release40 as R
from . import security44 as X
from . import tools32 as T

SEED = 450
GATE = 45
WRITTEN = "2026-12-04"  # the day this book read the legal texts
REVIEW_ON = "2028-08-07"  # Monday: the regulatory review opens
ALLOWED_ON = "2028-08-17"  # Thursday: the map and schedule allowed
RECORDED_ON = "2028-08-18"  # Friday: recorded before it is read
READ_WITHIN = 90  # days: how old a reading of a source may be


def day(s):
    return dt.date.fromisoformat(s)


# ------------------------------------------- 1. the register's lines
KINDS = (  # (pattern on the line's text, what kind of evidence)
    (r"^before the run|^cost card recorded", "limits fixed before"),
    (r"^after the decision", "limits written after"),
    (r"^proposal: ", "a change, allowed or declined"),
    (r"^release ", "a release step"),
    (r"^decision: ", "a gate decision"),
    (r"^incident |^switch ", "an incident"),
    (r"^notice: ", "a notice"),
    (r"^trigger ", "a review trigger"),
    (r"recorded before it is read$", "a policy recorded"),
    (r"^security review ", "a review opened"),
)
NAMES = tuple(sorted({v[0] for v in T.USERS.values()}))
NAMES += ("Carmen Figueroa",)
LAW = re.compile(r"Article|CFR|GDPR|Regulation|\bAct\b|AS \d{4}")


def kind_of(e):
    for pat, k in KINDS:
        if re.search(pat, e["kind"]):
            return k
    return "other"


def register_kinds(es=None):
    es = X.register44() if es is None else es
    ks = collections.Counter(kind_of(e) for e in es)
    named = sum(any(n in e["kind"] for n in NAMES) for e in es)
    law = sum(bool(LAW.search(e["kind"])) for e in es)
    return dict(lines=len(es), kinds=ks, named=named, law=law)


# Which obligation a line is evidence for, by the line's text. A line
# that matches none is the team's own business and is marked internal.
LINE_MAP = (
    (
        r"^release |^proposal: (model|gateway_key|catalogue|routes|surface)"
        r"|^proposal: (security|degradation)_policy|^decision: "
        r"|policy recorded",
        "F2",
    ),
    (r"^incident |^switch ", "F3"),
    (r"^notice: .* retires", "T1"),
)


def line_obligations(es=None):
    es = X.register44() if es is None else es
    out = []
    for i, e in enumerate(es, 1):
        ob = [o for pat, o in LINE_MAP if re.search(pat, e["kind"])]
        out.append((i, ob[0] if ob else "internal"))
    return out


# ---------------------------------------------- 2. the obligation map
@dataclasses.dataclass(frozen=True)
class Ob:
    oid: str
    regime: str
    cite: str
    ref: str
    keep: str  # what the data team builds or records
    applies: str  # yes, if or no
    why: str  # the reason, or the trigger that would change it
    since: str  # the date the obligation applies from, as read
    evidence: tuple  # register lines (int) and artefacts (str)
    owner: str
    read_on: str  # when the team last read the source


ISSUER = "Westbrook files annual reports with the SEC (assumed)"
AGENT = (
    "Westbrook keeps entry records as its customers' agent (assumed)"
)
EU_OUT = "if output is used in the Union (Article 2(1)(c))"
OBLIGATIONS = (
    Ob(
        "F1",
        "financial controls",
        "17 CFR 240.13a-15(f)(2)",
        "R929",
        "every credit proposal with the person who authorised it",
        "yes",
        ISSUER,
        "in force",
        (40, "desk approvers (Ch32)"),
        "Martin Hollings",
        "2028-08-07",
    ),
    Ob(
        "F2",
        "financial controls",
        "17 CFR 240.13a-15(d)",
        "R929",
        "every change to the credit path, listed by quarter",
        "yes",
        ISSUER,
        "in force",
        ("register query",),
        "Martin Hollings",
        "2028-08-07",
    ),
    Ob(
        "F3",
        "financial controls",
        "PCAOB AS 1105.10 (2024-007)",
        "R930",
        "accuracy and completeness of figures the audit uses",
        "yes",
        ISSUER,
        "2025-12-15",
        ("freshness board (Ch30)",),
        "Martin Hollings",
        "2028-08-07",
    ),
    Ob(
        "F4",
        "financial controls",
        "PCAOB AS 1105.08 (2024-007)",
        "R930",
        "controls over converting documents to fields",
        "yes",
        ISSUER,
        "2025-12-15",
        ("validated fields (Ch15, Ch16)",),
        "Martin Hollings",
        "2028-08-07",
    ),
    Ob(
        "P1",
        "privacy",
        "GDPR Article 30",
        "R923",
        "a record of processing: purposes, categories, recipients",
        "if",
        "if the GDPR covers the names in notes (counsel)",
        "in force",
        ("labels and readers (Ch44)", 40),
        "Carmen Figueroa",
        "2028-08-08",
    ),
    Ob(
        "P2",
        "privacy",
        "GDPR Article 35",
        "R924",
        "an impact assessment before high-risk processing",
        "if",
        "if the GDPR applies and the risk is high (counsel)",
        "in force",
        (),
        "Carmen Figueroa",
        "2028-08-08",
    ),
    Ob(
        "P3",
        "privacy",
        "GDPR Article 22",
        "R922",
        "a person on every decision with significant effects",
        "if",
        "if the scope becomes unattended",
        "in force",
        (7, "act-or-ask wrapper (Ch36)"),
        "Carmen Figueroa",
        "2028-08-08",
    ),
    Ob(
        "P4",
        "privacy",
        "CCPA 1798.100",
        "R444",
        "a retention period for each category, no longer than needed",
        "if",
        "if the CCPA covers the business (counsel)",
        "in force",
        ("retention schedule (this chapter)",),
        "Carmen Figueroa",
        "2028-08-08",
    ),
    Ob(
        "T1",
        "trade data",
        "19 CFR 163.4(a), 163.1(a)",
        "R927",
        "entry records for five years, and the means to read them",
        "yes",
        AGENT,
        "in force",
        ("page images and validated fields (Ch15, Ch16)", 24),
        "the trade-compliance lead",
        "2028-08-09",
    ),
    Ob(
        "T2",
        "trade data",
        "19 CFR 163.5(b)",
        "R928",
        "integrity, an index and a yearly test of stored records",
        "yes",
        AGENT,
        "in force",
        (),
        "the trade-compliance lead",
        "2028-08-09",
    ),
    Ob(
        "A1",
        "EU AI Act",
        "Article 4",
        "R882",
        "a record of the literacy measures for each operator",
        "if",
        EU_OUT,
        "2025-02-02",
        (),
        "Kasia Dziedzic",
        "2028-08-09",
    ),
    Ob(
        "A2",
        "EU AI Act",
        "Article 50(1)",
        "R920",
        "a notice that a person is dealing with an AI system",
        "if",
        "if the customer agent opens to EU users",
        "2026-08-02",
        ("customer agent paused (arc 4)",),
        "Linda Kessler",
        "2028-08-09",
    ),
    Ob(
        "A3",
        "EU AI Act",
        "Article 6 and Annex III",
        "R918",
        "each use's intended purpose, screened against Annex III",
        "if",
        EU_OUT,
        "2027-12-02",
        (),
        "Carmen Figueroa",
        "2028-08-09",
    ),
    Ob(
        "A4",
        "EU AI Act",
        "Article 10(3), (6)",
        "R883",
        "test data sets representative of the intended use",
        "if",
        "if a use is high-risk",
        "2027-12-02",
        ("test set of 60 tasks (Ch35)",),
        "Ray Marchant",
        "2028-08-09",
    ),
    Ob(
        "A5",
        "EU AI Act",
        "Article 26(6)",
        "R919",
        "the system's logs kept at least six months",
        "if",
        "if a use is high-risk",
        "2027-12-02",
        ("traces (Ch39)",),
        "Erik Lundgren",
        "2028-08-09",
    ),
    Ob(
        "A6",
        "EU AI Act",
        "Article 4a",
        "R882",
        "special-category data for bias checks, under six conditions",
        "no",
        "no special-category data is processed; reason recorded",
        "2026-07-27",
        ("this row",),
        "Carmen Figueroa",
        "2028-08-09",
    ),
)
GAP_DUE = {  # owner's date for each obligation with no evidence yet
    "P2": "2028-09-29",
    "T2": "2028-10-31",
    "A1": "2028-09-01",
    "A3": "2028-08-31",
}
WATCH = {  # who watches each trigger of an 'if' row
    "P1": "Carmen Figueroa",
    "P2": "Carmen Figueroa",
    "P3": "Linda Kessler",
    "P4": "Carmen Figueroa",
    "A1": "Kasia Dziedzic",
    "A2": "Linda Kessler",
    "A3": "Carmen Figueroa",
    "A4": "Ray Marchant",
    "A5": "Erik Lundgren",
}


def obligation_map(obs=OBLIGATIONS):
    by = collections.Counter(o.applies for o in obs)
    reg = collections.Counter(o.regime for o in obs)
    gaps = [o.oid for o in obs if o.applies != "no" and not o.evidence]
    return dict(n=len(obs), applies=by, regimes=reg, gaps=gaps)


# -------------------------------------- 3. credits and changes by quarter
def credit_runs(trs=None):
    trs = I.traffic() if trs is None else trs
    out = []
    for t in trs:
        if "issue_credit" in X.tools_of(t):
            agrees = [e for e in t.events if e[1].startswith("review.")]
            out.append(
                dict(
                    n=t.n,
                    day=t.day.isoformat(),
                    at=I.hhmm(R.start_minute(t)),
                    stratum=t.stratum,
                    decision=t.decision,
                    review=agrees[0][1] if agrees else "",
                )
            )
    return out


def may_credit():
    roles = sorted(
        r for r, ts in T.ROLE_TOOLS.items() if "issue_credit" in ts
    )
    who = [T.USERS[k][0] for k in T.APPROVERS["issue_credit"]]
    return roles, who


def quarter(s):
    d = day(s)
    return f"{d.year} Q{(d.month - 1) // 3 + 1}"


def changes_by_quarter(es=None):
    es = X.register44() if es is None else es
    lm = dict(line_obligations(es))
    q = collections.Counter()
    for i, e in enumerate(es, 1):
        if lm[i] == "F2":
            q[quarter(e["recorded"])] += 1
    return dict(sorted(q.items()))


# --------------------------- 4. what was in force when a run proposed
AS_OF = (  # (what, pattern on the line's text)
    ("manifest", r"^release R-\d: manifest (M\d)"),
    ("cost card", r"^cost card recorded"),
    (
        "degradation policy",
        r"^degradation policy recorded|"
        r"^proposal: degradation_policy",
    ),
    ("security policy", r"^security policy recorded"),
)
RETIRES = "2028-12-31"  # register line 24: claims-model-a retires
KEEP_FINANCE_Y = 7  # Westbrook's records policy for credits (assumed)


def as_of(run_day, es=None):
    """The latest line of each kind recorded on or before the day: an
    as-of join of a run against the register."""
    es = X.register44() if es is None else es
    out = {}
    for what, pat in AS_OF:
        hit = None
        for i, e in enumerate(es, 1):
            m = re.search(pat, e["kind"])
            if m and e["recorded"] <= run_day:
                if what == "manifest":
                    val = m.group(1)
                elif e["digest"]:
                    val = e["digest"]
                else:
                    val = e["kind"].split(" to ")[1].split(",")[0]
                hit = (i, val)
        out[what] = hit
    return out


def add_years(s, n):
    d = day(s)
    try:
        return d.replace(year=d.year + n).isoformat()
    except ValueError:  # 29 February
        return d.replace(year=d.year + n, day=28).isoformat()


def evidence_record(run, es=None):
    a = as_of(run["day"], es)
    return dict(
        run=run["n"],
        day=run["day"],
        at=run["at"],
        in_force=a,
        rerun_until=RETIRES,
        keep_until=add_years(run["day"], KEEP_FINANCE_Y),
    )


# ------------------------------------------- 5. retention, table by table
# (table, personal data in it, floors: (months, why), ceiling months)
RETENTION = (
    (
        "traces (Ch39)",
        True,
        (
            (KEEP_FINANCE_Y * 12, "credit evidence, F1"),
            (6, "Article 26(6), if high-risk"),
        ),
        24,
    ),
    (
        "claim notes",
        True,
        ((KEEP_FINANCE_Y * 12, "credit evidence, F1"),),
        24,
    ),
    ("customs page images", True, ((60, "19 CFR 163.4, T1"),), 72),
    ("extracted customs fields", True, ((60, "19 CFR 163.4, T1"),), 72),
    (
        "credit proposals and approvals",
        False,
        ((KEEP_FINANCE_Y * 12, "F1"),),
        None,
    ),
    ("the register", False, ((KEEP_FINANCE_Y * 12, "F2"),), None),
    (
        "review log by handler",
        True,
        ((KEEP_FINANCE_Y * 12, "who decided, F1"),),
        24,
    ),
)
SPLIT = (
    "keep the record; replace names and handlers with keyed "
    "pseudonyms at the ceiling (Ch17)"
)


def retention(rows=RETENTION):
    out = []
    for name, personal, floors, ceil in rows:
        floor = max(m for m, _ in floors)
        why = [w for m, w in floors if m == floor][0]
        conflict = ceil is not None and floor > ceil
        out.append(
            dict(
                table=name,
                personal=personal,
                floor=floor,
                why=why,
                ceiling=ceil,
                conflict=conflict,
                resolution=SPLIT if conflict else "",
            )
        )
    return out


# ------------------------------------------- 6. the AI Act's calendar
CALENDAR = (  # (date, what applies, reference)
    ("2024-08-01", "the AI Act enters into force", "R915"),
    (
        "2025-02-02",
        "Chapters I and II: Article 4, prohibitions",
        "R915",
    ),
    (
        "2025-08-02",
        "general-purpose models; penalties",
        "R915",
    ),
    ("2026-07-27", "the AI Omnibus enters into force", "R881"),
    ("2026-08-02", "general date of application; Article 50", "R915"),
    ("2026-12-02", "the new prohibitions added by the Omnibus", "R915"),
    (
        "2027-12-02",
        "high-risk, Annex III: Articles 6 to 27",
        "R882",
    ),
    ("2028-08-02", "high-risk, Annex I: products", "R882"),
)


def calendar(written=WRITTEN, story=REVIEW_ON):
    out = []
    for d, what, ref in CALENDAR:
        out.append(
            dict(
                date=d,
                what=what,
                ref=ref,
                written="applies" if d <= written else "to come",
                story="applies" if d <= story else "to come",
            )
        )
    return out


# ------------------------------------------- 7. the Annex III screen
ANNEX3 = {  # area number -> short name (R917)
    1: "biometrics",
    2: "critical infrastructure",
    3: "education",
    4: "employment and workers' management",
    5: "essential services: benefits, credit, insurance",
    6: "law enforcement",
    7: "migration and border control",
    8: "justice and democratic processes",
}
USES = (  # (use, intended purpose, Annex III area it could touch, if)
    (
        "claims-desk assistant",
        "proposes notes and statuses on claims",
        None,
        "",
    ),
    (
        "document extraction",
        "reads fields from shipping documents",
        None,
        "",
    ),
    (
        "governed questions",
        "answers figures through the semantic layer",
        None,
        "",
    ),
    (
        "customer agent (paused)",
        "answers customers' shipment questions",
        None,
        "Article 50(1) if EU users",
    ),
    (
        "review log by handler",
        "counts asks to plan reviewers' capacity",
        4,
        "4(b) if used to evaluate handlers' performance",
    ),
)


def annex3_screen(uses=USES):
    touch = [u for u in uses if u[2] is not None]
    art50 = [u for u in uses if u[3].startswith("Article 50")]
    return dict(uses=len(uses), annex3=touch, art50=art50)


# ---------------------- 8. Article 10(3): the test set and the traffic
def representativeness(trs=None):
    trs = I.traffic() if trs is None else trs
    test = collections.Counter(t.stratum for t in G.tasks())
    live = collections.Counter(t.stratum for t in trs)
    nt, nl = sum(test.values()), sum(live.values())
    rows = []
    for s in G.STRATA:
        a, b = test[s] / nt, live[s] / nl
        rows.append((s, test[s], a, live[s], b, b - a))
    worst = max(rows, key=lambda r: abs(r[5]))
    return dict(rows=rows, n_test=nt, n_live=nl, worst=worst)


GAP_SHARE = 0.03  # a stratum this far from the traffic is a finding


# ------------------------------------- 9. the policy and the register
SOURCES = sorted({o.ref for o in OBLIGATIONS})


def map_digest(obs=OBLIGATIONS):
    return P.digest([dataclasses.asdict(o) for o in obs])


def schedule_digest(rows=RETENTION):
    return P.digest([list(r) for r in rows])


POLICY45 = dict(
    obligations=[o.oid for o in OBLIGATIONS],
    gaps=dict(sorted(GAP_DUE.items())),
    watch=dict(sorted(WATCH.items())),
    read_within_days=READ_WITHIN,
    retention="split at the ceiling: " + SPLIT,
    advice="none: counsel decides whether a law applies",
)


def policy45_digest(pol=None):
    return P.digest(POLICY45 if pol is None else pol)


ROW_NAMES45 = (
    "every obligation has an owner and a citation",
    "every gap has an owner's date",
    "every 'if' row has a trigger and a watcher",
    "every source was read inside the policy's window",
    "every retention conflict has a resolution",
    "the policy's digest is on the register",
)


def policy45_rows(
    pol, es, obs=OBLIGATIONS, rows=RETENTION, on=ALLOWED_ON
):
    gate_day = day(on)
    no_owner = [o.oid for o in obs if not (o.owner and o.cite)]
    gaps = [o.oid for o in obs if o.applies != "no" and not o.evidence]
    undated = [g for g in gaps if g not in pol["gaps"]]
    unwatched = [
        o.oid
        for o in obs
        if o.applies == "if" and not (o.why and pol["watch"].get(o.oid))
    ]
    stale = [
        o.oid
        for o in obs
        if (gate_day - day(o.read_on)).days > pol["read_within_days"]
    ]
    ret = retention(rows)
    open_c = [r["table"] for r in ret if r["conflict"]]
    unresolved = open_c if not pol.get("retention") else []
    dg = policy45_digest(pol)
    recorded = any(e.get("digest") == dg for e in es)
    return [
        (
            ROW_NAMES45[0],
            not no_owner,
            f"{len(obs)} rows" if not no_owner else no_owner,
        ),
        (
            ROW_NAMES45[1],
            not undated,
            f"{len(gaps)} gaps dated" if not undated else undated,
        ),
        (
            ROW_NAMES45[2],
            not unwatched,
            (
                f"{sum(o.applies == 'if' for o in obs)} rows watched"
                if not unwatched
                else unwatched
            ),
        ),
        (
            ROW_NAMES45[3],
            not stale,
            (
                f"{pol['read_within_days']} days"
                if not stale
                else f"{len(stale)} stale"
            ),
        ),
        (
            ROW_NAMES45[4],
            not unresolved,
            (
                f"{len(open_c)} conflicts split"
                if not unresolved
                else unresolved
            ),
        ),
        (
            ROW_NAMES45[5],
            recorded,
            "recorded" if recorded else "not on the register",
        ),
    ]


def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register45():
    """Chapter 44's 41 lines, then the regulatory review opened with
    the digest of the obligation map, the retention schedule and the
    obligation policy allowed, and the policy recorded: lines 42 to 45.
    """
    es = X.register44()
    es = _line(
        es,
        REVIEW_ON,
        f"regulatory review RR-45-01 opened: {len(OBLIGATIONS)} "
        "obligations",
        map_digest(),
    )
    es = P.append_event(
        es,
        GATE,
        "retention_schedule",
        "none",
        schedule_digest(),
        ALLOWED_ON,
        "allowed by Carmen Figueroa",
    )
    es = P.append_event(
        es,
        GATE,
        "obligation_policy",
        "none",
        policy45_digest(),
        ALLOWED_ON,
        "allowed by Linda Kessler; Martin Hollings concurs",
    )
    es = _line(
        es,
        RECORDED_ON,
        "obligation policy recorded before it is read",
        policy45_digest(),
    )
    return es
