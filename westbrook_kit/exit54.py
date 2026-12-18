"""Chapter 54: choosing and exiting a platform. Westbrook runs the exit
test that Chapter 47 set on the four slice builds of Chapter 53, sorts
everything a build made into what carries (moves and runs elsewhere),
what reads (moves as text that must be rebuilt to run) and what stays
(behaviour no export contains), and turns the results into a rule for
choosing.

The export behaviours are modelled from documentation read on
2026-12-11 (Snowflake's Ossie read and write procedures, the Ossie
core specification and expression language, Databricks' Iceberg
reads and Genie management API, Snowflake's CREATE AGENT). No
platform was run, no export was taken and no model was called. Every
item, hour, rate, cap and date about Westbrook is assumed
(configs/ch54.yaml). It reuses Chapter 53's slice and register and
edits nothing.
"""

import datetime as dt
import functools

from . import gates37 as P
from . import slice53 as X

SEED = 540
GATE = 54
EXIT_ON = "2029-04-20"  # Friday: the exit test on the four builds
RULE_ON = "2029-05-01"  # Tuesday: the choosing rule recorded
DECIDED_ON = "2029-05-03"  # Thursday: the platform decision
RETEST_EVERY = 180  # days between exit tests (Chapter 47)
BUILDS = X.PLATFORMS
CARRIES, READS, STAYS = "carries", "reads", "stays"


# ------------------------------------------ 1. what leaving means
COMMON = (
    ("definition file", CARRIES),
    ("reference query and contract tests", CARRIES),
    ("golden set and register", CARRIES),
    ("deliveries table, open format", CARRIES),
)
CLASS = {
    "semantic view DDL": READS,
    "row access policy DDL": READS,
    "agent specification": READS,
    "MCP server definition": READS,
    "verified answers added in the app": READS,
    "conversation history": READS,
    "metric view YAML": READS,
    "Unity Catalog grants": READS,
    "Genie agent instructions": READS,
    "Genie benchmark questions": READS,
    "ai_classify output schema (2.1)": READS,
    "view DDL": READS,
    "data agent instructions": READS,
    "verified queries": READS,
    "glossary terms": READS,
    "view DDL and comment": READS,
    "row security policy": READS,
    "pipeline code for the model call": CARRIES,
    "MCP server for Westbrook's agent": CARRIES,
    "conversation history (Westbrook's log)": CARRIES,
}
BEHAVIOUR = {
    "snowflake": (
        "text-to-SQL behind the agent's analyst tool",
        "orchestration model chosen by 'auto'",
        "AI_CLASSIFY's model",
    ),
    "databricks": (
        "Genie's answer generation",
        "knowledge mining that suggests instructions",
        "ai_classify's model",
    ),
    "bigquery": (
        "the data agent's answer generation",
        "AI.IF's model",
    ),
    "postgres": (),
}


def items(build):
    """(artefact, class) for one build: Westbrook's common holdings,
    the build's inventory from Chapter 53, then the behaviour."""
    out = list(COMMON)
    out += [(a, CLASS[a]) for a, _held in X.INVENTORY[build]]
    out += [(b, STAYS) for b in BEHAVIOUR[build]]
    return out


def classes(build):
    got = {CARRIES: 0, READS: 0, STAYS: 0}
    for _a, c in items(build):
        got[c] += 1
    return got


@functools.lru_cache(maxsize=None)
def _ref():
    """Chapter 53's reference answer, computed once per run."""
    return tuple(X.reference().items())


def ref():
    return dict(_ref())


# ------------------------------- 2. tables carry, with a condition
COMMIT_EVERY = 20  # seconds between the build's daily commits
GEN_SECONDS = 125  # one asynchronous metadata generation (assumed)


def generations(n=31, every=COMMIT_EVERY, takes=GEN_SECONDS):
    """Commit i lands at i*every seconds. A commit starts a metadata
    generation only if none is running; a generation reflects the
    version at its start (as Databricks' Iceberg-reads page
    describes). Returns the versions an Iceberg reader can see."""
    seen, busy_until = [], -1
    for i in range(1, n + 1):
        t = i * every
        if t >= busy_until:
            seen.append(i)
            busy_until = t + takes
    return seen


def iceberg_view(rows=None, synced=False):
    """The rows an external reader sees: March days up to the last
    generated version, or all of them after a manual sync."""
    rows = X.deliveries() if rows is None else rows
    last = 31 if synced else generations()[-1]
    return [r for r in rows if r.promised.day <= last]


def table_check(synced=False):
    got = X.reference(iceberg_view(synced=synced))
    return dict(
        version=31 if synced else generations()[-1],
        rows=X.total(got)[1],
        on_time=X.total(got)[0],
        passed=got == ref(),
        missing=X.N - X.total(got)[1],
    )


