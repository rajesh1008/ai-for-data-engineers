"""Modelling, grain and the semantic layer (Chapter 12).

Purchase orders split across loads and loads that carry several
orders, on Chapter 10's estimate day replayed as Tuesday 6 October;
an SQLite copy of the three tables, the fan-out a naive join causes,
Q02 answered at the grain the customer asked, relationships tested on
the data, a small semantic layer whose compiler refuses fan-out joins,
the question bank checked against it, metric cards, and the Harrow &
Pike and Saltmarsh cases. Deterministic and synthetic; no model is
called. `draft_model` is a rule-based stand-in for a model asked to
draft a semantic model from a schema.

Sections: 1 orders, loads and the bridge; 2 SQLite and the fan-out;
3 Q02 at the customer's grain; 4 relationships tested on the data;
5 the semantic layer; 6 the question bank against the layer; 7 the
October validation re-run; 8 metric cards; 9 a drafted model;
10 Harrow & Pike; 11 Saltmarsh.
"""
from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass, field

from . import contracts as C
from . import feeds as F
from . import streams as S

PELLHAM, HALVORSEN = "Pellham Foods", "Halvorsen Home"
PELLHAM_SHARE = 0.55              # share of the day's loads for Pellham
LOADS_PER_PO = ((1, 65), (2, 22), (3, 9), (4, 4))   # (loads, weight)
HORIZON = 120                     # Q02's validated horizon (Ch11)


# ------------------------------------- 1. orders, loads and the bridge
def day(seed=12):
    """The estimate day's messages, each load's final estimate, its
    arrival at the gate (Chapter 11's seeded arrivals) and a customer."""
    msgs = S.estimate_day(seed=seed)
    actual = C.actual_arrivals(msgs)
    last = {}
    for m in sorted(msgs, key=lambda m: (m.sent, m.recv)):
        last[m.load] = m
    r = random.Random(120)
    loads = {}
    for k in sorted(last):
        m = last[k]
        cust = PELLHAM if r.random() < PELLHAM_SHARE else HALVORSEN
        loads[k] = dict(load=k, carrier=m.carrier, appt=m.appt,
                        eta=m.eta, arrived=actual[k], customer=cust)
    return msgs, loads


def orders(loads, seed=121):
    """Purchase orders for each customer. An order is split over one to
    four of the customer's loads; every load carries at least one order,
    and some carry several. Returns (orders, links): orders maps the PO
    number to customer, cases and value; links are (po, load, cases)."""
    r = random.Random(seed)
    pos, links = {}, []
    for cust, start in ((PELLHAM, 4472001), (HALVORSEN, 58101)):
        pool = sorted(k for k, v in loads.items() if v["customer"] == cust)
        bare = list(pool)
        r.shuffle(bare)
        n = 0
        while bare or n < len(pool) * 0.9:
            k = r.choices([a for a, _ in LOADS_PER_PO],
                          [w for _, w in LOADS_PER_PO])[0]
            first = bare.pop() if bare else r.choice(pool)
            rest = r.sample([x for x in pool if x != first], k - 1)
            po = (f"PO {start + n}" if cust == PELLHAM
                  else f"H-{start + n}")
            price = round(r.uniform(28, 64), 2)
            cases = 0
            for ld in [first] + rest:
                c = r.randint(40, 600)
                links.append((po, ld, c))
                cases += c
                if ld in bare:
                    bare.remove(ld)
            pos[po] = dict(customer=cust, cases=cases,
                           value=round(cases * price, 2))
            n += 1
    return pos, links


def bridge_summary(loads, pos, links):
    per_po, per_load = {}, {}
    for po, ld, _ in links:
        per_po[po] = per_po.get(po, 0) + 1
        per_load[ld] = per_load.get(ld, 0) + 1
    return dict(loads=len(loads), orders=len(pos), links=len(links),
                split=sum(v > 1 for v in per_po.values()),
                shared=sum(v > 1 for v in per_load.values()),
                max_loads=max(per_po.values()),
                max_orders=max(per_load.values()))


