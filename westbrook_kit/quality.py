"""Data tests in the pipeline (Chapter 14), part 1.

A small test runner for the order-to-load bridge `po_load_links`, in
the shape dbt and Soda use: a test is a query that returns failing
rows, thresholds turn a count into pass, warn or error, and an error
on a block-level test stops a build from being published. Eight
seeded faults are injected into a clean build to show which test
catches which. Deterministic and synthetic; no model is called.

Sections: 1 the bridge and its context; 2 the tests; 3 the publish
step; 4 eight faults; 5 a unit test for the build logic.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from . import grain as G

PLAN_COMMIT = 5                      # minutes the build lags a change
EXPECTED_COLUMNS = (("plan_date", "TEXT"), ("po_number", "TEXT"),
                    ("load_ref", "TEXT"), ("cases", "INT"))
WHERE = ("on_load", "after_publish", "on_schedule")


# ------------------------------------------- 1. the bridge, its context
def clean_rows():
    """The 14 October plan's 1,272 (po, load, cases) links, from the
    Chapter 12 order day."""
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    return list(links), sorted(loads), dict(pos)


def make_db(rows, loads, pos, table="po_load_links", cases_type="INT",
            cases_name="cases"):
    con = sqlite3.connect(":memory:")
    con.execute("create table loads (load_ref text)")
    con.executemany("insert into loads values (?)",
                    [(x,) for x in loads])
    con.execute("create table purchase_orders (po_number text, "
                "cases int)")
    con.executemany("insert into purchase_orders values (?,?)",
                    [(k, v["cases"]) for k, v in pos.items()])
    con.execute(f"create table {table} (plan_date text, po_number "
                f"text, load_ref text, {cases_name} {cases_type})")
    return con


def plan_table(con, plan_rows):
    """The plan as the transport system holds it, the source the
    reconciliation test compares the bridge with."""
    con.execute("create table tms_plan (po_number text, load_ref text,"
                " cases int)")
    con.executemany("insert into tms_plan values (?,?,?)", plan_rows)


# ------------------------------------------------------- 2. the tests
@dataclass
class Check:
    name: str
    kind: str                # freshness volume completeness schema
    where: str               # distribution referential grain reconcile
    warn_if: int | None      # failing rows at which the check warns
    error_if: int | None     # failing rows at which it errors (blocks)
    sql: str = ""            # returns the failing-row count


def status(check, failing):
    """dbt's rule: error if the error threshold is met, else warn if
    the warn threshold is met, else pass."""
    if check.error_if is not None and failing >= check.error_if:
        return "error"
    if check.warn_if is not None and failing >= check.warn_if:
        return "warn"
    return "pass"


SQL = {
    "volume": ("select abs((select count(*) from po_load_links) - "
               "(select count(*) from tms_plan))"),
    "completeness": ("select count(*) from po_load_links where "
                     "cases is null or load_ref is null or "
                     "po_number is null"),
    "referential": ("select count(*) from po_load_links where "
                    "load_ref not in (select load_ref from loads)"),
    "grain": ("select count(*) from (select 1 from po_load_links "
              "group by po_number, load_ref having count(*) > 1)"),
    "reconcile": (
        "select (select count(*) from (select po_number, load_ref, "
        "cases from po_load_links except select po_number, load_ref, "
        "cases from tms_plan)) + (select count(*) from (select "
        "po_number, load_ref, cases from tms_plan except select "
        "po_number, load_ref, cases from po_load_links))"),
    "po_total": (
        "select count(*) from (select b.po_number from po_load_links"
        " b join purchase_orders p using (po_number) group by "
        "b.po_number, p.cases having sum(b.cases) != p.cases)"),
}

CHECKS = (
    Check("bridge_fresh", "freshness", "on_load", None, 1),
    Check("bridge_rows_match_plan", "volume", "on_load", None, 1,
          SQL["volume"]),
    Check("bridge_no_nulls", "completeness", "on_load", 1, 6,
          SQL["completeness"]),
    Check("bridge_columns", "schema", "on_load", None, 1),
    Check("bridge_cases_typical", "distribution", "after_publish", 1,
          None),
    Check("bridge_loads_exist", "referential", "on_load", None, 1,
          SQL["referential"]),
    Check("bridge_pair_unique", "grain", "on_load", None, 1,
          SQL["grain"]),
    Check("bridge_equals_plan", "reconcile", "on_load", None, 1,
          SQL["reconcile"]),
)
TYPICAL_MEAN = (250, 376)     # cases per link: clean mean 313, +-20%


def failing_rows(check, con, ctx):
    """Failing-row count for one check; freshness, schema and
    distribution need Python because they read the build's context,
    the table's catalogue entry and its values."""
    if check.kind == "freshness":
        return int(ctx["built_from"] < ctx["latest_change"])
    if check.kind == "schema":
        have = tuple((r[1], r[2].upper()) for r in
                     con.execute("pragma table_info(po_load_links)"))
        return len(set(have) ^ set(EXPECTED_COLUMNS))
    if check.kind == "distribution":
        m = con.execute("select avg(cases) from po_load_links "
                        "where typeof(cases) in ('integer','real')"
                        ).fetchone()[0]
        lo, hi = TYPICAL_MEAN
        return int(m is None or not lo <= m <= hi)
    return con.execute(check.sql).fetchone()[0]


