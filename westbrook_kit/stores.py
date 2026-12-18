"""The store inventory and the serving plan (Chapter 8).

Chapter 7's readiness register judged each table by name. An agent never
reads a table by name; it reads one copy of it, in one store. This module
lists every copy of every table the shipment agent needs (the transport
system's read replica, the warehouse, the lakehouse, the document
archive, the carriers' APIs and the operational applications), states
five properties for each copy (freshness, entitlement, lineage, cost and
contract, plus the content checks Chapter 7 already required), and
chooses, question by question, which copy may serve the answer.

Nothing is averaged and no copy is "mostly" fit. A copy serves a
question only if every property passes for that question. Everything is
synthetic and deterministic; no model is called.

Sections: 1 stores; 2 copies; 3 what each question needs; 4 evaluating a
copy; 5 the serving plan and two alternative plans; 6 the 10 June replay;
7 cost and quota arithmetic; 8 Harrow & Pike's four revenue tables;
9 Saltmarsh Freight.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime

from . import question_bank as Q
from . import readiness as D

AS_OF = "2026-06-19 09:00"          # the serving-plan review, Central time
FIRST_LIVE = "2026-06-10"

# ------------------------------------------------------------ 1. stores

@dataclass
class Store:
    name: str
    kind: str        # operational, warehouse, lakehouse, archive,
    owner: str       # external API or federation
    refresh: str     # how data arrives, in words


STORES = {
    "TMS replica": Store("TMS replica", "operational", "Erik Lundgren",
                         "streaming replica of the TMS database"),
    "WMS databases": Store("WMS databases", "operational", "Ray Marchant",
                           "three 1990s WMS databases, live"),
    "Billing system": Store("Billing system", "operational",
                            "Martin Hollings", "live; lines keyed by hand"),
    "Exception queue": Store("Exception queue", "operational",
                             "Joe Kowalczyk", "live application database"),
    "CRM": Store("CRM", "operational", "Kasia Dziedzic", "live"),
    "EDW": Store("EDW", "warehouse", "Ray Marchant",
                 "nightly ETL; TMS extract at 06:40, WMS counts hourly"),
    "Lakehouse": Store("Lakehouse", "lakehouse", "Erik Lundgren",
                       "Iceberg; nightly TMS extract, lands 07:30"),
    "Document archive": Store("Document archive", "archive",
                              "Kasia Dziedzic", "POD images within 1 h"),
    "Carrier APIs": Store("Carrier APIs", "external API", "(carriers)",
                          "called per request; quotas per day"),
}

# ------------------------------------------------------------ 2. copies

@dataclass
class Copy:
    table: str
    store: str
    lag_min: int           # worst-case age of content at answer time
    entitlement: str       # "store": enforced in the store under the
                           # customer's identity; "application": by the
                           # caller's code; "none"
    lineage: bool          # the answer can name its source records
    contract: bool         # a data contract with the producing team
    fresh_check: bool      # a content-freshness check runs on the copy
    access: str = "scan"   # "scan" (priced per byte read), "lookup"
                           # (index read, operational store), "call"
    row_bytes: int = 48    # bytes read per row by a typical answer
    fixes: dict = field(default_factory=dict)  # property: (owner, date)
    available: str = ""    # date the copy exists from, if planned
    rows_read: int = 0     # rows an answer reads, if not the question's
                           # own estimate (a pre-aggregated table)


# The tables whose content is reference data, not events: a day's lag
# is acceptable for any question.
REFERENCE = {"customer_accounts", "po_load_links"}

# Erik's row security policy on the TMS tables applies to the agent's
# per-customer roles. The TMS application role owns the tables, and
# PostgreSQL does not apply row security to a table's owner unless the
# table is set to FORCE it. If the agent connected as the owner, the
# policy would not apply to it (the Try It in Chapter 8).
AGENT_ROLE_IS_OWNER = False

_RLS = {"entitlement": ("Erik Lundgren", "2026-06-19"),
        "contract": ("Erik Lundgren", "2026-06-19"),
        "fresh_check": ("Erik Lundgren", "2026-06-19")}
_LAKE = dict(entitlement="application", lineage=False, contract=False,
             fresh_check=False)


def _edw(name: str, lag: int) -> Copy:
    """The warehouse copy: the one Chapter 7's register assessed."""
    t = D.tables()[name]
    fixes = {}
    if t.fix_date:
        for p, ok in (("contract", t.contract),
                      ("fresh_check", t.fresh_check),
                      ("entitlement", t.entitlement),
                      ("lineage", t.lineage)):
            if not ok:
                fixes[p] = (t.fix_owner, t.fix_date)
    return Copy(name, "EDW", lag, "store" if t.entitlement else "none",
                t.lineage, t.contract, t.fresh_check, fixes=fixes)


