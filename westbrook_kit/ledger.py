"""The Claim-Status Ledger (Chapter 5): claims, statuses, evidence, owners, and the board-pack check.

Three parts, all deterministic and synthetic:

1. The week of proofs of delivery behind Brightline's "90.4% straight-through" (two sites, 20 to 24
   April 2026). Each record is an outcome, not a model call: whether the scan reached the reader,
   which fields were routed to a person, and whether each value was right, as later resolved by the
   exception clerks and the keyers' audit sample. The counts are planted so that the chapter's
   numbers are exact; nothing here measures any model.
2. The ledger: claims as they appeared on slide 14 of the board-pack draft, the evidence behind each,
   the status the evidence supports, and the legal moves between statuses.
3. The board-pack check: rules a figure must pass before it may appear in a board pack.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from datetime import date

# ---------------------------------------------------------------- 1. the week behind the 90%

SITES = {"CHI11": "Chicago South", "JOL": "Joliet"}
WEEK = ("2026-04-20", "2026-04-24")
DET_FIELDS = ("pod_number", "shipment_ref")          # read by OCR and layout rules, checked by exact TMS lookup
MODEL_FIELDS = ("delivery_date", "received_by")       # handwritten; read by the configured model, then checked
FIELDS = DET_FIELDS + MODEL_FIELDS

# Planted counts for the week (synthetic). Per site: scanned, rejected before the reader by reason,
# documents with one routed field, documents with two routed fields.
WEEK_COUNTS = {
    "CHI11": dict(scanned=1600, illegible=38, not_pod=26, routed_one=112, routed_two=20),
    "JOL": dict(scanned=1000, illegible=23, not_pod=17, routed_one=93, routed_two=15),
}
# Routed fields by field across both sites (275 in all), and how many routed model fields the
# clerks found wrong (the rest were right and routed anyway, e.g. a TMS event recorded late).
ROUTED_BY_FIELD = {"pod_number": 9, "shipment_ref": 13, "delivery_date": 118, "received_by": 135}
ROUTED_MODEL_WRONG = {"delivery_date": 74, "received_by": 86}
# Accepted fields that were wrong (found later by full reconciliation), by rank among the
# straight-through PODs in scan order. Rank 1010 falls in the keyers' 10% audit sample.
ACCEPTED_WRONG_AT = {3: "received_by", 217: "received_by", 455: "delivery_date", 601: "received_by",
                     888: "received_by", 1010: "received_by", 1213: "received_by", 1499: "received_by",
                     1702: "delivery_date", 1955: "received_by", 2101: "received_by"}
AUDIT_EVERY = 10          # keyers re-key every tenth straight-through POD, in scan order

# Westbrook volumes (Chapter 2, money.py): documents a month by type and median keying minutes.
DOCS_PER_MONTH = 120_000
PODS_PER_MONTH = 52_000
POD_KEYING_MIN = 0.52
KEYING_HOURS_A_YEAR = 20_428


@dataclass
class FieldOutcome:
    route: str            # "accepted" or "routed"
    right: bool           # the value the reader proposed was right


@dataclass
class PodRecord:
    seq: int
    site: str
    rejected: str = ""    # "" if it reached the reader, else the reason
    fields: dict = field(default_factory=dict)

    @property
    def straight_through(self):
        return not self.rejected and all(f.route == "accepted" for f in self.fields.values())


def build_week(seed=5):
    """The 2,600 POD scans of the week, in scan order. Deterministic."""
    recs = []
    plan = []   # (site, kind) where kind is reject reason, "one", "two" or "clean"
    for site, c in WEEK_COUNTS.items():
        plan += [(site, "illegible")] * c["illegible"] + [(site, "not a POD")] * c["not_pod"]
        plan += [(site, "one")] * c["routed_one"] + [(site, "two")] * c["routed_two"]
        clean = c["scanned"] - c["illegible"] - c["not_pod"] - c["routed_one"] - c["routed_two"]
        plan += [(site, "clean")] * clean
    rng = random.Random(seed)
    rng.shuffle(plan)
    # routed field slots, in a fixed order, handed out to the documents that route
    slots = []
    for f, n in ROUTED_BY_FIELD.items():
        wrong = ROUTED_MODEL_WRONG.get(f, n)          # every routed deterministic field was a misread
        slots += [(f, False)] * wrong + [(f, True)] * (n - wrong)
    rng.shuffle(slots)
    it = iter(slots)
    for i, (site, kind) in enumerate(plan):
        r = PodRecord(seq=i + 1, site=site)
        if kind in ("illegible", "not a POD"):
            r.rejected = kind
        else:
            r.fields = {f: FieldOutcome("accepted", True) for f in FIELDS}
            k = {"one": 1, "two": 2}.get(kind, 0)
            taken = []
            while len(taken) < k:
                f, ok = next(it)
                if f in taken:                         # a document cannot route the same field twice
                    slots.append((f, ok)); it = iter(list(it) + [(f, ok)]); continue
                taken.append(f)
                r.fields[f] = FieldOutcome("routed", ok)
        recs.append(r)
    stp = [r for r in recs if r.straight_through]
    for rank, f in ACCEPTED_WRONG_AT.items():
        stp[rank].fields[f] = FieldOutcome("accepted", False)
    return recs


def audit_sample(recs):
    """The keyers' audit: every tenth straight-through POD in scan order (ranks 0, 10, 20, ...)."""
    stp = [r for r in recs if r.straight_through]
    return [r for i, r in enumerate(stp) if i % AUDIT_EVERY == 0]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def zero_error_upper(n, conf=0.95):
    """Exact one-sided upper bound on an error rate when n items show no errors (about 3/n)."""
    return 1 - (1 - conf) ** (1 / n)