# ------------------------- 3. the definition as an Ossie document
OSSIE_VERSION = "0.3.0.dev0"
TYPES = dict(
    sid="String",
    origin="String",
    customer="String",
    carrier="String",
    promised_at="DateTime",
    delivered_at="DateTime",
)


def metric_sql(d=None):
    d = d or X.DEFINITION
    lim = d["limit"] if d["unit"] == "second" else d["limit"] // 60
    return (
        f"AVG(CASE WHEN DATEDIFF({d['unit']}, promised_at, "
        f"delivered_at) <= {lim} THEN 1 ELSE 0 END)"
    )


def ossie(d=None):
    """Westbrook's definition written as a flat Ossie core document,
    every expression in the portable top-level `sql`."""
    d = d or X.DEFINITION
    fields = []
    for k, t in TYPES.items():
        f = dict(name=k, expression=dict(sql=k), datatype=t)
        if k in d["dimensions"]:
            f["dimension"] = dict(is_time=False)
            f["ai_context"] = dict(synonyms=list(d["dimensions"][k]))
        if t == "DateTime":
            f["dimension"] = dict(is_time=True)
        fields.append(f)
    metric = dict(
        name=d["metric"],
        expression=dict(sql=metric_sql(d)),
        description=d["rule"],
        datatype="Decimal",
    )
    return dict(
        version=OSSIE_VERSION,
        name="slice_on_time",
        datasets=[
            dict(
                name=d["table"],
                source="slice.deliveries",
                primary_key=["sid"],
                description=d["grain"],
                fields=fields,
                metrics=[metric],
            )
        ],
    )


def ossie_eval(doc, rows=None):
    """Evaluate the document's portable metric by the Ossie rule:
    DATEDIFF counts the boundaries of the part crossed (the same
    rule as Snowflake's), then compare per origin."""
    m = doc["datasets"][0]["metrics"][0]["expression"]["sql"]
    unit = m.split("DATEDIFF(")[1].split(",")[0]
    lim = int(m.split("<= ")[1].split(" ")[0])
    rows = X.deliveries() if rows is None else rows
    out = {}
    for r in rows:
        v = X.elapsed("snowflake", r.promised, r.delivered, unit)
        a, n = out.get(r.origin, (0, 0))
        out[r.origin] = (a + (v <= lim), n + 1)
    return dict(sorted(out.items()))


def portable_count(doc):
    """Fields and metrics a consumer can use with every extension and
    non-portable dialect ignored: those with a top-level `sql`."""
    fs = ms = 0
    for ds in doc.get("datasets", []):
        fs += sum(
            1 for f in ds.get("fields", []) if "sql" in f["expression"]
        )
        ms += sum(
            1 for m in ds.get("metrics", []) if "sql" in m["expression"]
        )
    ms += sum(
        1 for m in doc.get("metrics", []) if "sql" in m["expression"]
    )
    return fs, ms


# --------------- 4. the platform's own export, as its page reads
VQ_ADDED = 6  # verified answers added in Snowflake's app (assumed)
METRIC_LEVEL = "table"  # deliveries.on_time_rate is a table metric


def held():
    """Snowflake's semantic view as held after the fortnight: the
    generated rendering plus what was added in the app."""
    d = X.DEFINITION
    return dict(
        name="ON_TIME",
        table=d["table"],
        primary_key=["sid"],
        comment=d["grain"],
        dimensions={k: list(v) for k, v in d["dimensions"].items()},
        data_types={k: "VARCHAR" for k in d["dimensions"]},
        metric=dict(
            name=d["metric"], level=METRIC_LEVEL, expr=metric_sql(d)
        ),
        verified_queries=[f"VQ{i + 1}" for i in range(VQ_ADDED)],
        custom_instructions="answer by origin unless asked otherwise",
    )