def copies() -> list[Copy]:
    """Every copy of every table the shipment agent's bank needs."""
    out = []
    for name in ("shipment_status", "shipment_events"):
        out += [Copy(name, "TMS replica", 1, "application", True, False,
                     False, access="lookup", fixes=dict(_RLS)),
                _edw(name, 1440),
                Copy(name, "Lakehouse", 1490, **_LAKE)]
    out += [
        Copy("carrier_eta", "TMS replica", 240, "application", True,
             False, False, access="lookup",
             fixes={k: v for k, v in _RLS.items() if k != "contract"}),
        Copy("carrier_eta", "Carrier APIs", 1, "application", False,
             False, False, access="call"),
        Copy("carrier_eta", "Lakehouse", 120, **_LAKE),
        Copy("warehouse_inventory", "WMS databases", 1, "none", True,
             False, False, access="lookup"),
        _edw("warehouse_inventory", 60),
        Copy("warehouse_inventory", "Lakehouse", 1490, **_LAKE),
        Copy("customer_accounts", "CRM", 1, "application", True, False,
             False, access="lookup"),
        _edw("customer_accounts", 1440),
        Copy("customer_accounts", "Lakehouse", 1490, **_LAKE),
        Copy("proof_of_delivery_fields", "Lakehouse", 1440, **_LAKE),
        Copy("rate_confirmations", "Lakehouse", 1440, **_LAKE),
        Copy("invoice_lines", "Billing system", 1, "application", True,
             False, False, access="lookup"),
        _edw("invoice_lines", 1440),
        Copy("exceptions_open", "Exception queue", 1, "application",
             True, False, False, access="lookup"),
        _edw("exceptions_open", 1440),
        Copy("customer_contacts", "CRM", 1, "application", True, False,
             False, access="lookup"),
        _edw("customer_contacts", 1440),
        Copy("lane_scorecards", "Lakehouse", 1490, **_LAKE),
        Copy("lane_scorecards", "EDW", 1440, "store", True, True, True,
             available="2026-09-30", rows_read=168),  # lane x month
        _edw("po_load_links", 1440),
        _edw("halvorsen_receiving_advice", 1440),
    ]
    pod = D.tables()["pod_image_archive"]
    out.append(Copy("pod_image_archive", "Document archive", 60, "store",
                    pod.lineage, pod.contract, pod.fresh_check,
                    access="lookup"))
    return out


# ------------------------------------------------- 3. what questions need

# Answer-time freshness each question type needs, in minutes. It belongs
# to the question, not to the definition: "where is it now" is about the
# last few minutes; "on time in April" is about a closed month.
NEED_MIN = {"Q01": 15, "Q02": 240, "Q03": 1440, "Q04": 1440,
            "Q05": 1440, "Q06": 60, "Q07": 1440, "Q08": 120,
            "Q10": 1440, "Q15": 1440}
COST_BUDGET = 0.05        # dollars of compute one answer may spend
PRICE_PER_TIB = 6.25      # on-demand list price used as a yardstick
MIN_BYTES = 10 * 2**20    # 10 MB minimum billed per table referenced
LOOKUP_COST = 0.0002      # an indexed read on an operational store
MAX_LOOKUP_ROWS = 10_000  # beyond this an operational store is scanned


JOIN_ROWS = 1_000         # rows read from each table joined to the first


def rows_for(e, table: str) -> int:
    """Rows one answer reads from a table: the bank's estimate for the
    first table the entry lists (the one the answer is about) and an
    indexed join of at most JOIN_ROWS for the others."""
    return e.rows if table == e.tables[0] else min(e.rows, JOIN_ROWS)


def need(qid: str, table: str) -> int:
    return 1440 if table in REFERENCE else NEED_MIN[qid]


def answer_cost(c: Copy, rows: int) -> float:
    rows = c.rows_read or rows
    if c.access == "scan":
        return max(rows * c.row_bytes, MIN_BYTES) / 2**40 * PRICE_PER_TIB
    return LOOKUP_COST if c.access == "lookup" else 0.0


# ------------------------------------------------- 4. evaluating a copy

PROPS = ("freshness", "entitlement", "lineage", "contract",
         "content freshness check", "validated source", "cost")