def audit_needed(max_error, conf=0.95):
    """Error-free audited items needed before the one-sided upper bound falls to max_error."""
    return math.ceil(math.log(1 - conf) / math.log(1 - max_error))


def definitions(recs, site=None):
    """Eight true numbers from the same week. Returns (label, numerator, denominator)."""
    rs = [r for r in recs if site is None or r.site == site]
    read = [r for r in rs if not r.rejected]
    stp = [r for r in read if r.straight_through]
    fields = [f for r in read for f in r.fields.values()]
    mfields = [r.fields[f] for r in read for f in MODEL_FIELDS]
    aud = [r for r in audit_sample(recs) if site is None or r.site == site]
    aud_m = [r.fields[f] for r in aud for f in MODEL_FIELDS]
    weeks = 52 / 12
    docs_week = DOCS_PER_MONTH / weeks
    pods_week = PODS_PER_MONTH / weeks
    keying_min_week = KEYING_HOURS_A_YEAR * 60 / 52
    return [
        ("A Brightline status report: PODs with no field routed / PODs that reached the reader", len(stp), len(read)),
        ("B PODs with no field routed / PODs scanned", len(stp), len(rs)),
        ("C fields accepted by the checks / fields read", sum(f.route == "accepted" for f in fields), len(fields)),
        ("D handwritten fields the model read right, before any check", sum(f.right for f in mfields), len(mfields)),
        ("E accepted handwritten fields right, keyers' audit sample", sum(f.right for f in aud_m), len(aud_m)),
        ("F PODs with no field routed / all Westbrook PODs that week", len(stp), round(pods_week)),
        ("G PODs with no field routed / all Westbrook documents that week", len(stp), round(docs_week)),
        ("H keying minutes no longer needed / all keying minutes that week", round(len(stp) * POD_KEYING_MIN), round(keying_min_week)),
    ]


