"""Chapter 12 (revision B12): when an agent proposes the definition.

Run: python -m westbrook_kit.propose12
Sections: 1 three metric proposals drafted by a stand-in agent from
the September query log, each with the evidence it carries; 2 the
gate re-runs that evidence on the rows each metric would aggregate;
3 states: rejected, accepted by checks, approved by a named owner;
4 the proposal that failed the grain test, and what would answer it.

The agent is a rule-based stand-in (no model is called), like
`grain.draft_model`. It reads saved queries and the catalogue, not
the rows, and it runs its uniqueness test on the first table a query
names. The orders, loads and bridge are Chapter 12's fixtures
(`grain.day`, `grain.orders`, `grain.database`), unchanged; the query
log, the owners and the on-time query are assumptions for the lesson
(configs/ch12.yaml, `proposals`).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from . import grain as G

# The September query log the agent reads (fixture): saved queries.
QUERY_LOG = (
    ("Q-0917-03", "yard planner",
     "select e.carrier, count(*) from carrier_eta e group by 1"),
    ("Q-0922-11", "account team",
     "select e.carrier, sum(o.order_value) from purchase_orders o "
     "join po_load_links b on b.po_number = o.po_number "
     "join carrier_eta e on e.load_ref = b.load_ref group by 1"),
    ("Q-0924-02", "account team",
     "select e.customer, avg(e.arrived <= e.appt + 30) "
     "from carrier_eta e group by 1"),
)

# The catalogue as the agent reads it: a table's grain and key.
CATALOGUE = {
    "carrier_eta": ("load", "load_ref"),
    "purchase_orders": ("purchase_order", "po_number"),
    "po_load_links": ("order_load", "po_number, load_ref"),
}
# Who may approve a metric at each grain (named owners, Chapter 12's
# cards). On-time has no owner: the definitions are not agreed (Q05).
OWNERS = {"load": "Erik Lundgren", "purchase_order": "Ray Marchant"}
NO_OWNER = {"on_time_share_by_customer":
            "on-time is not agreed per customer (Q05)"}
NAMES = {"count(*)": "loads", "sum(o.order_value)": "order_value",
         "avg(e.arrived <= e.appt + 30)": "on_time_share"}
COL = {"e.carrier": "carrier", "e.customer": "customer"}


@dataclass
class Proposal:
    pid: str
    metric: str
    expr: str
    by: str
    relation: str           # the rows the metric aggregates (FROM ...)
    grain: str              # declared grain, from the first table
    key: str
    queries_read: list
    tests_run: list         # (test, result) as the agent ran them
    drafted_by: str = "agent"
    state: str = "proposed"
    checks: list = field(default_factory=list)
    approved_by: str | None = None
    approved_digest: str | None = None

    def definition(self):
        return dict(metric=self.metric, expr=self.expr, by=self.by,
                    relation=self.relation, grain=self.grain)

    def digest(self):
        s = json.dumps(self.definition(), sort_keys=True)
        return hashlib.sha256(s.encode()).hexdigest()[:12]


# ------------------------------------ 1. the stand-in agent's drafts
def draft_proposals(con, log=QUERY_LOG):
    """One proposal per saved query: the aggregate becomes the metric,
    the grouped column its dimension, the first table's catalogued
    grain its grain. The agent's one test is the catalogue's key on
    that first table, run on the table itself."""
    out = []
    for i, (qid, _, sql) in enumerate(log, 1):
        m = re.match(r"select (\S+), (.+?) from (\w+) (\w+)(.*) "
                     r"group by 1", sql)
        dim, expr, first, alias, rest = m.groups()
        grain, key = CATALOGUE[first]
        name = f"{NAMES[expr]}_by_{COL[dim]}"
        rows = G.rows_per_key(con, first, key)
        out.append(Proposal(
            f"P{i}", name, expr, dim, f"{first} {alias}{rest}", grain,
            key, [qid],
            [(f"unique({first}.{key})", "pass" if rows == 1 else "fail")]))
    return out


# ----------------------------- 2. the gate re-runs the evidence itself
def recheck(con, p):
    """The gate's checks, each run by the gate on the rows the metric
    aggregates, not on the table the agent named: evidence attached;
    the declared grain holds (one row per key in the relation); a sum
    reconciles with the same sum at the declared grain."""
    res = [("evidence", bool(p.queries_read and p.tests_run), "")]
    rel = p.relation
    alias = rel.split()[1]
    keycol = f"{alias}.{p.key}" if "," not in p.key else p.key
    most = con.execute(f"select max(c) from (select count(*) c from "
                       f"{rel} group by {keycol})").fetchone()[0]
    res.append(("grain", most == 1, f"most rows per {p.key} {most}"))
    if p.expr.startswith("sum("):
        col = p.expr[4:-1].split(".")[1]
        tot = con.execute(f"select {p.expr} from {rel}").fetchone()[0]
        base = rel.split()[0]
        at = con.execute(f"select sum({col}) from {base}").fetchone()[0]
        res.append(("reconciles", abs(tot - at) < 0.01,
                    f"${tot:,.0f} by the metric, ${at:,.0f} at the grain"))
    p.checks = res
    p.state = ("accepted by checks" if all(ok for _, ok, _ in res)
               else "rejected")
    return res


# ---------------------------------- 3. approval is a person's decision
class NotApproved(Exception):
    pass


def approve(p, by):
    """Approval binds a named owner to one digest of the definition.
    The drafter cannot approve, a rejected proposal cannot be approved,
    and a metric with no agreed owner stays accepted, not approved."""
    if p.state != "accepted by checks":
        raise NotApproved(f"{p.pid}: a {p.state} proposal")
    if by == p.drafted_by:
        raise NotApproved(f"{p.pid}: the drafter cannot approve")
    if p.metric in NO_OWNER:
        raise NotApproved(f"{p.pid}: no owner, {NO_OWNER[p.metric]}")
    if OWNERS.get(p.grain) != by:
        raise NotApproved(f"{p.pid}: {by} does not own {p.grain}")
    p.state, p.approved_by, p.approved_digest = "approved", by, p.digest()
    return p


def in_force(p):
    """An approval holds only for the definition that was approved."""
    return p.state == "approved" and p.approved_digest == p.digest()


def main():
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    con = G.database(loads, pos, links)
    ps = draft_proposals(con)

    print("== 1. Three proposals drafted from the September query log")
    for p in ps:
        print(f"{p.pid} {p.metric}")
        print(f"   {p.expr} by {p.by}")
        print(f"   read {', '.join(p.queries_read)}; "
              f"declared grain {p.grain}")
        for t, r in p.tests_run:
            print(f"   agent's test: {t} {r}")

    print("== 2. The gate re-runs the evidence on the rows it sums")
    for p in ps:
        print(f"{p.pid} over {p.relation.split()[0]}"
              + (" and 2 joins" if "join" in p.relation else ""))
        for name, ok, note in recheck(con, p):
            mark = "pass" if ok else "FAIL"
            if name == "reconciles":
                print(f"   {name:<10} {mark}")
                print(f"     {note}")
            else:
                print(f"   {name:<10} {mark}" + (f"  {note}" if note else ""))

    print("== 3. Accepted by checks is not approved")
    for p, who in zip(ps, ("Erik Lundgren", "Ray Marchant",
                           "Kasia Dziedzic")):
        was = p.state
        try:
            approve(p, who)
            print(f"{p.pid} {was}; approved by {who}")
            print(f"   digest {p.approved_digest}")
        except NotApproved as e:
            why = str(e).split(": ", 1)[1] if ": " in str(e) else str(e)
            print(f"{p.pid} {p.state}; {who} cannot approve:")
            print(f"   {why}")
    try:
        approve(ps[2], "agent")
    except NotApproved as e:
        print(f"P3 approved by the agent: refused, "
              f"{str(e).split(': ')[1]}")
    ps[0].expr = "count(distinct e.load_ref)"
    print(f"P1 edited after approval: approval in force "
          f"{in_force(ps[0])}")
    print(f"   digest now {ps[0].digest()}")

    print("== 4. What would answer P2 at its grain")
    p2 = ps[1]
    print(f"P2 {p2.metric}: {p2.checks[1][2]} (declared 1)")
    try:
        G.compile_metric("order_value", "carrier")
    except G.FanOut as e:
        msg = str(e)
        print("layer: order_value by carrier refused;")
        print("  use: " + msg.split("use: ")[1])
    sql = G.compile_metric("allocated_order_value", "carrier")
    rows = con.execute(sql).fetchall()
    print(f"allocated_order_value by carrier, {len(rows)} carriers:")
    for c, v in rows:
        print(f"  {c:<17} ${v:>12,.0f}")
    print(f"  total             ${sum(v for _, v in rows):>12,.0f}")


if __name__ == "__main__":
    main()