def state(c: Copy, as_of: str) -> Copy:
    """The copy with every fix whose committed date has passed."""
    day = as_of[:10]
    s = replace(c)
    for prop, (_, date) in c.fixes.items():
        if date <= day:
            setattr(s, prop, "store" if prop == "entitlement" else True)
    if (AGENT_ROLE_IS_OWNER and c.store == "TMS replica"
            and s.entitlement == "store"):
        s.entitlement = "none"      # the owner bypasses row security
    return s


def fails(c: Copy, qid: str, rows: int, as_of: str = AS_OF) -> list:
    """The properties this copy fails for this question. [] = serves."""
    if c.available and c.available > as_of[:10]:
        return ["not built"]
    s, out = state(c, as_of), []
    if s.lag_min > need(qid, c.table):
        out.append("freshness")
    if s.entitlement != "store":
        out.append("entitlement")
    if not s.lineage:
        out.append("lineage")
    if not s.contract:
        out.append("contract")
    if not s.fresh_check:
        out.append("content freshness check")
    if not _validated(c.table, as_of):
        out.append("validated source")
    if (answer_cost(c, rows) > COST_BUDGET
            or (c.access == "lookup" and rows > MAX_LOOKUP_ROWS)):
        out.append("cost")
    return out


def _validated(table: str, as_of: str) -> bool:
    """Content property: no copy can make keyed or extracted values
    validated. Inherited from the table, closed on its fix date."""
    t = D.tables()[table]
    return t.validated or bool(t.fix_date and t.fix_date <= as_of[:10])


# ---------------------------------------- 5. the serving plan and others

def last_load_on(day: str) -> dict:
    """Chapter 7's last loads of 3 June, moved to the same times on
    `day`: the systems of record loaded on schedule every day."""
    shift = (datetime.fromisoformat(day) - datetime(2026, 6, 3)).days
    out = {}
    for k, v in D.LAST_LOAD_0603.items():
        t = datetime.fromisoformat(v)
        out[k] = t.replace(day=1).fromordinal(t.toordinal() + shift
                                              ).strftime("%Y-%m-%d") + v[10:]
    return out


EA_REGISTERED = "2026-06-12"   # Kasia registered 'estimated arrival', EA-1


def meaning_blocks(e, as_of: str) -> list:
    """Chapter 7's term-level blocks (meaning and definition freshness)
    for one bank entry, as of a date. Table blocks are recomputed here,
    copy by copy."""
    reg = D.register_as_of(as_of)
    bl = D.assess(e, reg, D.tables(), as_of, last_load_on(as_of[:10]))
    out = [b for b in bl if b.prop in ("meaning", "freshness")]
    if as_of[:10] >= EA_REGISTERED:
        out = [b for b in out if b.item != "estimated arrival"]
    return out


@dataclass
class Choice:
    table: str
    store: str
    fails: list


@dataclass
class Cell:
    qid: str
    customer: str
    contacts: int
    status: str               # READY or NOT READY
    meaning: list
    choices: list


def _rank(c: Copy, qid, rows, as_of):
    f = fails(c, qid, rows, as_of)
    return (len(f), answer_cost(c, rows), c.lag_min), f


def choose(table: str, qid: str, rows: int, as_of: str,
           plan: str = "serving", engine_filters: bool = False) -> Choice:
    """The copy one answer should read under a plan.
    serving:    the best copy for this question (fewest failures, then
                cheapest, then freshest);
    lake:       the lakehouse copy only ("point the model at the lake");
    federation: the freshest copy wherever it lives, read through one
                federation engine with one service account per source
                (and, if engine_filters, row filters in the engine)."""
    cands = [c for c in copies() if c.table == table]
    if plan == "lake":
        lake = [c for c in cands if c.store == "Lakehouse"]
        if not lake:
            return Choice(table, "(not in the lake)", ["not in the lake"])
        cands = lake
    if plan == "federation":
        cands = [c for c in cands if not c.available]
        c = min(cands, key=lambda c: c.lag_min)
        s = replace(state(c, as_of), fixes={},
                    entitlement="store" if engine_filters else "none")
        return Choice(table, c.store + " via engine",
                      fails(s, qid, rows, as_of))
    best = min(cands, key=lambda c: _rank(c, qid, rows, as_of)[0])
    return Choice(table, best.store, fails(best, qid, rows, as_of))


def evaluate(as_of: str = AS_OF, plan: str = "serving",
             engine_filters: bool = False) -> list[Cell]:
    entries = {(e.qid, e.customer): e for e in Q.bank()}
    out = []
    for q in Q.QUESTION_TYPES:
        if q.qid in Q.NOT_OFFERED:
            continue
        for cust in Q.CUSTOMERS:
            e = entries[(q.qid, cust)]
            mb = meaning_blocks(e, as_of)
            ch = [choose(t, e.qid, rows_for(e, t), as_of, plan,
                         engine_filters) for t in e.tables]
            ok = not mb and not any(c.fails for c in ch)
            out.append(Cell(q.qid, cust, q.counts[cust],
                            "READY" if ok else "NOT READY", mb, ch))
    return out


