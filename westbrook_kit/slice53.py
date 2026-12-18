"""Chapter 53: the same slice on Snowflake, Databricks, BigQuery and
Postgres. One slice of Westbrook's work (March 2029 deliveries, the
on-time metric, the claim notes and their damage question, a row
policy, a freshness check and the register) is written once as a
definition and rendered for four platforms. The reference answer is
computed by running SQL in SQLite on the box; the four renderings are
generated text that no platform executed, and their arithmetic is
evaluated by reading the rendered expression and applying the rule
each platform's documentation states (pages read 2026-12-11).

Nothing here calls a model, a network or a vendor. Every delivery,
note verdict, inventory line and date is assumed (configs/ch53.yaml).
It reuses Chapter 23's notes and stand-in model, Chapter 52's
register and the fixture names of Chapter 1, and edits none of them.
"""

import dataclasses
import datetime as dt
import hashlib
import math
import re
import sqlite3

from . import adopt52 as A
from . import fixtures as F
from . import gates37 as P
from . import semantic23 as S

SEED = 530  # every hash below starts with it; no random draw anywhere
GATE = 53
MONTH = "2029-03"
N = 4800  # deliveries in March 2029 in the slice
GRACE_SECONDS = 1800  # on time: delivered no more than 30 minutes late
OPEN_DATE = "2029-04-10"  # Tuesday: comparison SC-53 opened
RULE_DATE = "2029-04-17"  # Tuesday: the AI function rule fixed
RECORD_DATE = "2029-04-19"  # Thursday: the comparison recorded
ERROR_STOP = 0.02  # an AI function run with more errors than this stops
RENAME_FROM = dt.date(2029, 3, 15)  # schema change in section 6

ON_TIME = {
    "CHI-04": 0.93,
    "CHI-11": 0.89,
    "IND-02": 0.95,
    "MKE-01": 0.84,
    "STL-07": 0.91,
}
PLATFORMS = ("snowflake", "databricks", "bigquery", "postgres")


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


# ------------------------------------------------ 1. the deliveries
@dataclasses.dataclass(frozen=True)
class Delivery:
    sid: str
    origin: str
    customer: str
    carrier: str
    promised: dt.datetime
    delivered: dt.datetime


def deliveries():
    """March 2029. Promise times come from the planner and delivered
    times from the dock feed; both carry seconds."""
    rows = []
    for i in range(N):
        origin = F.WAREHOUSES[int(_u(i, "o") * len(F.WAREHOUSES))]
        customer = F.CUSTOMERS[int(_u(i, "c") * len(F.CUSTOMERS))]
        carrier = F.CARRIERS[int(_u(i, "k") * len(F.CARRIERS))]
        day = 1 + int(_u(i, "d") * 31)
        promised = dt.datetime(2029, 3, day, 6, 0) + dt.timedelta(
            minutes=int(_u(i, "p") * 14 * 60),
            seconds=int(_u(i, "ps") * 60),
        )
        if _u(i, "t") < ON_TIME[origin]:
            late = int(_u(i, "e") * 151) - 120  # -120 to +30 minutes
        else:
            late = 31 + int(_u(i, "l") ** 2 * 480)  # most just late
        delivered = promised + dt.timedelta(
            minutes=late,
            seconds=int(_u(i, "ds") * 60) - promised.second,
        )
        rows.append(
            Delivery(
                f"WB-29{i:05d}",
                origin,
                customer,
                carrier,
                promised,
                delivered,
            )
        )
    return rows


# ------------------------------------------------ 2. the definition
DEFINITION = dict(
    metric="on_time_rate",
    owner="Ray Marchant",
    table="deliveries",
    grain="one row per delivered shipment",
    rule="delivered at most 1,800 seconds after the promise",
    unit="second",
    limit=GRACE_SECONDS,
    dimensions=dict(
        origin=("warehouse", "depot", "site"),
        customer=("account", "client"),
        carrier=("haulier",),
    ),
    row_policy="an account manager sees only the customers they hold",
    freshness="the dock feed has landed within the last 30 minutes",
)