# How the number travelled from the request records to the slide (synthetic documents)
TRACE = [
    ("Request records and exception queue", "2026-04-24", "Brightline dashboard query",
     "2,256 of 2,496 PODs read at CHI11 and JOL with no field routed; 104 scans rejected before the reader are not in the query"),
    ("Brightline weekly status report, week ending 24 April, page 3", "2026-04-24", "Luc Moreau",
     "'Document AI: 90.4% STP (POD, CHI11 + JOL), go-live 20 April'"),
    ("Transformation office AI tracker, tab 'KPIs', cell D7", "2026-04-27", "Owen Tait",
     "'Doc AI accuracy 90.4%'; the column header reads 'accuracy' for every row"),
    ("Q2 board pack draft v3, slide 14 'AI programme'", "2026-04-28", "transformation office",
     "'Document AI live at 90% accuracy'"),
]

# ---------------------------------------------------------------- 2. the ledger

VENDOR, DEMO, TESTED, PROD, WITHDRAWN = ("vendor claim", "demonstration", "tested on our records",
                                         "in production with monitoring", "withdrawn")
STATUSES = [VENDOR, DEMO, TESTED, PROD, WITHDRAWN]
RANK = {VENDOR: 0, DEMO: 1, TESTED: 2, PROD: 3}
LEGAL_MOVES = {(VENDOR, DEMO), (VENDOR, TESTED), (DEMO, TESTED), (TESTED, PROD),
               (PROD, TESTED)}                       # PROD -> TESTED is the demotion when monitoring lapses
ALLOWED_FOR_BOARD = {TESTED, PROD}
WESTBROOK_PEOPLE = {"Aidan Dunleavy", "Linda Kessler", "Ray Marchant", "Carmen Figueroa", "Chidi Abara",
                    "Martin Hollings", "Erik Lundgren", "Kasia Dziedzic", "Owen Tait"}
MAX_EVIDENCE_AGE_DAYS = 90       # a measurement older than this must be re-run before a board sees it
MAX_MONITOR_GAP_DAYS = 7         # production status needs a monitoring check at least weekly
CHECK_FIGURES = True             # rule B4: every percentage on a line must be computable from the cited evidence


@dataclass
class Evidence:
    ref: str
    kind: str                    # vendor document | vendor run | our test | production monitor | business case
    run_by: str                  # "vendor" or "westbrook"
    items: str                   # "other customer" | "our records" | "none"
    measured: str                # ISO date of the measurement (or of the document)
    metric: str = ""             # what was counted, in words
    n: int = 0
    k: int = 0
    scope: tuple = ()            # words a reader needs to know what the figure covers
    request_records: bool = False
    frozen_set: bool = False     # items and answers fixed before the run
    checked_by: str = ""         # the named person who scored or audits it
    monitor_last_check: str = ""


@dataclass
class Claim:
    cid: str
    text: str
    source: str
    kind: str                    # measurement | forecast | plan
    metric: str                  # accuracy | straight-through | format validity | deflection | value | effort share | status
    status: str
    owner: str
    evidence: list = field(default_factory=list)
    derived_from: tuple = ()
    grades: tuple = ()           # for forecasts: the evidence grades of the lines summed (Chapter 2)
    replaced_by: str = ""
    figures: tuple = ()          # percentages computed from the records for a derived or restated line
    history: list = field(default_factory=list)


def d(s):
    return date.fromisoformat(s)


def supported_status(c: Claim, as_of: str, ledger=None) -> str:
    """The highest status the claim's evidence supports on as_of. Withdrawn stays withdrawn."""
    if c.status == WITHDRAWN:
        return WITHDRAWN
    if c.kind != "measurement":                      # forecasts and plans: graded (Chapter 2) or minuted, not tested
        return c.status if any(e.run_by == "westbrook" for e in c.evidence) else VENDOR
    best = VENDOR
    for e in c.evidence:
        if e.items == "our records" and e.run_by == "vendor":
            best = max(best, DEMO, key=RANK.get)
        if (e.items == "our records" and e.run_by == "westbrook" and e.request_records and e.frozen_set
                and e.checked_by in WESTBROOK_PEOPLE and e.n >= 20):
            best = max(best, TESTED, key=RANK.get)
    mon = [e for e in c.evidence if e.kind == "production monitor" and e.run_by == "westbrook"]
    if best == TESTED and any(e.monitor_last_check and
                              (d(as_of) - d(e.monitor_last_check)).days <= MAX_MONITOR_GAP_DAYS for e in mon):
        best = PROD
    if c.derived_from and ledger is not None:   # a derived figure is only as good as its weakest input
        ins = [supported_status(ledger[i], as_of, ledger) for i in c.derived_from]
        if WITHDRAWN in ins:
            return VENDOR
        best = min([best] + ins, key=RANK.get) if c.evidence else min(ins, key=RANK.get)
    return best


