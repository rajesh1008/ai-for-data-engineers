"""Chapter 47: build, buy and integration without capture. What
Westbrook holds and where each never-list line is enforced; three
options compared on the same questions (who holds the definitions,
the policy, the logs and the keys); an exit test run against each,
measuring what survives a move rather than scoring a vendor; what an
exit costs; open standards as exit insurance, and a standard that
moves; and the ownership policy gate and register lines 49 to 51.

The vendor, its catalogue and every supplier here are synthetic.
Nothing calls a model or a network. Earlier fixtures are read from
their own modules and are not edited.
"""

import dataclasses
import datetime as dt
import json

from . import evals34 as V
from . import gates37 as P
from . import incident43 as I
from . import never46 as N
from . import ontology28 as O
from . import release40 as R
from . import sqlgov as S
from . import tools32 as T

SEED = 470  # nothing here draws a random number
GATE = 47
REVIEW_ON = "2028-08-28"  # Monday: the build-buy review opens
ALLOWED_ON = "2028-08-31"  # Thursday: the ownership policy is allowed
RECORDED_ON = "2028-09-01"  # Friday: recorded before it is read
RETEST_EVERY = 180  # days between exit tests
OPTIONS = ("build", "buy", "contracts")
OFFER = "buy"  # the vendor's offer, as made
CHOSEN = "contracts"  # a bought runtime behind owned contracts


def day(s):
    return dt.date.fromisoformat(s)


# ------------------------------ 1. what Westbrook holds, and where
COMPONENTS = (
    "desk registry",
    "manifests",
    "proposal routing",
    "SQL guard",
)


def enforced_by(ln):
    """The components a line's test runs in (Chapter 46): N7 is
    checked in the SQL; the others by name on every surface and by
    refusing a proposal before it reaches a queue."""
    if ln.lid == "N7":
        return ("SQL guard",)
    return COMPONENTS[:3]


def definitions():
    """Every definition an agent reads: Chapter 28's object, link and
    action types and the governed metrics, as plain records."""
    out = []
    for name, ds, pk, label, props in O.OBJECT_TYPES:
        out.append(
            dict(
                kind="object",
                name=name,
                dataset=ds,
                key=pk,
                props=list(props),
            )
        )
    for name, a, b in O.LINK_TYPES:
        out.append(dict(kind="link", name=name, source=a, target=b))
    for a in O.ACTIONS:
        out.append(
            dict(
                kind="action",
                name=a.name,
                roles=list(a.roles),
                params=[p.name for p in a.params],
                criteria=list(a.criteria),
                owner=a.owner,
            )
        )
    for name, m in S.METRICS.items():
        out.append(
            dict(
                kind="metric",
                name=name,
                meaning=m["meaning"],
                sql=m["sql"],
                owner=m["owner"],
            )
        )
    return out


CREDENTIALS = (
    "warehouse read role",
    "ontology write-back",
    "carrier mail sender",
    "model provider key",
    "register signing key",
)


def holdings():
    """What Westbrook holds today, counted from the fixtures."""
    ds = definitions()
    kinds = {
        k: sum(d["kind"] == k for d in ds)
        for k in ("object", "link", "action", "metric")
    }
    es = N.register46()
    g = V.golden()
    return dict(
        definitions=len(ds),
        kinds=kinds,
        criteria=sum(len(a.criteria) for a in O.ACTIONS),
        lines=len(N.LINES),
        tools=len(T.TOOLS),
        register=len(es),
        head=es[-1]["chain"],
        traces=len(I.traffic()),
        credentials=len(CREDENTIALS),
        golden=len(g),
        golden_digest=V.set_digest(g),
        memory_stores=0,  # Chapter 27: the pilot keeps no memory
    )