def def_digest(d=None):
    return P.digest(d or DEFINITION)


def reference(rows=None, by="origin", missing=None):
    """Run the definition as SQL in SQLite. `missing` drops a column
    from the table first (section 6). Returns {key: (on_time, n)}."""
    rows = deliveries() if rows is None else rows
    con = sqlite3.connect(":memory:")
    cols = ["sid", "origin", "customer", "carrier", "promised_at"]
    cols += ["delivered_at"]
    if missing:
        cols.remove(missing)
    con.execute(f"CREATE TABLE deliveries ({', '.join(cols)})")
    for r in rows:
        rec = dict(
            sid=r.sid,
            origin=r.origin,
            customer=r.customer,
            carrier=r.carrier,
            promised_at=r.promised.isoformat(" "),
            delivered_at=(
                r.delivered.isoformat(" ") if r.delivered else None
            ),
        )
        con.execute(
            f"INSERT INTO deliveries VALUES ({','.join('?' * len(cols))})",
            [rec[c] for c in cols],
        )
    sql = (
        f"SELECT {by}, SUM(CASE WHEN ROUND((julianday(delivered_at) "
        "- julianday(promised_at)) * 86400) <= "
        f"{DEFINITION['limit']} THEN 1 ELSE 0 END), COUNT(*) "
        f"FROM deliveries GROUP BY {by} ORDER BY {by}"
    )
    out = {k: (a, n) for k, a, n in con.execute(sql)}
    con.close()
    return out


def total(res):
    return sum(a for a, _n in res.values()), sum(
        n for _a, n in res.values()
    )


# ------------------------------------------------ 3. four renderings
DIFF = {
    # platform: (template, which argument is subtracted, doc rule)
    "snowflake": (
        "DATEDIFF('{unit}', promised_at, delivered_at)",
        "part",  # compares the named part, ignores smaller parts
    ),
    "databricks": (
        "timestampdiff({UNIT}, promised_at, delivered_at)",
        "whole",  # whole elapsed units
    ),
    "bigquery": (
        "TIMESTAMP_DIFF(delivered_at, promised_at, {UNIT})",
        "whole",  # decimals truncated, as the page reads
    ),
    "postgres": (
        "EXTRACT(EPOCH FROM (delivered_at - promised_at)){per}",
        "exact",  # total seconds in the interval
    ),
}


def diff_expr(platform, unit):
    tpl, _rule = DIFF[platform]
    per = "" if unit == "second" else " / 60"
    return tpl.format(unit=unit, UNIT=unit.upper(), per=per)