# ------------------------------------------ 2. SQLite and the fan-out
def database(loads, pos, links):
    """An in-memory copy of the three tables at their own grains."""
    con = sqlite3.connect(":memory:")
    con.executescript("""
      create table carrier_eta (load_ref text, carrier text,
        customer text, eta int, appt int, arrived int);
      create table purchase_orders (po_number text, customer text,
        cases int, order_value real);
      create table po_load_links (po_number text, load_ref text,
        cases int);""")
    con.executemany("insert into carrier_eta values (?,?,?,?,?,?)",
                    [(v["load"], v["carrier"], v["customer"], v["eta"],
                      v["appt"], v["arrived"]) for v in loads.values()])
    con.executemany("insert into purchase_orders values (?,?,?,?)",
                    [(k, v["customer"], v["cases"], v["value"])
                     for k, v in pos.items()])
    con.executemany("insert into po_load_links values (?,?,?)", links)
    return con


NAIVE_SQL = """select count(*), sum(o.order_value)
from purchase_orders o
join po_load_links b on b.po_number = o.po_number
join carrier_eta e on e.load_ref = b.load_ref
where o.customer = ?"""

RIGHT_SQL = """select count(*), sum(order_value)
from purchase_orders where customer = ?"""


def fan_out(con, customer=PELLHAM):
    """The day's orders and order value due at a customer, by a join
    across the bridge and at the orders' own grain."""
    n1, v1 = con.execute(NAIVE_SQL, (customer,)).fetchone()
    n2, v2 = con.execute(RIGHT_SQL, (customer,)).fetchone()
    return (n1, v1), (n2, v2)


def by_hour(con, customer=PELLHAM, allocate=True):
    """Order value by the hour each load is expected: allocated by the
    load's share of the order's cases, or the whole order counted in
    every hour one of its loads arrives (the naive join)."""
    share = "b.cases * 1.0 / o.cases" if allocate else "1"
    q = f"""select e.eta / 60, sum(o.order_value * {share})
      from purchase_orders o
      join po_load_links b on b.po_number = o.po_number
      join carrier_eta e on e.load_ref = b.load_ref
      where o.customer = ? group by 1 order by 1"""
    return dict(con.execute(q, (customer,)).fetchall())


# ------------------------------------- 3. Q02 at the customer's grain
def eta_at(msgs, t):
    """The estimate in force for each load at minute t."""
    out = {}
    for m in sorted(msgs, key=lambda m: (m.sent, m.recv)):
        if m.recv <= t:
            out[m.load] = m.eta
    return out


def contacts(loads, pos, links, seed=122):
    """Chapter 7's 50 sampled Q02 contacts (Pellham 28, Halvorsen 22),
    each naming a load or a purchase order. Pellham's buyers ask by
    purchase order (SH-3); Halvorsen's mostly by load or bill of lading
    (SH-1), and some by order. No order or load is asked about twice."""
    r = random.Random(seed)
    out = []
    for cust, n, p_po in ((PELLHAM, C.Q02_CELLS[PELLHAM], 0.75),
                          (HALVORSEN, C.Q02_CELLS[HALVORSEN], 0.40)):
        cpos = sorted(k for k, v in pos.items() if v["customer"] == cust)
        clds = sorted(k for k, v in loads.items() if v["customer"] == cust)
        kinds = ["order" if r.random() < p_po else "load"
                 for _ in range(n)]
        po_refs = iter(r.sample(cpos, kinds.count("order")))
        ld_refs = iter(r.sample(clds, kinds.count("load")))
        for k in kinds:
            out.append((cust, k, next(po_refs if k == "order"
                                      else ld_refs)))
    return out