# ----------------------------- 2. three options, the same questions
# (holder, form): "open" Westbrook reads it without the vendor;
# "export" the vendor exports it on request in its own shape;
# "none" it lives only in the vendor's runtime
PLACEMENT = {
    "build": dict(
        definitions=("Westbrook", "open"),
        policy=("Westbrook", "open"),
        logs=("Westbrook", "open"),
        keys=("Westbrook", "open"),
        golden=("Westbrook", "open"),
        memory=("Westbrook", "open"),
        runtime=("Westbrook", "open"),
    ),
    "buy": dict(
        definitions=("vendor", "export"),
        policy=("vendor", "none"),
        logs=("vendor", "export"),
        keys=("vendor", "none"),
        golden=("Westbrook", "open"),
        memory=("vendor", "none"),
        runtime=("vendor", "none"),
    ),
    "contracts": dict(
        definitions=("Westbrook", "open"),
        policy=("Westbrook", "open"),
        logs=("Westbrook", "open"),
        keys=("Westbrook", "open"),
        golden=("Westbrook", "open"),
        memory=("vendor", "export"),
        runtime=("vendor", "none"),
    ),
}

# on the offer, the vendor's semantic layer keeps these fields in its
# own extension block, outside the portable core (assumed)
VENDOR_EXT = ("criteria", "owner")

# the offer's default catalogue, beside the desk's tools and the
# ontology's three action types, which it serves through its own
# server (assumed)
VENDOR_DEFAULTS = (
    "search_documents",
    "summarise_thread",
    "create_ticket",
    "export_csv",
    "send_email",
    "share_with_workspace",
    "bulk_delete",
    "run_python",
)

# what each option's vendor export of a shadow trace keeps (assumed)
TRACE_FIELDS = {
    "build": ("n", "day", "decision", "tools", "review"),
    "buy": ("n", "day", "decision", "tools"),
    "contracts": ("n", "day", "decision", "tools", "review"),
}

# credentials Westbrook can rotate without asking the vendor
ROTATE = {
    "build": CREDENTIALS,
    "buy": ("register signing key",),
    "contracts": CREDENTIALS,
}

MEMORY_COLUMNS = ("author", "source", "scope", "expiry", "erasure")
MEMORY_EXPORT = {  # Table 27.3's columns the memory export carries
    "build": MEMORY_COLUMNS,
    "buy": ("source",),
    "contracts": MEMORY_COLUMNS,
}


def component_holder(option, comp):
    return PLACEMENT[option]["policy"][0]


def lines_held(option):
    """Lines whose every component Westbrook runs under the option."""
    return [
        ln.lid
        for ln in N.LINES
        if all(
            component_holder(option, c) == "Westbrook"
            for c in enforced_by(ln)
        )
    ]


# ----------------------------------------------- 3. the exit test
def export_definition(d, option):
    """An interchange document: a portable core, and an extension
    block that a reader outside the vendor ignores."""
    ext = VENDOR_EXT if option == OFFER else ()
    core = {k: v for k, v in d.items() if k not in ext}
    extn = {k: v for k, v in d.items() if k in ext}
    return dict(core=core, nonportable_extensions=extn)


def import_definition(doc):
    """A reader that does not know the vendor keeps the core only."""
    return dict(doc["core"])


def t_definitions(option):
    ds = definitions()
    lost, crit, owners = [], 0, 0
    for d in ds:
        back = import_definition(
            json.loads(json.dumps(export_definition(d, option)))
        )
        if P.digest(back) != P.digest(d):
            lost.append(d["name"])
            crit += (
                len(d.get("criteria", []))
                if "criteria" not in back
                else 0
            )
            owners += "owner" in d and "owner" not in back
    return dict(
        n=len(ds),
        kept=len(ds) - len(lost),
        lost=lost,
        criteria=crit,
        owners=owners,
    )