def move(c: Claim, new: str, event: str, by: str, on: str):
    """Record a status change. Every move needs a named event and a named Westbrook person."""
    if not event:
        raise ValueError("no named event")
    if by not in WESTBROOK_PEOPLE:
        raise ValueError(f"{by} is not a named Westbrook person")
    if new != WITHDRAWN and (c.status, new) not in LEGAL_MOVES:
        raise ValueError(f"illegal move: {c.status} -> {new}")
    c.history.append((on, c.status, new, event, by))
    c.status = new
    return c


def build_ledger():
    """The ledger as Aidan built it between 1 and 8 May 2026 (synthetic)."""
    week = build_week()
    aud = audit_sample(week)
    aud_m = [r.fields[f] for r in aud for f in MODEL_FIELDS]
    read = [r for r in week if not r.rejected]
    stp = [r for r in read if r.straight_through]
    pod_scope = ("proofs of delivery", "Chicago South", "Joliet")
    prod_ev = [
        Evidence("REQ-REC + EXQ week 17", "production monitor", "westbrook", "our records", "2026-04-24",
                 "PODs with no field routed / PODs scanned", len(week), len(stp), pod_scope, True, True,
                 "Kasia Dziedzic", "2026-05-07"),
        Evidence("AUD-2026-17 keyers' audit", "our test", "westbrook", "our records", "2026-04-24",
                 "accepted handwritten fields right", len(aud_m), sum(f.right for f in aud_m), pod_scope,
                 True, True, "Kasia Dziedzic"),
    ]
    L = {}

    def add(c):
        L[c.cid] = c

    add(Claim("C01", "Document AI live at 90% accuracy", "slide 14 headline; from Brightline status report wk 17",
              "measurement", "accuracy", WITHDRAWN, "Kasia Dziedzic", prod_ev, replaced_by="C14"))
    add(Claim("C02", "Keying effort down 40%", "slide 14; transformation office, 90% x PODs' 43% share of documents",
              "measurement", "effort share", WITHDRAWN, "Kasia Dziedzic", [], derived_from=("C01",), replaced_by="C15"))
    add(Claim("C03", "$13.7M annual value identified", "slide 14; Brightline value case (Chapter 2)",
              "forecast", "value", VENDOR, "Martin Hollings",
              [Evidence("BDS value case Feb 2026", "vendor document", "vendor", "none", "2026-02-11", "industry rates")],
              grades=("D", "D", "D"), replaced_by="C16"))
    add(Claim("C04", "100% valid extraction across 2,000 documents", "slide 14; Brightline pilot report (Chapter 3)",
              "measurement", "format validity", TESTED, "Kasia Dziedzic",
              [Evidence("Pilot re-run 2026-04", "our test", "westbrook", "our records", "2026-04-16",
                        "outputs that parse and match the schema", 2000, 2000, ("proofs of delivery",), True, True,
                        "Kasia Dziedzic")]))
    add(Claim("C05", "90% of shipment queries answered without human involvement by H1 2027",
              "slide 14; Brightline proposal (Chapter 1)", "measurement", "deflection", VENDOR, "Linda Kessler",
              [Evidence("BDS proposal Jan 2026", "vendor document", "vendor", "none", "2026-01-19", "deflection")],
              replaced_by="C17"))
    for cid, name, pct, where in (("C06", "carrier contracts", 97, "a freight forwarder"),
                                  ("C07", "nightly run logs", 92, "a retail bank"),
                                  ("C08", "dock photographs", 95, "a parcel carrier"),
                                  ("C09", "analytics query logs", 89, "a telecoms operator"),
                                  ("C10", "invoice-dispute emails", 94, "a water utility")):
        add(Claim(cid, f"{name}: {pct}% accuracy", f"slide 14 ('five further use cases at 89% to 97%'); measured at {where}",
                  "measurement", "accuracy", VENDOR, "Aidan Dunleavy",
                  [Evidence(f"BDS phase-two list, {name}", "vendor document", "vendor", "other customer", "2026-04-16", "accuracy")],
                  replaced_by="C17"))
    add(Claim("C11", "invoice-dispute emails: 19 of 20 categories right on Westbrook's twenty",
              "Brightline results sheet, 8 May 2026", "measurement", "accuracy", DEMO, "Aidan Dunleavy",
              [Evidence("BDS results sheet 2026-05-08", "vendor run", "vendor", "our records", "2026-05-08",
                        "category right", 20, 19, ("invoice-dispute emails",))]))
    add(Claim("C12", "Migration: 60% of 2,100 nightly jobs translated automatically",
              "slide 14; Brightline phase-three outline", "measurement", "straight-through", VENDOR, "Ray Marchant",
              [Evidence("BDS phase-three outline", "vendor document", "vendor", "none", "2026-04-02", "translated")]))
    k_aud = sum(f.right for f in aud_m)
    lo, hi = wilson(len(aud_m) - k_aud, len(aud_m))
    add(Claim("C14", (f"Since 20 April 2026, proofs of delivery at two sites (Chicago South and Joliet) are read by the "
                      f"configured system with checks: in the week to 24 April, {100 * len(stp) / len(week):.1f}% of "
                      f"{len(week):,} scanned PODs needed no person; the keyers' audit found {len(aud_m) - k_aud} wrong of "
                      f"{len(aud_m)} accepted handwritten fields ({100 * (len(aud_m) - k_aud) / len(aud_m):.2f}%, 95% CI "
                      f"{100 * lo:.2f}% to {100 * hi:.2f}%)"),
              "ledger restatement, 8 May 2026", "measurement", "straight-through", PROD, "Kasia Dziedzic", prod_ev))
    mins = round(len(stp) * POD_KEYING_MIN)
    wk = round(KEYING_HOURS_A_YEAR * 60 / 52)
    add(Claim("C15", (f"Keying minutes no longer needed: {100 * mins / wk:.1f}% of Westbrook's keying minutes in the week "
                      f"to 24 April (proofs of delivery at Chicago South and Joliet only)"),
              "ledger restatement, 8 May 2026", "measurement", "effort share", TESTED, "Kasia Dziedzic",
              [Evidence("Keying timed sample Feb 2026", "our test", "westbrook", "our records", "2026-02-20",
                        "median keying minutes", 600, 600, ("proofs of delivery", "Chicago South", "Joliet"), True, True,
                        "Kasia Dziedzic")], derived_from=("C14",), figures=(100 * mins / wk,)))
    add(Claim("C16", "Forecast: $1.1M first-year value (grades A and B only; approved by the CFO, Chapter 2)",
              "value map v2, approved 2026-04", "forecast", "value", TESTED, "Martin Hollings",
              [Evidence("Value map v2", "business case", "westbrook", "our records", "2026-04-03", "A and B lines")],
              grades=("A", "B", "B", "B", "B", "B")))
    add(Claim("C17", ("Plan: two reading-only shadow trials started 4 May 2026 (dispute emails, run-log notes; owners "
                      "named); contracts, photographs and query-log answers held; shipment agent paused until its gates pass"),
              "steering committee minutes, 30 April 2026", "plan", "status", TESTED, "Linda Kessler",
              [Evidence("SteerCo minutes 2026-04-30", "business case", "westbrook", "our records", "2026-04-30", "decision")]))
    return L