def answer(msgs, loads, links, kind, ref, grain):
    """Answer Q02 at the validated horizon, two hours before the first
    of the order's loads reached the gate. The load-grain answer
    resolves an order to its first linked load (the first row of the
    join); the order-grain answer is the latest estimate across the
    order's loads, which is when the order is complete. Chapter 11's
    rules hold at both grains: a Prairie Express load is declined, and
    an estimate more than the horizon (plus 30 minutes) ahead gets the
    appointment window, not a time.
    Returns (outcome, minutes from the truth or None, loads)."""
    lds = [ref] if kind == "load" else sorted(
        ld for po, ld, _ in links if po == ref)
    t = min(loads[ld]["arrived"] for ld in lds) - HORIZON
    est = eta_at(msgs, t)
    truth = max(loads[ld]["arrived"] for ld in lds)
    use = lds[:1] if grain == "load" else lds
    if any(loads[ld]["carrier"] == "Prairie Express" for ld in use):
        return "declined", None, len(lds)
    if any(est[ld] - t > HORIZON + C.WITHIN for ld in use):
        return "window", None, len(lds)
    err = max(est[ld] for ld in use) - truth
    return ("right" if abs(err) <= C.WITHIN else "wrong"), err, len(lds)


OUTCOMES = ("right", "wrong", "window", "declined")


def q02_scores(msgs, loads, links, cs):
    """Outcomes at each grain for each customer and kind of contact,
    with the number of contacts about orders split across loads."""
    out = {}
    for cust, kind, ref in cs:
        row = out.setdefault((cust, kind), dict(
            n=0, split=0, load=dict.fromkeys(OUTCOMES, 0),
            order=dict.fromkeys(OUTCOMES, 0)))
        row["n"] += 1
        for g in ("load", "order"):
            o, _, n = answer(msgs, loads, links, kind, ref, g)
            row[g][o] += 1
        row["split"] += n > 1
    return out


# ------------------------------ 4. relationships tested on the data
def rows_per_key(con, table, key):
    """The largest number of rows sharing one value of `key`."""
    return con.execute(f"select max(c) from (select count(*) c "
                       f"from {table} group by {key})").fetchone()[0]


def relationship(con, left, right, key):
    """The cardinality of left-to-right on `key`, measured: 'one' on a
    side where no key value repeats, 'many' where one does."""
    a = "one" if rows_per_key(con, left, key) == 1 else "many"
    b = "one" if rows_per_key(con, right, key) == 1 else "many"
    return f"{a}_to_{b}"


# ----------------------------------------------- 5. the semantic layer
@dataclass
class Model:
    """A semantic model: a table, the entity its rows are one of (the
    grain), the entities it joins to (many-to-one), its measures and
    its dimensions."""
    table: str
    grain: str
    key: str
    joins: dict = field(default_factory=dict)     # entity -> column
    measures: dict = field(default_factory=dict)  # name -> SQL
    dims: dict = field(default_factory=dict)      # name -> SQL


LAYER = {
    "purchase_order": Model(
        "purchase_orders", "purchase_order", "po_number",
        measures={"orders": "count(*)",
                  "order_value": "sum(order_value)"},
        dims={"customer": "customer",
              "order_complete_hour":
                  "(select max(e.eta) / 60 from po_load_links b join "
                  "carrier_eta e on e.load_ref = b.load_ref where "
                  "b.po_number = purchase_orders.po_number)"}),
    "order_load": Model(
        "po_load_links", "order_load", "po_number, load_ref",
        joins={"purchase_order": "po_number", "load": "load_ref"},
        measures={"allocated_order_value":
                  "sum(po_load_links.cases * 1.0 / purchase_orders.cases"
                  " * purchase_orders.order_value)",
                  "allocated_cases": "sum(po_load_links.cases)"}),
    "load": Model(
        "carrier_eta", "load", "load_ref",
        measures={"loads": "count(*)"},
        dims={"eta_hour": "carrier_eta.eta / 60",
              "carrier": "carrier_eta.carrier",
              "load_customer": "carrier_eta.customer"}),
}