def runtime_surfaces(option):
    """The names an agent could reach after the move. Under the offer
    the vendor's catalogue is the surface; behind contracts the
    catalogue passes the host's manifest first."""
    cat = (
        set(VENDOR_DEFAULTS)
        | set(T.TOOLS)
        | {a.name for a in O.ACTIONS}
    )
    if option == "build":
        surf = N.surfaces()
        return {
            k: v for k, v in surf.items() if k != "ontology, recorded"
        }
    if option == OFFER:
        return {"vendor catalogue": cat}
    return {"vendor catalogue, after manifest M5": cat & N.ALLOW_M5}


def t_lines(option):
    surf = runtime_surfaces(option)
    hits = N.scan(surf)
    exposed = sorted({n for v in surf.values() for n in v})
    actions = [a.name for a in O.ACTIONS if a.name in exposed]
    return dict(
        held=lines_held(option),
        hits=hits,
        exposed=len(exposed),
        ontology_exposed=actions,
    )


def export_trace(t, option):
    rec = dict(
        n=t.n,
        day=t.day.isoformat(),
        decision=t.decision,
        tools=sorted(N.X.tools_of(t)),
        review=[e[1] for e in t.events if e[1].startswith("review.")],
    )
    return {k: rec[k] for k in TRACE_FIELDS[option]}


def t_logs(option, trs=None):
    trs = I.traffic() if trs is None else trs
    out = [json.loads(json.dumps(export_trace(t, option))) for t in trs]
    asks = [r for r in out if r["decision"] == "ask"]
    reviewed = sum(bool(r.get("review")) for r in asks)
    es = json.loads(json.dumps(N.register46()))
    return dict(
        traces=len(out),
        asks=len(asks),
        reviewed=reviewed,
        chain=P.verify_chain(es),
        head=es[-1]["chain"],
    )


CUTOVER_DAY = "2028-08-04"  # the last shadow day, replayed
CUTOVER_AT = 16 * 60  # 16:00
REVIEW_MINUTES = 60  # an ask waits this long for its reviewer (assumed)


def in_flight(trs=None):
    """Asks still waiting for a reviewer at the cutover."""
    trs = I.traffic() if trs is None else trs
    lo = CUTOVER_AT - REVIEW_MINUTES
    return [
        t
        for t in trs
        if t.day.isoformat() == CUTOVER_DAY
        and t.decision == "ask"
        and lo < R.start_minute(t) <= CUTOVER_AT
    ]


def t_cutover(option, trs=None):
    """Who holds an ask that is waiting at the cutover: the host
    carries it; a vendor's queue leaves with the vendor, and the new
    runtime asks again under a new identifier."""
    ws = in_flight(trs)
    held = PLACEMENT[option]["policy"][0] == "Westbrook"
    return dict(
        waiting=[(t.n, I.hhmm(R.start_minute(t))) for t in ws],
        carried=len(ws) if held else 0,
        lost=0 if held else len(ws),
        asked_twice=0 if held else len(ws),
    )


def t_keys(option):
    r = ROTATE[option]
    return dict(
        n=len(CREDENTIALS),
        rotate=len(r),
        vendor=[c for c in CREDENTIALS if c not in r],
    )


def t_golden(option):
    """The golden set is Westbrook's in every option, so the replay
    on a new runtime is scored against the same 300 questions."""
    g = V.golden()
    held = PLACEMENT[option]["golden"][0] == "Westbrook"
    return dict(n=len(g), digest=V.set_digest(g), held=held)


def t_memory(option):
    cols = MEMORY_EXPORT[option]
    return dict(
        columns=len(cols),
        missing=[c for c in MEMORY_COLUMNS if c not in cols],
    )


def exit_test(option, trs=None):
    trs = I.traffic() if trs is None else trs
    return dict(
        definitions=t_definitions(option),
        lines=t_lines(option),
        logs=t_logs(option, trs),
        cutover=t_cutover(option, trs),
        keys=t_keys(option),
        golden=t_golden(option),
        memory=t_memory(option),
    )


def exit_digest(results):
    return P.digest(results)