def render(platform, d=None):
    """The definition as each platform would hold it. Only clauses
    shown in the platform's own documentation are used."""
    d = d or DEFINITION
    limit = d["limit"] if d["unit"] == "second" else d["limit"] // 60
    case = [
        f"CASE WHEN {diff_expr(platform, d['unit'])}",
        f"  <= {limit} THEN 1 ELSE 0 END)",
    ]
    dims = d["dimensions"]
    if platform == "snowflake":
        lines = ["CREATE OR REPLACE SEMANTIC VIEW slice.on_time"]
        lines += [" TABLES (", "  deliveries AS slice.deliveries"]
        lines += [
            "   PRIMARY KEY (sid)",
            f"   COMMENT = '{d['grain']}'",
        ]
        lines += [" )", " DIMENSIONS ("]
        for k, syn in dims.items():
            s = ", ".join(f"'{x}'" for x in syn)
            lines += [f"  deliveries.{k} AS {k}"]
            lines += [f"   WITH SYNONYMS = ({s}),"]
        lines[-1] = lines[-1].rstrip(",")
        lines += [" )", " METRICS ("]
        lines += [f"  deliveries.{d['metric']} AS AVG("]
        lines += ["    " + c for c in case]
        lines += [f"   COMMENT = '{d['rule']}'", " );"]
    elif platform == "databricks":
        lines = ["version: 1.1", "source: slice.deliveries", "fields:"]
        for k, syn in dims.items():
            lines += [f"  - name: {k}", f"    expr: {k}"]
            lines += [f"    synonyms: [{', '.join(syn)}]"]
        lines += ["measures:", f"  - name: {d['metric']}"]
        lines += ["    expr: >-", "      AVG("]
        lines += ["        " + c for c in case]
        lines += [f"    comment: {d['rule']}"]
    elif platform == "bigquery":
        lines = ["CREATE OR REPLACE VIEW slice.on_time AS", "SELECT"]
        lines += [f"  {k}," for k in dims]
        lines += ["  AVG("] + ["    " + c for c in case]
        lines[-1] += f" AS {d['metric']}"
        lines += ["FROM slice.deliveries"]
        lines += [f"GROUP BY {', '.join(dims)};"]
        lines += ["-- data agent: synonyms as instructions, verified"]
        lines += ["-- queries over slice.on_time"]
    else:
        lines = ["CREATE OR REPLACE VIEW slice.on_time AS", "SELECT"]
        lines += [f"  {k}," for k in dims]
        lines += ["  AVG("] + ["    " + c for c in case]
        lines[-1] += f" AS {d['metric']}"
        lines += ["FROM slice.deliveries"]
        lines += [f"GROUP BY {', '.join(dims)};"]
        lines += ["COMMENT ON VIEW slice.on_time IS"]
        lines += [f"  '{d['rule']}';"]
        lines += ["-- synonyms stay in the definition file"]
    return lines


_PAT = {
    "snowflake": r"DATEDIFF\('(\w+)', (\w+), (\w+)\)",
    "databricks": r"timestampdiff\((\w+), (\w+), (\w+)\)",
    "bigquery": r"TIMESTAMP_DIFF\((\w+), (\w+), (\w+)\)",
    "postgres": r"EXTRACT\(EPOCH FROM \((\w+) - (\w+)\)\)( / 60)?",
}


def parse(platform, lines):
    """Read the rendered expression back: (later, earlier, unit,
    limit). The evaluator trusts the text, not the generator."""
    text = "\n".join(lines)
    m = re.search(_PAT[platform], text)
    if platform == "snowflake":
        unit, earlier, later = m.groups()
    elif platform == "databricks":
        unit, earlier, later = m.groups()
    elif platform == "bigquery":
        later, earlier, unit = m.groups()
    else:
        later, earlier, per = m.groups()
        unit = "minute" if per else "second"
    limit = int(re.search(r"<= (\d+) THEN", text).group(1))
    return later, earlier, unit.lower(), limit


def _value(r, name):
    return r.delivered if name == "delivered_at" else r.promised


def elapsed(platform, a, b, unit):
    """b minus a in `unit`, by the rule the platform's page states."""
    rule = DIFF[platform][1]
    secs = (b - a).total_seconds()
    if unit == "second":
        return secs
    if rule == "part":  # minute part only: drop the seconds of each
        fa = a.replace(second=0, microsecond=0)
        fb = b.replace(second=0, microsecond=0)
        return (fb - fa).total_seconds() // 60
    if rule == "whole":
        return math.trunc(secs / 60)
    return secs / 60


def truth_damage(ns=None):
    ns = notes() if ns is None else ns
    return sum(1 for n in ns if n["truth"] is True)


def evaluate(platform, lines, rows=None, by="origin"):
    rows = deliveries() if rows is None else rows
    later, earlier, unit, limit = parse(platform, lines)
    out = {}
    for r in rows:
        v = elapsed(
            platform, _value(r, earlier), _value(r, later), unit
        )
        k = getattr(r, by)
        a, n = out.get(k, (0, 0))
        out[k] = (a + (v <= limit), n + 1)
    return dict(sorted(out.items()))


def first_draft():
    """Ray's first renderings counted minutes, as the old SQL did."""
    return dict(DEFINITION, unit="minute")