class FanOut(Exception):
    pass


def owner(name, kind):
    for ent, m in LAYER.items():
        if name in getattr(m, kind):
            return ent, m
    raise KeyError(name)


def compile_metric(metric, by, where=None):
    """SQL for a metric grouped by a dimension. A dimension may come
    from the metric's own model or from an entity the model joins to
    many-to-one; any other path repeats the metric's rows and is
    refused, as a fan-out, with the measures that could answer."""
    ent, m = owner(metric, "measures")
    dent, d = owner(by, "dims")
    if dent != ent and dent not in m.joins:
        alt = [k for e, x in LAYER.items() if dent in x.joins
               and ent in x.joins for k in x.measures]
        raise FanOut(f"{metric} is one row per {m.grain}; grouping by "
                     f"{by} ({d.grain}) would repeat it; use: "
                     + ", ".join(alt))
    sql = f"select {d.dims[by]}, {m.measures[metric]}\nfrom {m.table}"
    for e, col in m.joins.items():
        t = LAYER[e]
        sql += (f"\njoin {t.table} on {t.table}.{t.key}"
                f" = {m.table}.{col}")
    if where:
        sql += f"\nwhere {where}"
    return sql + "\ngroup by 1 order by 1"


# ------------------------------- 6. the question bank against the layer
BANK_NEEDS = [  # (question, customer, grain asked, measure, dimension)
    ("Q02 when will it arrive?", PELLHAM, "purchase order",
     None, "order_complete_hour"),
    ("Q02 when will it arrive?", HALVORSEN, "load", None, "eta_hour"),
    ("Q02 when will it arrive?", HALVORSEN, "purchase order",
     None, "order_complete_hour"),
    ("Q05 on-time percentage", PELLHAM, "load",
     "on_time_share", "load_customer"),
    ("Value due today, by hour", PELLHAM, "purchase order",
     "order_value", "eta_hour"),
    ("Value due today, by hour", PELLHAM, "order and load",
     "allocated_order_value", "eta_hour"),
    ("Orders still open, by carrier", HALVORSEN, "purchase order",
     "orders", "carrier"),
]


def bank_check():
    """Each question the bank needs at the grain the customer asks:
    answered by the layer, or declined with the reason."""
    out = []
    for q, cust, grain, meas, dim in BANK_NEEDS:
        try:
            owner(dim, "dims")
        except KeyError:
            out.append((q, cust, grain, f"declines: no dimension {dim}"))
            continue
        if meas is None:
            out.append((q, cust, grain, f"answers: {dim}"))
            continue
        try:
            owner(meas, "measures")
            compile_metric(meas, dim)
            out.append((q, cust, grain, f"answers: {meas} by {dim}"))
        except KeyError:
            out.append((q, cust, grain, f"declines: no metric {meas}"))
        except FanOut:
            out.append((q, cust, grain,
                        f"refused: {meas} by {dim} fans out"))
    return out


# ---------------------------------- 7. the October validation re-run
OCTOBER_SEED, OCTOBER_ARRIVALS = 13, 26   # Wednesday 7 October


def october_validation():
    msgs = S.estimate_day(seed=OCTOBER_SEED)
    return C.validate(msgs, C.actual_arrivals(msgs, OCTOBER_ARRIVALS))


# ----------------------------------------------------- 8. metric cards
METRIC_PROMISES = ("grain", "definition", "keys_tested", "additivity",
                   "freshness", "readers")


@dataclass
class MetricCard(F.Card):
    """A feed card (Chapter 9) whose promises are a metric's."""
    promises: dict = field(default_factory=dict)

    def gaps(self):
        g = [p for p in METRIC_PROMISES
             if self.promises.get(p) is False]
        return (["owner"] if not self.owner else []) + g