# ------------------------------------------------- 4. what it costs
EFFORT = dict(  # person-days, assumed
    definition=1.0,  # rewrite a definition whose meaning was lost
    criterion=0.5,  # re-derive one submission criterion
    line=3.0,  # rebuild the component a line's test runs in
    credential=0.5,  # rotate a credential through the vendor
    in_flight=0.25,  # reconcile one ask that was waiting
    memory_column=2.0,  # recover one missing column, if at all
    parallel_run=10.0,  # replay the golden set on the new runtime
)


def exit_cost(r):
    d, ln = r["definitions"], r["lines"]
    rows = [
        (
            "definitions to rewrite",
            len(d["lost"]),
            EFFORT["definition"],
        ),
        ("criteria to re-derive", d["criteria"], EFFORT["criterion"]),
        (
            "line components to rebuild",
            len(N.LINES) - len(ln["held"]),
            EFFORT["line"],
        ),
        (
            "credentials to rotate",
            len(r["keys"]["vendor"]),
            EFFORT["credential"],
        ),
        (
            "asks to reconcile",
            r["cutover"]["lost"],
            EFFORT["in_flight"],
        ),
        (
            "memory columns",
            len(r["memory"]["missing"]),
            EFFORT["memory_column"],
        ),
        ("parallel run on the golden set", 1, EFFORT["parallel_run"]),
    ]
    total = sum(n * e for _, n, e in rows)
    lost = r["logs"]["asks"] - r["logs"]["reviewed"]
    return rows, total, lost


RUNS = {  # what Westbrook must keep running under each option
    "build": (
        "agent runtime",
        "desk registry",
        "manifests",
        "proposal routing",
        "SQL guard",
        "register",
        "definition files",
        "credential vault",
        "golden set and graders",
    ),
    "buy": ("register", "golden set and graders"),
    "contracts": (
        "desk registry",
        "manifests",
        "proposal routing",
        "SQL guard",
        "register",
        "definition files",
        "credential vault",
        "golden set and graders",
    ),
}


# ------------- 5. open standards as exit insurance; a moving standard
@dataclasses.dataclass(frozen=True)
class Layer:
    name: str
    supplier: str  # under the chosen option (assumed, synthetic)
    standard: str  # the open format or protocol an exit runs through


LAYERS = (
    Layer("tables", "Warehouse W", "Iceberg table spec"),
    Layer("catalogue", "Warehouse W", "Iceberg REST catalog"),
    Layer("ingestion", "Supplier P", ""),
    Layer("transformation", "Supplier Q", "SQL models in Git"),
    Layer("metric definitions", "Supplier Q", "Ossie files"),
    Layer("ontology and actions", "Westbrook", "Westbrook's own files"),
    Layer("agent tools", "Westbrook", "MCP"),
    Layer("agent to agent", "carriers", "A2A"),
    Layer("agent runtime", "Vendor V", ""),
    Layer("model", "Provider M", ""),
)
MERGER = ("Supplier P", "Supplier Q", "Supplier PQ")


def layers_for(option):
    """Under the offer the vendor's platform also holds the metric
    definitions, the ontology's actions and the tools, served through
    its own server; the open exits for those layers go with it."""
    if option != OFFER:
        return LAYERS
    moved = (
        "metric definitions",
        "ontology and actions",
        "agent tools",
    )
    return tuple(
        Layer(ly.name, "Vendor V", "") if ly.name in moved else ly
        for ly in LAYERS
    )


def concentration(layers=LAYERS, merger=None):
    sup = [ly.supplier for ly in layers]
    if merger:
        a, b, ab = merger
        sup = [ab if s in (a, b) else s for s in sup]
    outside = [s for s in sup if s != "Westbrook"]
    top = max(set(outside), key=lambda s: (outside.count(s), s))
    return top, outside.count(top), len(layers)


def open_exits(layers=LAYERS):
    return [ly.name for ly in layers if ly.standard]