def run_checks(con, ctx, checks=CHECKS, where=None):
    out = []
    for c in checks:
        if where and c.where != where:
            continue
        n = failing_rows(c, con, ctx)
        out.append((c, n, status(c, n)))
    return out


# --------------------------------------------------- 3. publish step
def publish(rows, loads, pos, plan_rows, ctx, run_all=False, **shape):
    """Build into a staging table, run the on_load checks, and publish
    only when none errors; returns (published, results). The schema
    check runs first and stops the run, because the other queries
    assume the columns. The after_publish checks run on what was
    published and can only warn; run_all runs them on a refused build
    too, to see everything that would have fired."""
    con = make_db(rows, loads, pos, **shape)
    plan_table(con, plan_rows)
    col = shape.get("cases_name", "cases")
    con.executemany("insert into po_load_links (plan_date, po_number,"
                    f" load_ref, {col}) values (?,?,?,?)",
                    [("2026-10-14", p, l, c) for p, l, c in rows])
    first = [c for c in CHECKS if c.kind == "schema"]
    res = [(c, n, status(c, n)) for c in first
           for n in [failing_rows(c, con, ctx)]]
    if res[0][2] == "error":
        return False, res
    rest = [c for c in CHECKS if c.kind != "schema"]
    res += run_checks(con, ctx, rest, where="on_load")
    ok = all(s != "error" for _, _, s in res)
    if ok or run_all:
        res += run_checks(con, ctx, rest, where="after_publish")
    return ok, res


def clean_ctx():
    return dict(built_from=120, latest_change=118)


# ------------------------------------------------------ 4. eight faults
FAULTS = ("partial", "doubled", "stale", "renamed", "units",
          "orphans", "nulls", "swapped")


def inject(fault, rows, loads):
    """(rows, ctx, shape) for a build with one fault."""
    rows, ctx, shape = list(rows), clean_ctx(), {}
    if fault == "partial":
        rows = rows[:812]
    elif fault == "doubled":
        rows = rows + rows[:812]
    elif fault == "stale":
        ctx = dict(built_from=120, latest_change=460)
    elif fault == "renamed":
        shape = dict(cases_name="qty")
    elif fault == "units":
        rows = [(p, l, max(1, c // 12)) for p, l, c in rows]
    elif fault == "orphans":
        for i in range(40):
            p, l, c = rows[i * 30]
            rows[i * 30] = (p, "PF-9" + l[-2:] + "X", c)
    elif fault == "nulls":
        for i in range(60):
            p, l, c = rows[i * 20]
            rows[i * 20] = (p, l, None)
    elif fault == "swapped":
        for i in range(0, 50, 2):
            (p1, l1, c1), (p2, l2, c2) = rows[i * 25], rows[i * 25 + 25]
            if l1 != l2:
                rows[i * 25] = (p1, l2, c1)
                rows[i * 25 + 25] = (p2, l1, c2)
    return rows, ctx, shape


def fault_matrix():
    """For each fault, the checks that error or warn, and whether the
    build is published. A clean build is the first row."""
    rows, loads, pos = clean_rows()
    out = {}
    for f in ("clean",) + FAULTS:
        r, ctx, shape = (rows, clean_ctx(), {}) if f == "clean" \
            else inject(f, rows, loads)
        ok, res = publish(r, loads, pos, rows, ctx, True, **shape)
        out[f] = (ok, {c.name: (n, s) for c, n, s in res
                       if s != "pass"})
    return out


# ---------------------------------------- 5. a unit test of the logic
def bridge_from_plan_lines(lines):
    """The build logic: plan lines (po, load, cases), several per pair
    when a planner split a load, summed to one row per pair."""
    acc = {}
    for po, ld, c in lines:
        acc[(po, ld)] = acc.get((po, ld), 0) + c
    return sorted((p, l, c) for (p, l), c in acc.items() if c > 0)