def disagreements(d=None):
    """Rows on which a platform's rendering differs from the
    reference, for each platform."""
    d = d or DEFINITION
    rows = deliveries()
    ref = [
        (r.delivered - r.promised).total_seconds() <= GRACE_SECONDS
        for r in rows
    ]
    res = {}
    for p in PLATFORMS:
        later, earlier, unit, limit = parse(p, render(p, d))
        got = [
            elapsed(p, _value(r, earlier), _value(r, later), unit)
            <= limit
            for r in rows
        ]
        res[p] = sum(x != y for x, y in zip(ref, got))
    return res


def shared_lines():
    """Lines that appear, after trimming, in all four renderings."""
    sets = [set(x.strip() for x in render(p)) for p in PLATFORMS]
    return len(set.intersection(*sets))


# ------------------------------------------------ 4. where it lives
HOMES = {
    # platform: [(home, what of the definition it holds)]
    "snowflake": [
        ("semantic view", "dimensions, synonyms, metric, comments"),
        ("row access policy", "the row policy"),
    ],
    "databricks": [
        ("metric view", "fields, synonyms, measure, comment"),
        ("Genie agent", "instructions, example SQL, benchmarks"),
        ("Unity Catalog", "grants and the row policy"),
    ],
    "bigquery": [
        ("view", "dimensions and the metric, grouping fixed"),
        ("data agent", "instructions, glossary, verified queries"),
        ("row access policy", "the row policy"),
    ],
    "postgres": [
        ("view and comment", "dimensions, metric, rule as comment"),
        ("row security policy", "the row policy"),
    ],
}
FILE_HOME = ("definition file", "all of it; read by Westbrook's agent")


# ------------------------------------------------ 5. AI function
FUNC = {
    "snowflake": "AI_FILTER",
    "databricks": "ai_classify (version 2.1)",
    "bigquery": "AI.IF",
    "postgres": "none in core; the pipeline calls the model",
}


def notes():
    return S.make_notes()


def ai_run(ns=None):
    """One stand-in call per note, identical on every platform."""
    ns = notes() if ns is None else ns
    v, calls, _usd = S.run_filter(ns, "P53")
    return v, calls


def ai_outcomes(platform, configured, ns=None):
    """Counts for 'how many notes describe damage' as each function's
    error contract would deliver them. Returns a dict."""
    ns = notes() if ns is None else ns
    if platform == "postgres":
        settled, queue, calls, _usd = S.cascade(ns)
        yes = sum(1 for x in settled.values() if x is True)
        return dict(
            yes=yes,
            dropped=0,
            routed=len(queue),
            failed=False,
            calls=calls,
        )
    v, calls = ai_run(ns)
    errors = sum(1 for x in v.values() if x is None)
    yes = sum(1 for x in v.values() if x is True)
    if not configured:  # in a WHERE clause, with no options
        return dict(
            yes=yes, dropped=errors, routed=0, failed=False, calls=calls
        )
    failed = errors / len(ns) > ERROR_STOP
    return dict(
        yes=0 if failed else yes,
        dropped=0,
        routed=0 if failed else errors,
        failed=failed,
        calls=calls,
    )


def golden_check(ns=None):
    """Chapter 23's golden sample read against the same verdicts."""
    import random

    ns = notes() if ns is None else ns
    gs = random.Random(S.SEED + 1).sample(ns, S.GOLDEN)
    v, _ = ai_run(ns)
    right = sum(1 for n in gs if v[n["i"]] == n["truth"])
    null = sum(1 for n in gs if v[n["i"]] is None)
    return right, null, len(gs)


# ------------------------------------------------ 6. schema changes
def renamed(rows=None):
    """From 15 March the source writes delivered_ts; delivered_at is
    kept by schema evolution and arrives empty."""
    rows = deliveries() if rows is None else rows
    return [
        (
            dataclasses.replace(r, delivered=None)
            if r.delivered.date() >= RENAME_FROM
            else r
        )
        for r in rows
    ]