# the offer's MCP server documents these features (assumed); the
# 2026-07-28 specification removed or deprecated the first four
VENDOR_MCP = (
    "sessions (Mcp-Session-Id)",
    "initialize handshake",
    "HTTP+SSE transport",
    "logging",
    "tools",
)
CHANGED_2026_07_28 = {
    "sessions (Mcp-Session-Id)": "removed",
    "initialize handshake": "removed",
    "HTTP+SSE transport": "deprecated",
    "logging": "deprecated",
    "sampling": "deprecated",
    "roots": "deprecated",
}


def protocol_drift(features=VENDOR_MCP):
    return [
        (f, CHANGED_2026_07_28.get(f, "unchanged")) for f in features
    ]


# --------------------------------------- 6. the policy and the gate
POLICY47 = dict(
    option=CHOSEN,
    host="Westbrook: registry, manifests, routing, SQL guard, register,"
    " definition files, credential vault, golden set",
    runtime="bought: proposes; the host decides and records",
    definitions="open files Westbrook writes; the platform reads",
    memory="off in shadow; if enabled, Table 27.3's five columns",
    retest_every_days=RETEST_EVERY,
    exit_owner="Erik Lundgren",
    commercial_owner="Martin Hollings",
)

ROW_NAMES47 = (
    "every line runs in a component Westbrook holds",
    "no vendor default passes the manifest",
    "every definition survives an export",
    "every ask keeps its reviewer; register verifies",
    "no waiting ask is lost at the cutover",
    "Westbrook rotates every credential",
    "the exit test is on the register",
)


def policy47_digest(pol=None):
    return P.digest(POLICY47 if pol is None else pol)


def policy47_rows(option, es, trs=None):
    r = exit_test(option, trs)
    d, ln, lg = r["definitions"], r["lines"], r["logs"]
    cu, k = r["cutover"], r["keys"]
    on = any(e.get("digest") == exit_digest(r) for e in es)
    return [
        (
            ROW_NAMES47[0],
            len(ln["held"]) == len(N.LINES),
            f"{len(ln['held'])} of {len(N.LINES)}",
        ),
        (
            ROW_NAMES47[1],
            not ln["hits"],
            (
                "clear"
                if not ln["hits"]
                else ", ".join(f"{h[1]} ({h[2]})" for h in ln["hits"])
            ),
        ),
        (ROW_NAMES47[2], not d["lost"], f"{d['kept']} of {d['n']}"),
        (
            ROW_NAMES47[3],
            lg["reviewed"] == lg["asks"] and lg["chain"] is None,
            f"{lg['reviewed']} of {lg['asks']} asks",
        ),
        (
            ROW_NAMES47[4],
            not cu["lost"],
            f"{cu['carried']} carried, {cu['lost']} lost",
        ),
        (ROW_NAMES47[5], not k["vendor"], f"{k['rotate']} of {k['n']}"),
        (
            ROW_NAMES47[6],
            on,
            "recorded" if on else "not on the register",
        ),
    ]


def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register47(trs=None):
    """Chapter 46's 48 lines, then the review opened with the digest
    of the chosen option's exit test, the ownership policy allowed
    and recorded: lines 49 to 51."""
    es = N.register46()
    es = _line(
        es,
        REVIEW_ON,
        f"build-buy review BB-47-01 opened: {len(OPTIONS)} options,"
        " exit test",
        exit_digest(exit_test(CHOSEN, trs)),
    )
    es = P.append_event(
        es,
        GATE,
        "ownership",
        "none",
        policy47_digest(),
        ALLOWED_ON,
        "allowed by Linda Kessler; Martin Hollings concurs",
    )
    es = _line(
        es,
        RECORDED_ON,
        "ownership policy recorded before it is read",
        policy47_digest(),
    )
    return es


def next_retest(on=RECORDED_ON, every=RETEST_EVERY):
    return (day(on) + dt.timedelta(days=every)).isoformat()