def export_ossie(h=None):
    """SYSTEM$READ_OSSIE_YAML_FROM_SEMANTIC_VIEW as its page states:
    version 0.1.1 in the semantic_model wrapper, one SNOWFLAKE dialect
    entry per expression, synonyms, table-level metrics, verified
    queries and instructions in SNOWFLAKE custom_extensions, data
    types not included. Returns (document, ledger)."""
    h = h or held()
    led = []
    fields = []
    for k, syn in h["dimensions"].items():
        f = dict(
            name=k,
            expression=dict(
                dialects=[dict(dialect="SNOWFLAKE", expression=k)]
            ),
            dimension=dict(is_time=False),
            custom_extensions=[
                dict(vendor="SNOWFLAKE", content=dict(synonyms=syn))
            ],
        )
        fields.append(f)
        led += [(f"field {k}", "core, SNOWFLAKE dialect only")]
        led += [(f"synonyms of {k}", "SNOWFLAKE extension")]
        led += [(f"data type of {k}", "not included")]
    ds = dict(
        name=h["table"],
        source="slice.deliveries",
        primary_key=h["primary_key"],
        description=h["comment"],
        fields=fields,
    )
    led += [("dataset, key, description", "core")]
    m = dict(
        name=h["metric"]["name"],
        expression=dict(
            dialects=[
                dict(
                    dialect="SNOWFLAKE", expression=h["metric"]["expr"]
                )
            ]
        ),
    )
    doc = dict(version="0.1.1", semantic_model=[])
    model = dict(name=h["name"], datasets=[ds])
    if h["metric"]["level"] == "table":
        ds["custom_extensions"] = [
            dict(vendor="SNOWFLAKE", content=dict(metrics=[m]))
        ]
        led += [(f"metric {m['name']}", "SNOWFLAKE extension")]
    else:
        model["metrics"] = [m]
        led += [(f"metric {m['name']}", "core, SNOWFLAKE dialect only")]
    model["custom_extensions"] = [
        dict(
            vendor="SNOWFLAKE",
            content=dict(
                verified_queries=h["verified_queries"],
                custom_instructions=h["custom_instructions"],
            ),
        )
    ]
    led += [
        (
            f"{len(h['verified_queries'])} verified queries",
            "SNOWFLAKE extension",
        )
    ]
    led += [("custom instructions", "SNOWFLAKE extension")]
    doc["semantic_model"].append(model)
    return doc, led


def validate_03(doc):
    """What a reader of the 0.3.0.dev0 core schema says first."""
    errs = []
    if doc.get("version") != OSSIE_VERSION:
        errs.append(
            f"version {doc.get('version')} is not {OSSIE_VERSION}"
        )
    if "semantic_model" in doc:
        errs.append("semantic_model array not accepted")
    return errs


def migrate(doc):
    """The spec's migration: move the one model to the root, set the
    version, rename dialects and custom_extensions. A SNOWFLAKE
    entry stays a non-portable dialect; nothing gains a `sql`."""
    model = dict(doc["semantic_model"][0], version=OSSIE_VERSION)

    def fix(e):
        e = dict(e)
        if "dialects" in e.get("expression", {}):
            e["expression"] = dict(
                nonportable_dialects=e["expression"]["dialects"]
            )
        if "custom_extensions" in e:
            e["nonportable_extensions"] = [
                dict(vendor_name=x["vendor"], data=x["content"])
                for x in e.pop("custom_extensions")
            ]
        return e

    model = fix(model)
    model["datasets"] = []
    for ds in doc["semantic_model"][0]["datasets"]:
        ds = fix(ds)
        ds["fields"] = [fix(f) for f in ds["fields"]]
        model["datasets"].append(ds)
    model["metrics"] = [fix(m) for m in model.get("metrics", [])]
    return model


def drift(h=None):
    """What the platform holds that the generated rendering does not:
    the list to copy back through review."""
    h = h or held()
    return list(h["verified_queries"]) + ["custom instructions"]


# ----------------------- 5. agent configurations read, do not run
CONFIGS = {
    "snowflake": (
        ("models.orchestration: auto", STAYS),
        ("orchestration.budget", READS),
        ("instructions.response", READS),
        ("instructions.orchestration", READS),
        ("instructions.sample_questions (4)", CARRIES),
        ("tools: cortex_analyst_text_to_sql", STAYS),
        ("tool_resources: semantic_view", STAYS),
    ),
    "databricks": (
        ("warehouse_id", STAYS),
        ("data_sources.metric_views", STAYS),
        ("config.sample_questions (4)", CARRIES),
        ("instructions.text_instructions (3)", READS),
        ("instructions.example_question_sqls (5)", READS),
        ("instructions.sql_snippets.measures (1)", READS),
        ("benchmarks.questions (8), questions", CARRIES),
        ("benchmarks.questions (8), SQL answers", READS),
    ),
    "bigquery": (
        ("data source table", STAYS),
        ("instructions (3 blocks)", READS),
        ("verified queries (5)", READS),
        ("glossary terms (6)", CARRIES),
    ),
    "postgres": (
        ("Westbrook's agent reads the definition file", CARRIES),
    ),
}


def config_classes(build):
    got = {CARRIES: 0, READS: 0, STAYS: 0}
    for _k, c in CONFIGS[build]:
        got[c] += 1
    return got