def new_code(rows=None):
    """From 15 March the new dock at St Louis sends STL-07B."""
    rows = deliveries() if rows is None else rows
    return [
        (
            dataclasses.replace(r, origin="STL-07B")
            if r.origin == "STL-07"
            and r.delivered.date() >= RENAME_FROM
            else r
        )
        for r in rows
    ]


def tests(rows):
    """Westbrook's three contract tests on the slice's table."""
    known = set(ON_TIME)
    return dict(
        not_null=sum(1 for r in rows if r.delivered is None),
        accepted=sum(1 for r in rows if r.origin not in known),
        rows=len(rows),
    )


def change_table():
    out = []
    base = total(reference())
    out.append(("none", base, "-", tests(deliveries())))
    try:
        reference(missing="delivered_at")
        res = "ran"
    except sqlite3.OperationalError as e:
        res = f"error: {str(e).split(':')[0]}"
    out.append(("column dropped", None, res, tests(deliveries())))
    rr = renamed()
    out.append(
        ("renamed, old kept", total(reference(rr)), "ran", tests(rr))
    )
    nc = new_code()
    out.append(
        ("new origin code", total(reference(nc)), "ran", tests(nc))
    )
    return out


def stl(rows):
    res = reference(rows)
    return res.get("STL-07", (0, 0))


# ------------------------------------------------ 7. what each leaks
# The inventory Westbrook kept after the four builds (assumed): each
# artefact, and whether its text is in Westbrook's repository.
INVENTORY = {
    "snowflake": [
        ("semantic view DDL", True),
        ("row access policy DDL", True),
        ("agent specification", True),
        ("MCP server definition", True),
        ("verified answers added in the app", False),
        ("conversation history", False),
    ],
    "databricks": [
        ("metric view YAML", True),
        ("Unity Catalog grants", True),
        ("Genie agent instructions", False),
        ("Genie benchmark questions", False),
        ("ai_classify output schema (2.1)", True),
        ("conversation history", False),
    ],
    "bigquery": [
        ("view DDL", True),
        ("row access policy DDL", True),
        ("data agent instructions", False),
        ("verified queries", False),
        ("glossary terms", False),
        ("conversation history", False),
    ],
    "postgres": [
        ("view DDL and comment", True),
        ("row security policy", True),
        ("pipeline code for the model call", True),
        ("MCP server for Westbrook's agent", True),
        ("conversation history (Westbrook's log)", True),
    ],
}


def leaks(platform):
    return [a for a, held in INVENTORY[platform] if not held]


def inventory_digest():
    return P.digest({p: INVENTORY[p] for p in PLATFORMS})


def ai_rule():
    return dict(
        details="every AI function call returns its error details",
        stop=f"a run with more than {ERROR_STOP:.0%} errors stops",
        route="the remaining errors go to the review queue",
        functions=FUNC,
    )


# ------------------------------------------------ 8. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def comparison():
    return dict(
        definition=def_digest(),
        renderings={p: P.digest(render(p)) for p in PLATFORMS},
        reference=P.digest(sorted(reference().items())),
        inventory=inventory_digest(),
    )


def register53():
    """Westbrook's 66 lines, then three: comparison SC-53 opened, the
    AI function rule fixed, the comparison recorded. Lines 67 to 69."""
    es = A.register52()
    es = _line(
        es,
        OPEN_DATE,
        "slice comparison SC-53 opened: one definition, four "
        "renderings, the reference answer from SQL on the box",
        def_digest(),
    )
    es = _line(
        es,
        RULE_DATE,
        "AI function rule: error details on every call; over "
        f"{ERROR_STOP:.0%} errors stops the run; the rest to review",
        P.digest(ai_rule()),
    )
    n = sum(len(leaks(p)) for p in PLATFORMS)
    es = _line(
        es,
        RECORD_DATE,
        f"slice comparison SC-53 recorded: 4 builds, {n} artefacts "
        "held only on a platform; no platform chosen",
        P.digest(comparison()),
    )
    return es


def next_retest():
    return A.next_retest()