def summary(cells: list[Cell]) -> tuple[int, int, int]:
    """(ready cells, offered cells, contacts in ready cells)."""
    r = [c for c in cells if c.status == "READY"]
    return len(r), len(cells), sum(c.contacts for c in r)


def failing_props(cells: list[Cell]) -> dict:
    """How many offered cells each property blocks (a cell can count
    under several properties)."""
    out = {}
    for c in cells:
        ps = {p for ch in c.choices for p in ch.fails}
        ps |= {b.prop for b in c.meaning}
        for p in ps:
            out[p] = out.get(p, 0) + 1
    return dict(sorted(out.items(), key=lambda x: (-x[1], x[0])))


# ------------------------------------------------ 6. the 10 June replay

# Every Q01 answer the agent gave Halvorsen Home on Wednesday 10 June
# (portal chat), with the status it stated and every TMS status event on
# that load since 06:40 that morning. The agent read the lakehouse copy,
# which held the EDW's 06:40 extract from 07:30, and the previous day's
# extract before that. Times are Central. Synthetic.
REPLAY_0610 = [
    ("07:12", "WB-272301", "in transit", [("2026-06-09 15:20", "delivered")]),
    ("08:05", "WB-272388", "in transit", []),
    ("08:47", "WB-272390", "in transit", []),
    ("09:30", "WB-272402", "at origin", []),
    ("10:02", "WB-272415", "in transit", [("2026-06-10 09:41", "at dock")]),
    ("10:55", "WB-272420", "in transit", []),
    ("11:31", "WB-272433", "at origin", []),
    ("12:20", "WB-272441", "in transit", []),
    ("13:05", "WB-272450", "in transit", [("2026-06-10 12:10", "delivered")]),
    ("14:12", "WB-272514", "in transit", [("2026-06-10 11:48", "delivered")]),
    ("15:40", "WB-272522", "in transit", []),
    ("16:25", "WB-272530", "in transit", []),
]
EDW_EXTRACT = "06:40"
LAKE_COPY = "07:30"
REPLICA_LAG_MIN = 1


def content_time(copy: str, answered: str) -> str:
    """The moment the content a copy served at `answered` describes."""
    d = "2026-06-10"
    if copy == "TMS replica":
        t = datetime.fromisoformat(f"{d} {answered}")
        return datetime.fromtimestamp(t.timestamp() - 60 * REPLICA_LAG_MIN
                                      ).strftime("%Y-%m-%d %H:%M")
    ready = LAKE_COPY if copy == "Lakehouse" else EDW_EXTRACT
    day = d if answered >= ready else "2026-06-09"
    return f"{day} {EDW_EXTRACT}"


def replay(copy: str = "Lakehouse") -> list[tuple]:
    """(answered, load, content as of, age in minutes, stale?) for every
    answer: stale if the TMS recorded a status change after the content
    time and before the answer."""
    out = []
    for at, load, said, events in REPLAY_0610:
        ct = content_time(copy, at)
        ans = f"{FIRST_LIVE} {at}"
        age = (datetime.fromisoformat(ans)
               - datetime.fromisoformat(ct)).total_seconds() / 60
        stale = any(ct < when <= ans for when, _ in events)
        out.append((at, load, ct, int(age), stale))
    return out


# --------------------------------------- 7. cost and quota arithmetic

Q15_ROWS = 2_400_000_000          # lane_scorecards: five years of events
CUSTOMER_SHARE = {"Pellham Foods": 0.031, "Halvorsen Home": 0.019}
CARRIER_QUOTA_PER_DAY = 100_000   # a published default for one carrier's
                                  # tracking API (FedEx, R218), used as a
                                  # yardstick for Westbrook's carriers
ACTIVE_LOADS = 38_000             # loads in transit on a weekday
CALLS_PER_ANSWER = 1.3            # one ETA call, sometimes a retry
CACHE_MIN = 15


def q15_costs() -> list[tuple[str, int, float]]:
    """(option, rows read, dollars per answer) for one Q15 answer."""
    lake = next(c for c in copies() if c.table == "lane_scorecards"
                and c.store == "Lakehouse")
    agg = next(c for c in copies() if c.table == "lane_scorecards"
               and c.store == "EDW")
    clustered = int(Q15_ROWS * CUSTOMER_SHARE["Pellham Foods"])
    return [("lakehouse, full scan", Q15_ROWS,
             answer_cost(lake, Q15_ROWS)),
            ("lakehouse, clustered by customer", clustered,
             answer_cost(lake, clustered)),
            ("EDW monthly aggregate (planned)", agg.rows_read,
             answer_cost(agg, Q15_ROWS))]