# ---------------------------------------------------------------- 3. the board-pack check

ORIGINAL_SLIDE = [("C01", "Document AI live at 90% accuracy"),
                  ("C02", "Keying effort down 40%"),
                  ("C03", "$13.7M annual value identified"),
                  ("C04", "100% valid extraction across 2,000 documents"),
                  ("C05", "90% of shipment queries answered without human involvement by H1 2027"),
                  ("C06", "Five further use cases ready: 89% to 97% accuracy"),
                  ("C12", "Migration: 60% of 2,100 nightly jobs translated automatically")]


def restated_slide(L):
    return [(c, L[c].text) for c in ("C14", "C15", "C16", "C17")]


PCT = re.compile(r"\d+(\.\d+)?\s?%")
DATE = re.compile(r"\b\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December)\b|\bweek\b", re.I)


def board_check(cid, line, L, as_of="2026-05-08"):
    """Return the failed rules for one slide line (empty list: the line may go in the pack).
    B1 status, B2 owner, B3 timeliness, B4 metric words, B5 scope, B6 denominator, period and interval."""
    c = L[cid]
    fails = []
    st = supported_status(c, as_of, L)
    if st != c.status and c.status != WITHDRAWN and RANK.get(c.status, -1) > RANK.get(st, -1):
        fails.append(f"B1 recorded status '{c.status}' exceeds what the evidence supports ('{st}')")
    if c.kind == "measurement" and (c.status not in ALLOWED_FOR_BOARD or st not in ALLOWED_FOR_BOARD):
        fails.append(f"B1 status is '{c.status if c.status == WITHDRAWN else st}'")
    if c.kind == "forecast" and (any(g not in "AB" for g in c.grades) or "forecast" not in line.lower()):
        fails.append("B1 a forecast needs grade A or B lines only and the word 'forecast'")
    if c.kind == "plan" and PCT.search(line):
        fails.append("B1 a plan line carries no percentage")
    if c.owner not in WESTBROOK_PEOPLE:
        fails.append("B2 owner is not a named Westbrook person")
    if c.kind == "measurement":
        ages = [(d(as_of) - d(e.measured)).days for e in c.evidence if e.run_by == "westbrook"]
        if not ages or min(ages) > MAX_EVIDENCE_AGE_DAYS:
            fails.append("B3 no Westbrook measurement within 90 days")
        low = line.lower()
        if "accuracy" in low and not any("right" in e.metric for e in c.evidence if e.run_by == "westbrook"):
            fails.append("B4 says 'accuracy' with no Westbrook count of right answers")
        if re.search(r"\blive\b", low) and st != PROD:
            fails.append("B4 says 'live' without production monitoring")
        if re.search(r"\bvalid\b", low) and c.metric == "format validity":
            fails.append("B4 says 'valid extraction' for a format check")
        allowed = set(c.figures) | {95.0}                 # 95.0 so that "95% CI" can be written
        for e in c.evidence:
            if e.n:
                err = (e.n - e.k) / e.n
                allowed |= {100 * e.k / e.n, 100 * err} | {100 * b for b in wilson(e.n - e.k, e.n)}
        for m in (PCT.finditer(line) if CHECK_FIGURES else ()):
            v = m.group(0).rstrip("% ").strip()
            dec = len(v.split(".")[1]) if "." in v else 0
            if not any(round(a, dec) == float(v) for a in allowed):
                fails.append(f"B4 figure {v}% matches no figure computed from the evidence")
                break
        if re.search(r"without human", low):
            fails.append("B4 'without human involvement' needs the routed share stated")
        scope = {w for e in c.evidence for w in e.scope}
        if not scope or not all(w.lower() in low for w in scope):
            fails.append("B5 scope not stated (which documents, which sites)")
        if PCT.search(line) and not DATE.search(line):
            fails.append("B6 no period stated")
        sampled = any(e.kind == "our test" and 0 < e.n < 1000 for e in c.evidence if e.metric in low or "audit" in low)
        if sampled and "95% ci" not in low:
            fails.append("B6 a sampled figure needs its interval")
    return fails