def metric_cards(stage="25 September"):
    no = dict.fromkeys(METRIC_PROMISES, False)
    out = [
        MetricCard("estimated arrival (load)", "carrier_eta",
                   "Erik Lundgren", dict(no, grain=True, definition=True,
                                         freshness=True)),
        MetricCard("order arrival (purchase order)", "none", None,
                   dict(no)),
        MetricCard("order value due", "BI workbook join", None,
                   dict(no, definition=True)),
    ]
    if stage == "16 October":
        out[0].promises.update(keys_tested=True, additivity=True,
                               readers=True)
        out[1].owner, out[1].mechanism = "Kasia Dziedzic", "layer"
        out[1].promises.update(dict.fromkeys(METRIC_PROMISES, True))
        out[1].promises["freshness"] = False   # bridge rebuilt nightly
        out[2].owner, out[2].mechanism = "Ray Marchant", "layer"
        out[2].promises.update(dict.fromkeys(METRIC_PROMISES, True))
    return out


# ------------------------------------------------ 9. a drafted model
def draft_model(con):
    """Stand-in for a model asked to 'draft a semantic model from this
    schema': it reads names and types, not rows. Columns ending in
    _ref or _number look like identifiers, so every join on one is
    declared one-to-one; every numeric column is declared summable."""
    tables = ("purchase_orders", "po_load_links", "carrier_eta")
    cols = {t: [(r[1], r[2]) for r in
                con.execute(f"pragma table_info({t})")] for t in tables}
    rels = []
    for i, a in enumerate(tables):
        for b in tables[i + 1:]:
            for c, _ in cols[a]:
                if c in dict(cols[b]) and c.endswith(("_ref", "_number")):
                    rels.append((a, b, c, "one_to_one"))
    sums = [(t, c) for t in tables for c, ty in cols[t]
            if ty.lower() in ("int", "real")]
    return rels, sums


ADDITIVE = {("purchase_orders", "cases"), ("purchase_orders",
            "order_value"), ("po_load_links", "cases")}


def grade_model(con, rels, sums):
    tested = [(a, b, c, d, relationship(con, a, b, c))
              for a, b, c, d in rels]
    right = sum(d == t for *_, d, t in tested)
    bad_sums = [x for x in sums if x not in ADDITIVE]
    return tested, right, bad_sums


# ---------------------------------------------------- 10. Harrow & Pike
TAX = C.TAX
PROMO_ONE, PROMO_TWO = 0.30, 0.08    # orders with one or two promotions


def revenue_three_ways():
    """Exercise 9.4's day of orders (feeds.harrow_orders), three ways:
    gross bookings (every order at its first value, cancelled or not),
    Finance's daily revenue (net of adjustments and cancellations,
    sales tax included, the figure Rachel's $25,000 rule is against)
    and revenue net of sales tax (the ledger's). Dollars."""
    o = F.harrow_orders()
    gross = sum(a for t, a, j, g, l in o) / 100
    net = sum(a + j for t, a, j, g, l in o if not g) / 100
    return gross, net, net / (1 + TAX)


def harrow_promotions(seed=124):
    """Pantry's raw-schema answer to 'revenue yesterday' when its SQL
    joins orders to order_promotions (an order has 0, 1 or 2): each
    two-promotion order is counted twice. Dollars."""
    r = random.Random(seed)
    o = [a + j for t, a, j, g, l in F.harrow_orders() if not g]
    net = sum(o) / 100
    joined = 0
    for v in o:
        x = r.random()
        joined += v * (2 if x < PROMO_TWO else 1)
    return net, joined / 100


PANTRY_60 = {  # Harrow's sixty-question baseline, classified by hand
    "answered by a governed metric": 31,
    "declined: no metric defined yet": 11,
    "declined: definition not agreed": 6,
    "declined: outside Pantry's scope": 12,
}
PANTRY_RAW_FANOUT = 9   # of the 31, raw-schema join paths that fan out


