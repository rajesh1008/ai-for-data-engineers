"""Lineage at table, column and run level (Chapter 14), part 2.

A declared table-level graph (what the data team knows), a column-level
map for the bridge's `cases`, run-level records of builds and reads in
the OpenLineage run-cycle shape (job, run, state, input and output
dataset versions), and the question INC-1019 left open: which readers
used `po_load_links` while it was partial or doubled on 14 October.
The query history is a seeded fixture; the graph walks and the join of
reads to table versions are real code. Deterministic and synthetic.

Sections: 1 declared lineage; 2 column lineage; 3 the 14 October
versions and the query history; 4 run-level impact and taint.
"""
from __future__ import annotations

import random
from collections import defaultdict

# ---------------------------------------------------- 1. declared edges
EDGES = (   # (upstream, downstream)
    ("tms_plan", "po_load_links"), ("tms_loads", "po_load_links"),
    ("po_load_links", "order_composition"),
    ("carrier_estimates", "order_composition"),
    ("po_load_links", "dock_board"), ("tms_loads", "dock_board"),
    ("po_load_links", "customer_portal"),
    ("po_load_links", "carrier_recon"),
    ("carrier_estimates", "carrier_recon"),
    ("carrier_estimates", "delay_alerts"),
    ("tms_loads", "delay_alerts"),
    ("carrier_recon", "freight_accruals"),
    ("order_composition", "order_answers"),
)
DECLARED_READERS = {   # service account -> job that reads the bridge
    "svc-agent": "order_composition", "svc-dock-bi": "dock_board",
    "svc-recon": "carrier_recon", "svc-portal": "customer_portal",
}
UNDECLARED_READERS = {  # found in query history, in no lineage record
    "svc-legacy-score": "carrier scorecard (2017)",
    "svc-tmp-export": "unknown",
    "svc-ml-eta": "ETA feature job (a data scientist's)",
}


def downstream(edges, start, depth=None):
    """Every table that reads `start`, directly or through others,
    with its distance in hops."""
    kids = defaultdict(list)
    for a, b in edges:
        kids[a].append(b)
    seen, frontier, d = {}, [start], 0
    while frontier and (depth is None or d < depth):
        d += 1
        nxt = []
        for t in frontier:
            for k in kids[t]:
                if k not in seen:
                    seen[k] = d
                    nxt.append(k)
        frontier = nxt
    return seen


def upstream(edges, start):
    return downstream([(b, a) for a, b in edges], start)


# ---------------------------------------------------- 2. column lineage
COLUMN_EDGES = (   # (upstream column, downstream column, how)
    ("tms_plan.cases", "po_load_links.cases", "sum by po and load"),
    ("tms_plan.po_number", "po_load_links.po_number", "copy"),
    ("tms_plan.load_ref", "po_load_links.load_ref", "copy"),
    ("po_load_links.cases", "order_composition.cases_on_load", "copy"),
    ("po_load_links.cases", "dock_board.cases_expected", "sum by load"),
    ("po_load_links.cases", "carrier_recon.cases_billed_basis", "sum"),
    ("carrier_recon.cases_billed_basis", "freight_accruals.amount",
     "times rate"),
    ("order_composition.cases_on_load", "order_answers.text",
     "template"),
)


def column_sources(col):
    """Root columns a column is built from, and how it is built."""
    ups = [(a, h) for a, b, h in COLUMN_EDGES if b == col]
    if not ups:
        return [(col, "root")]
    out = []
    for a, h in ups:
        out += column_sources(a)
    return out


def column_impact(col):
    """Columns that depend on `col`, directly or not."""
    seen, frontier = [], [col]
    while frontier:
        c = frontier.pop(0)
        for a, b, _ in COLUMN_EDGES:
            if a == c and b not in seen:
                seen.append(b)
                frontier.append(b)
    return seen


# --------------------------- 3. the 14 October versions and the reads
VERSIONS = (   # (version, from minute of day, to, rows, state)
    ("b-1013", 0, 132, 1272, "complete"),
    ("b-1014-partial", 132, 400, 812, "partial"),
    ("b-1014-doubled", 400, 450, 2084, "doubled"),
    ("b-1014-final", 450, 1440, 1272, "complete"),
)
READ_PLAN = (  # account, first minute, last, mean gap in minutes
    ("svc-agent", 120, 600, 6), ("svc-dock-bi", 300, 600, 15),
    ("svc-recon", 130, 600, 20), ("svc-portal", 120, 600, 1),
    ("svc-legacy-score", 360, 600, 45),
    ("svc-tmp-export", 210, 225, 0.2),
    ("svc-ml-eta", 150, 600, 10),
)
BURST = {"svc-portal": 6, "svc-tmp-export": 1, "svc-dock-bi": 14,
         "svc-recon": 9, "svc-ml-eta": 4, "svc-legacy-score": 3,
         "svc-agent": 1}   # queries per run of that account


def version_at(minute):
    for v, a, b, rows, state in VERSIONS:
        if a <= minute < b:
            return v, rows, state
    return VERSIONS[-1][0], VERSIONS[-1][3], VERSIONS[-1][4]


def query_history(seed=141):
    """Reads of po_load_links on 14 October between 02:00 and 10:00
    from the warehouse's query history: (minute, account, queries).
    Counts are generated; no real log is used."""
    rng = random.Random(seed)
    out = []
    for acct, a, b, gap in READ_PLAN:
        t = float(a)
        while t < b:
            out.append((int(t), acct, BURST[acct]))
            t += max(0.2, rng.expovariate(1 / gap)) if gap < 1 \
                else gap + rng.choice((-1, 0, 0, 1)) * (gap > 3)
    return sorted(out)


def reads_by_version(history):
    """Queries per (account, state) when each read is joined to the
    version live at its minute."""
    tab = defaultdict(int)
    for t, acct, n in history:
        tab[(acct, version_at(t)[2])] += n
    return tab


# ------------------------------------------ 4. run records and taint
def run_events(history):
    """OpenLineage-shaped run records for the reads of registered
    jobs: each has a run id, a COMPLETE state, the version it read and
    the dataset it wrote. Undeclared accounts emit nothing, which is
    the gap."""
    ev = []
    for i, (t, acct, n) in enumerate(history):
        if acct in DECLARED_READERS:
            v, rows, state = version_at(t)
            ev.append(dict(run=f"r{i:04d}", job=DECLARED_READERS[acct],
                           state="COMPLETE", minute=t, queries=n,
                           input=("po_load_links", v), rows=rows,
                           output=DECLARED_READERS[acct]))
    return ev


def impact(events, bad_states=("partial", "doubled")):
    """Runs that read a bad version, grouped by job, and the datasets
    their outputs taint (walked down the declared graph)."""
    ver_state = {v: s for v, _, _, _, s in VERSIONS}
    hit = [e for e in events if ver_state[e["input"][1]] in bad_states]
    jobs = defaultdict(int)
    for e in hit:
        jobs[e["job"]] += 1
    tainted = set()
    for j in jobs:
        tainted.add(j)
        tainted |= set(downstream(EDGES, j))
    return hit, dict(jobs), sorted(tainted)


def dark_readers(history, bad_states=("partial", "doubled")):
    """Accounts in the query history with no run record, and their
    queries in the bad windows."""
    tab = reads_by_version(history)
    out = {}
    for acct in UNDECLARED_READERS:
        out[acct] = sum(n for (a, s), n in tab.items()
                        if a == acct and s in bad_states)
    return out
