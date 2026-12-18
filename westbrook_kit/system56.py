"""Chapter 56 fixtures: Westbrook's whole system as data. Components,
owners, edges, the audit event each memory write and each action must
emit, and the checks that read the drawing against the records. The
three action types come from Chapter 28 (ontology28), the owners from
Chapter 55 (board55) and the register from Chapters 37 to 55. Nothing
is called; no model, network or vendor. Everything is synthetic."""

from . import board55 as B
from . import gates37 as P
from . import ontology28 as O

SEED = 560
GATE = 56
BOARD_ON = "2029-08-02"

# component -> (layer, owner id or team, audit events it must emit)
COMPONENTS = {
    "sources": ("ingest", "E-1031", ("load.completed",)),
    "contracts": ("ingest", "E-2042", ("contract.checked",)),
    "lakehouse": ("store", "E-1188", ("job.run",)),
    "lineage": ("store", "E-1188", ("lineage.run_event",)),
    "freshness": ("govern", "E-1188", ("freshness.verdict",)),
    "figure_page": ("serve", "E-0907", ("page.issued", "page.withheld")),
    "board_pack": ("serve", "E-0907", ("pack.checked",)),
    "agent": ("agent", "AI programme", ("agent.step",)),
    "memory_store": ("agent", "AI programme", ("memory.write", "memory.read", "memory.erase")),
    "action_layer": ("act", "operations", ("action.requested", "action.applied", "action.refused")),
    "audit_log": ("govern", "internal audit", ("audit.append",)),
    "register": ("govern", "AI programme", ("gate.recorded",)),
}
EDGES = (
    ("sources", "contracts"), ("contracts", "lakehouse"),
    ("lakehouse", "lineage"), ("lakehouse", "freshness"),
    ("lineage", "figure_page"), ("freshness", "figure_page"),
    ("figure_page", "board_pack"), ("lakehouse", "agent"),
    ("figure_page", "agent"), ("agent", "memory_store"),
    ("memory_store", "agent"), ("agent", "action_layer"),
    ("action_layer", "lakehouse"), ("board_pack", "register"),
    ("memory_store", "audit_log"), ("action_layer", "audit_log"),
    ("figure_page", "audit_log"), ("register", "audit_log"),
)
# every component writes to the audit log by name
AUDITED = tuple(sorted(COMPONENTS))

# UML class view: class -> (attributes, operations)
CLASSES = {
    "Memory": (("id", "kind", "author", "source", "written", "expires"), ("admit", "serve", "erase")),
    "ActionType": ("name owner roles params criteria writeback side_effect".split(), ("check", "apply")),
    "AuditEvent": ("seq actor component name subject chain".split(), ("append", "verify")),
    "FigurePage": ("figure lineage freshness owners exceptions served".split(), ("issue", "withhold")),
}
# sequence: one agent-assisted action, each step with the event it logs
SEQUENCE = (
    ("analyst", "agent", "ask: why is carrier X late", "agent.step"),
    ("agent", "memory_store", "read prior note on carrier X", "memory.read"),
    ("agent", "memory_store", "write note: dispute open", "memory.write"),
    ("agent", "action_layer", "request hold_load", "action.requested"),
    ("action_layer", "action_layer", "check criteria in order", "action.applied"),
)
CALLERS = {"agent": ("operations lead",), "analyst": ("operations lead",)}


def owner_id(c):
    return COMPONENTS[c][1]


def owners_check(components=None):
    cs = components or COMPONENTS
    return sorted(c for c, v in cs.items() if not v[1])


def orphans(components=None, edges=EDGES):
    cs = components or COMPONENTS
    seen = {x for e in edges for x in e}
    return sorted(c for c in cs if c not in seen)


def bad_edges(components=None, edges=EDGES):
    cs = components or COMPONENTS
    return [e for e in edges if e[0] not in cs or e[1] not in cs]


def unaudited(components=None):
    """Components that write state but declare no audit event."""
    cs = components or COMPONENTS
    return sorted(c for c, v in cs.items() if not v[2])


def write_paths(edges=EDGES):
    """Edges whose target changes state: memory writes and actions."""
    return [e for e in edges if e[1] in ("memory_store", "action_layer")]


def audit_coverage(components=None, edges=EDGES):
    cs = components or COMPONENTS
    res = []
    for s, t in write_paths(edges):
        ev = cs[t][2] if t in cs else ()
        res.append((s, t, bool(ev)))
    return res


def action_rows():
    return [
        (a.name, a.owner, "|".join(a.roles), a.writeback)
        for a in O.ACTIONS
    ]


def replay(sequence=SEQUENCE, caller="analyst", components=None):
    """Run the sequence and return the hash-chained audit events. A
    step whose event is not declared by its component is refused."""
    cs = components or COMPONENTS
    log, prev = [], "0" * 12
    for i, (a, b, what, ev) in enumerate(sequence, 1):
        if ev not in cs[b][2] and ev not in cs[a][2]:
            log.append(dict(seq=i, refused=ev))
            continue
        body = dict(seq=i, actor=a, component=b, event=ev, what=what)
        prev = P.entry_hash(prev, body)
        log.append(dict(body, chain=prev))
    return log


def verify(log):
    prev = "0" * 12
    for e in log:
        if "refused" in e:
            continue
        body = {k: v for k, v in e.items() if k != "chain"}
        prev = P.entry_hash(prev, body)
        if prev != e["chain"]:
            return False
    return True


def mermaid(components=None, edges=EDGES):
    cs = components or COMPONENTS
    lines = ["flowchart LR"]
    for c, v in sorted(cs.items()):
        lines.append(f"  {c}[{c}<br/>{v[1]}]")
    lines += [f"  {a} --> {b}" for a, b in edges]
    return "\n".join(lines)


def drawing_digest():
    return P.digest(dict(c={k: list(v) for k, v in COMPONENTS.items()}, e=EDGES))


def register56():
    es = B.register55()
    body = dict(
        gate=GATE,
        recorded=BOARD_ON,
        kind=f"board: one drawing of the whole system, {len(COMPONENTS)} "
        f"components, {len(owners_check())} without an owner, "
        f"{len(orphans())} orphans; accepted",
        digest=drawing_digest(),
    )
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]