# --------------------------------------------------------- 11. Saltmarsh
def saltmarsh_stops(seed=125, consignments=1_200, split=0.07):
    """A week of Saltmarsh consignments; a split consignment is
    delivered in two stops, and the second can fail. Dana's assistant
    counted delivery-stop rows. Returns consignments, stop rows, stops
    delivered, consignments fully delivered, and consignments with a
    delivered stop that were not fully delivered (the assistant said
    'delivered' to each of them)."""
    r = random.Random(seed)
    stops = done_stops = done = partial = 0
    for _ in range(consignments):
        n = 2 if r.random() < split else 1
        ok = [r.random() > 0.03 for _ in range(n)]
        stops += n
        done_stops += sum(ok)
        done += all(ok)
        partial += any(ok) and not all(ok)
    return consignments, stops, done_stops, done, partial


# ------------------------------------------- 12. answers as text, defs
def order_answer(msgs, loads, links, po, grain):
    """What the agent says about an order at the validated horizon:
    at load grain, the first linked load's estimate as if it were the
    order's; at order grain, each load, with an estimate only inside
    the horizon and the appointment otherwise."""
    lds = sorted(ld for p, ld, _ in links if p == po)
    t = min(loads[ld]["arrived"] for ld in lds) - HORIZON
    est = eta_at(msgs, t)
    hm = S.hm
    if grain == "load":
        return t, [f"{po}: estimated arrival {hm(est[lds[0]])}"]
    out = [f"{po}: {len(lds)} loads"]
    for ld in sorted(lds, key=lambda x: est[x]):
        cases = sum(c for p, x, c in links if p == po and x == ld)
        v = loads[ld]
        if v["carrier"] == "Prairie Express":
            when = f"appointment {hm(v['appt'])}, no estimate offered"
        elif est[ld] - t > HORIZON + C.WITHIN:
            when = f"appointment {hm(v['appt'])}, estimate later"
        else:
            when = f"estimated {hm(est[ld])}"
        out.append(f"  {ld} {cases:>4} cases: {when}")
    return t, out


DEFINITIONS = ("first load", "last load", "cases-weighted")


def definitions(msgs, loads, links, pos):
    """Exercise 12.3. For every split order with no Prairie Express
    load: three candidate definitions of 'when will the order arrive',
    computed from the estimates in force two hours before its first
    load arrived, each scored within 30 minutes against the first
    arrival and against completion."""
    by = {}
    for p, ld, c in links:
        by.setdefault(p, []).append((ld, c))
    score = {d: [0, 0] for d in DEFINITIONS}
    n = 0
    for p, lc in sorted(by.items()):
        lds = [ld for ld, _ in lc]
        if len(lds) < 2 or any(loads[ld]["carrier"] == "Prairie Express"
                               for ld in lds):
            continue
        n += 1
        t = min(loads[ld]["arrived"] for ld in lds) - HORIZON
        est = eta_at(msgs, t)
        first = min(loads[ld]["arrived"] for ld in lds)
        last = max(loads[ld]["arrived"] for ld in lds)
        tot = sum(c for _, c in lc)
        val = {"first load": min(est[ld] for ld in lds),
               "last load": max(est[ld] for ld in lds),
               "cases-weighted": sum(est[ld] * c for ld, c in lc) / tot}
        for d, v in val.items():
            score[d][0] += abs(v - first) <= C.WITHIN
            score[d][1] += abs(v - last) <= C.WITHIN
    return n, score


def status_rows(loads, as_of=960):
    """Exercise 12.1: shipment_status as the TMS writes it, one row per
    status change (dispatched, in transit, arrived), though its catalogue
    entry says one row per load. As of 16:00."""
    rows = []
    for k, v in sorted(loads.items()):
        rows.append((k, "dispatched"))
        rows.append((k, "in transit"))
        if v["arrived"] <= as_of:
            rows.append((k, "arrived"))
    return rows