# ---------------------------- 6. the exit test on the four builds
HOURS = {  # Erik's estimate to rebuild each item elsewhere (assumed)
    "verified answers added in the app": 3,
    "conversation history": 4,
    "Genie agent instructions": 4,
    "Genie benchmark questions": 3,
    "data agent instructions": 4,
    "verified queries": 3,
    "glossary terms": 1,
}
RERENDER = 2  # regenerate from the file and pass the reference test
TABLE = 3  # copy the table and check it against the reference
REPLAY = 6  # replay the golden set where a behaviour stays behind


def exit_hours(build):
    parts = dict(rerender=RERENDER, table=TABLE)
    parts["rebuild"] = sum(HOURS[a] for a in X.leaks(build))
    parts["replay"] = REPLAY if BEHAVIOUR[build] else 0
    parts["total"] = sum(parts.values())
    return parts


def exit_test(build):
    """Five checks, each pass or fail on Westbrook's own records."""
    t = table_check(synced=True)
    r = ref()
    return [
        ("table", t["passed"]),
        ("definition", ossie_eval(ossie()) == r),
        ("rendering", X.evaluate(build, X.render(build)) == r),
        ("leftovers priced", all(a in HOURS for a in X.leaks(build))),
        (
            "golden set",
            ("golden set and register", CARRIES) in items(build),
        ),
    ]


# ------------------------------ 7. exit cost grows while you stay
EDITS_PER_MONTH = 12  # made in a platform's console (assumed)
EDIT_HOURS = 0.5  # to rebuild one such edit elsewhere
COPY_BACK_DAYS = 7  # Chapter 53's condition: copied back within a week


def habit(days):
    """Short label for a copy-back habit."""
    return "none" if days is None else f"copy-back {days} d"


def outstanding(month, build, copy_back=COPY_BACK_DAYS):
    """Console edits still held only on the platform after `month`
    months. Westbrook's own host takes edits in the file."""
    if build == "postgres" or month == 0:
        return 0
    if copy_back is None:
        return EDITS_PER_MONTH * month
    return round(EDITS_PER_MONTH * min(copy_back, 30) / 30)


def hours_at(month, build, copy_back=COPY_BACK_DAYS):
    return exit_hours(build)["total"] + EDIT_HOURS * outstanding(
        month, build, copy_back
    )


def crossing(build, cap, copy_back=COPY_BACK_DAYS, months=12):
    for m in range(months + 1):
        if hours_at(m, build, copy_back) > cap:
            return m
    return None


# --------------------------------------- 8. the rule for choosing
CAP_SIGNING = 40  # exit hours allowed at signing (assumed)
CAP_YEAR = 80  # exit hours allowed after twelve months (assumed)


def rule():
    return dict(
        must="renders from the file and passes the reference test",
        exit="the exit test passes on Westbrook's records",
        signing=f"exit hours at signing at most {CAP_SIGNING}",
        year=f"exit hours at twelve months at most {CAP_YEAR}, "
        "under the copy-back rule",
        price="priced on the real workload, not on the slice",
    )


def choose(copy_back=COPY_BACK_DAYS):
    out = {}
    for b in BUILDS:
        ok_test = all(v for _k, v in exit_test(b))
        sign = exit_hours(b)["total"]
        year = hours_at(12, b, copy_back)
        out[b] = dict(
            test=ok_test,
            signing=sign,
            year=year,
            shortlisted=ok_test
            and sign <= CAP_SIGNING
            and year <= CAP_YEAR,
        )
    return out


# ------------------------------------------------ 9. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def results():
    return {
        b: dict(
            hours=exit_hours(b),
            checks=exit_test(b),
            classes=classes(b),
        )
        for b in BUILDS
    }


def register54():
    """Chapter 53's 69 lines, then three: the exit test on the four
    builds, the choosing rule, the platform decision. Lines 70-72."""
    es = X.register53()
    hrs = "/".join(str(exit_hours(b)["total"]) for b in BUILDS)
    es = _line(
        es,
        EXIT_ON,
        "exit test ET-54 on the four slice builds: all checks pass; "
        f"hours at signing {hrs}",
        P.digest(results()),
    )
    es = _line(
        es,
        RULE_ON,
        f"choosing rule: exit test, {CAP_SIGNING} hours at signing, "
        f"{CAP_YEAR} at twelve months with copy-back, real prices",
        P.digest(rule()),
    )
    ch = choose()
    n = sum(1 for v in ch.values() if v["shortlisted"])
    es = _line(
        es,
        DECIDED_ON,
        f"platform decision PD-54: definitions stay in the file; {n} "
        "of 4 shortlisted; nothing moves until priced",
        P.digest(ch),
    )
    return es


def next_retest(on=EXIT_ON, every=RETEST_EVERY):
    return (
        dt.date.fromisoformat(on) + dt.timedelta(days=every)
    ).isoformat()