# Arrival-time questions a working day across all customers: the share
# of Q02 in the Chapter 7 sample applied to the year's shipment queries.
ETA_ANSWERS_PER_DAY = round(410_000 * 50 / 400 / 250)


def q15_answers_per_year() -> int:
    """Q15's share of the sample applied to the year's queries."""
    k = sum(Q.QUESTION_TYPES[14].counts.values())
    return round(410_000 * k / Q.SAMPLE_SIZE)


def not_in_lake() -> set:
    tabs = {t for e in Q.bank() for t in e.tables}
    lake = {c.table for c in copies() if c.store == "Lakehouse"}
    return tabs - lake


def eta_calls(answers_per_day: int = ETA_ANSWERS_PER_DAY) -> dict:
    """Calls a day to carriers' APIs for three ways of serving ETAs."""
    return {"on demand": int(answers_per_day * CALLS_PER_ANSWER),
            f"poll every load every {CACHE_MIN} min":
                ACTIVE_LOADS * 24 * 60 // CACHE_MIN,
            "quota (one carrier, yardstick)": CARRIER_QUOTA_PER_DAY}


# ------------------------------------- 8. Harrow & Pike's revenue tables

# The four revenue tables in Harrow & Pike's Iceberg lakehouse on
# Friday 19 June 2026, 09:00 Central: the last snapshot's commit time
# (what a metadata check sees) and the latest order date in the rows
# (what a content check sees), with the operation that made the last
# snapshot. Synthetic.
HARROW_TABLES = {
    "rev_orders_daily":   ("2026-06-19 06:05", "2026-06-18", "append"),
    "rev_finance_mart":   ("2026-06-19 05:40", "2026-06-18", "append"),
    "rev_marketing_cube": ("2026-06-19 03:10", "2026-06-15", "replace"),
    "rev_ops_snapshot":   ("2026-06-18 23:55", "2026-06-18", "overwrite"),
}
HARROW_AS_OF = "2026-06-19 09:00"
HARROW_MAX_AGE_H = 24             # revenue for yesterday, by 09:00


def harrow_freshness() -> list[tuple[str, bool, bool, str]]:
    """(table, fresh by commit time?, fresh by content?, operation)."""
    now = datetime.fromisoformat(HARROW_AS_OF)
    out = []
    for name, (commit, latest, op) in HARROW_TABLES.items():
        by_commit = (now - datetime.fromisoformat(commit)
                     ).total_seconds() <= HARROW_MAX_AGE_H * 3600
        by_content = latest >= "2026-06-18"
        out.append((name, by_commit, by_content, op))
    return out


# --------------------------------------------- 9. Saltmarsh Freight

# One Postgres database behind Saltmarsh's dispatch application, one
# analyst, a shared mailbox and an email assistant that drafts replies
# for two question types. Candidate copies for the assistant. Synthetic.
SALTMARSH_ROWS_PER_YEAR = 1_900_000   # status events
SALTMARSH_COPIES = [
    # (store, lag minutes, entitlement, lineage, contract, monthly $)
    ("dispatch database (primary)", 0, "application", True, False, 0),
    ("read replica with row security", 1, "store", True, True, 60),
    ("nightly CSV export to a shared drive", 1440, "none", False, False, 0),
    ("managed lakehouse (proposed by a reseller)", 1440, "store", True,
     True, 2400),
]
SALTMARSH_NEED_MIN = {"where is my load": 15, "send me the POD": 1440}


def saltmarsh_plan() -> list[tuple[str, str, list]]:
    """For each question: the cheapest copy that passes, and why each
    other copy fails."""
    out = []
    for q, need_min in SALTMARSH_NEED_MIN.items():
        for store, lag, ent, lin, con, cost in SALTMARSH_COPIES:
            f = [p for p, bad in (("freshness", lag > need_min),
                                  ("entitlement", ent != "store"),
                                  ("lineage", not lin),
                                  ("contract", not con)) if bad]
            out.append((q, store, f))
    return out


def saltmarsh_choice() -> dict:
    """The cheapest copy that passes for each Saltmarsh question."""
    cost = {c[0]: c[5] for c in SALTMARSH_COPIES}
    out = {}
    for q, store, f in saltmarsh_plan():
        if not f and (q not in out or cost[store] < cost[out[q]]):
            out[q] = store
    return out
