"""Chapter 28 (revision B03): from vocabulary to operations.

Run: python -m westbrook_kit.ontology28
Sections: 1 object types bound to the lab's tables, and link types;
2 three action types with typed parameters, submission criteria, an
owner and a writeback target; 3 a day of requests replayed through the
registry; 4 one request refused and one applied, in full; 5 what the
review band would cost to send to a model matcher.

Nothing is written to any system: an applied action appends rows to an
in-memory writeback list and an audit list. No model is called; the
model prices in section 5 are assumptions (configs/ch28.yaml,
`ontology` and `model_matching`). Every record is invented.
"""

import datetime as dt
import hashlib
import json
import random
import textwrap
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

from . import ch28 as L
from . import entities as E

TODAY = dt.date(2027, 10, 11)  # the replayed day, a Monday
REQUEST_SEED = 287
N_REQUESTS = 30
HANDLER_LIMIT = 2500  # dollars a handler may claim alone
HOLD_DAYS = 3  # longest hold without a new request
MOVE_DAYS = 14  # longest move of a promised date


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(
        textwrap.fill(
            s, 72, subsequent_indent="    ", break_on_hyphens=False
        )
    )


# ------------------------------------------------------ object types
OBJECT_TYPES = (
    # name, backing dataset, primary key, graph label, properties
    (
        "Order",
        "oms.orders",
        "oid",
        "Order",
        ("customer", "promised_date"),
    ),
    (
        "Load",
        "tms.loads",
        "lid",
        "Load",
        ("day", "site", "carrier", "status"),
    ),
    (
        "Claim",
        "claims.register",
        "clid",
        "Claim",
        ("load", "kind", "amount", "status"),
    ),
    (
        "Carrier",
        "er.carriers (section 6 clusters)",
        "node",
        "Carrier",
        ("name", "mc", "phone"),
    ),
    (
        "Customer",
        "er.customers (section 6 clusters)",
        "node",
        "Customer",
        ("name",),
    ),
    ("Site", "ref.sites", "code", "Site", ("name",)),
)
LINK_TYPES = (
    ("PLACED_BY", "Order", "Customer"),
    ("FOR_ORDER", "Load", "Order"),
    ("CARRIED_BY", "Load", "Carrier"),
    ("AT_SITE", "Load", "Site"),
    ("ON_LOAD", "Claim", "Load"),
)


# ------------------------------------------------------ action types
@dataclass(frozen=True)
class Param:
    name: str
    kind: str  # "Load", "Order", "date", "enum", "money"
    values: tuple = ()


@dataclass(frozen=True)
class ActionType:
    name: str
    owner: str
    roles: tuple
    params: tuple
    criteria: tuple  # names of checks, in order
    writeback: str
    side_effect: str


ACTIONS = (
    ActionType(
        "hold_load",
        "operations",
        ("operations lead",),
        (
            Param("load", "Load"),
            Param(
                "reason",
                "enum",
                ("carrier dispute", "safety check", "customer request"),
            ),
            Param("until", "date"),
        ),
        (
            "submitted by an operations lead",
            "the load has not departed",
            f"the hold ends within {HOLD_DAYS} days",
            "the load is not already held",
        ),
        "tms.load_holds",
        "dispatcher of the carrier told (recorded)",
    ),
    ActionType(
        "open_claim",
        "claims desk",
        ("claims handler", "claims supervisor"),
        (
            Param("load", "Load"),
            Param("kind", "enum", ("late", "damaged", "detention")),
            Param("amount", "money"),
        ),
        (
            "submitted by a claims handler or supervisor",
            "the load has been delivered",
            "no claim is open on the load",
            f"a supervisor submits any amount over ${HANDLER_LIMIT:,}",
        ),
        "claims.register",
        "Claim linked ON_LOAD to the load",
    ),
    ActionType(
        "change_promised_date",
        "customer service",
        ("customer service",),
        (
            Param("order", "Order"),
            Param("new_date", "date"),
            Param(
                "reason",
                "enum",
                ("carrier delay", "customer request", "site closure"),
            ),
        ),
        (
            "submitted by customer service",
            "the order's load is not yet delivered",
            "the new date is not in the past",
            f"the date moves {MOVE_DAYS} days or less",
        ),
        "oms.order_promises",
        "customer account told (recorded)",
    ),
)
BY_NAME = {a.name: a for a in ACTIONS}


def definitions_digest(actions=ACTIONS):
    """First 12 hex of sha256 over the canonical JSON of the action
    definitions; a change to any parameter or criterion changes it."""
    blob = json.dumps(
        [
            dict(
                name=a.name,
                owner=a.owner,
                roles=list(a.roles),
                params=[
                    [p.name, p.kind, list(p.values)] for p in a.params
                ],
                criteria=list(a.criteria),
                writeback=a.writeback,
                side_effect=a.side_effect,
            )
            for a in actions
        ],
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


# ------------------------------------------------------ the objects
def _h(*parts):
    return int(
        hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[
            :8
        ],
        16,
    )


@dataclass
class World:
    """Object data the registry reads: loads with a status on TODAY,
    orders with a promised date, the claims register and the holds."""

    loads: dict
    orders: dict
    open_claims: set
    holds: set = field(default_factory=set)
    writeback: list = field(default_factory=list)
    audit: list = field(default_factory=list)


def status(day):
    if day > TODAY:
        return "planned"
    if day == TODAY:
        return "in transit"
    return "delivered"


@lru_cache(maxsize=None)
def _base():
    S = L.setup()
    w = S.w
    loads = {
        l["lid"]: dict(
            day=l["day"], status=status(l["day"]), oid=l["oid"]
        )
        for l in w["loads"]
    }
    orders = {}
    for l in w["loads"]:
        orders[l["oid"]] = dict(
            load=l["lid"],
            promised=l["day"] + dt.timedelta(days=1 + _h(l["oid"]) % 3),
        )
    claimed = {c["lid"] for c in w["claims"]}
    return loads, orders, frozenset(claimed)


def world():
    loads, orders, claimed = _base()
    return World(dict(loads), dict(orders), set(claimed))


# ------------------------------------------------------ the registry
def check(world, req):
    """Return the criteria a request fails, in the order the action
    type lists them; an empty list means every criterion holds. A
    malformed parameter is reported before any criterion is read."""
    a = BY_NAME.get(req["action"])
    if a is None:
        return ["no such action type"]
    p = req["params"]
    for prm in a.params:
        v = p.get(prm.name)
        if v is None:
            return [f"missing parameter {prm.name}"]
        if prm.kind == "Load" and v not in world.loads:
            return [f"{prm.name} {v} is not a Load"]
        if prm.kind == "Order" and v not in world.orders:
            return [f"{prm.name} {v} is not an Order"]
        if prm.kind == "enum" and v not in prm.values:
            return [f"{prm.name} '{v}' is not an allowed value"]
        if prm.kind == "date" and not isinstance(v, dt.date):
            return [f"{prm.name} is not a date"]
        if prm.kind == "money" and not (isinstance(v, int) and v >= 0):
            return [f"{prm.name} is not an amount"]
    fails = []
    role = req["role"]
    if a.name == "hold_load":
        ld = world.loads[p["load"]]
        if role not in a.roles:
            fails.append(a.criteria[0])
        if ld["status"] != "planned":
            fails.append(a.criteria[1])
        if not TODAY <= p["until"] <= TODAY + dt.timedelta(HOLD_DAYS):
            fails.append(a.criteria[2])
        if p["load"] in world.holds:
            fails.append(a.criteria[3])
    elif a.name == "open_claim":
        ld = world.loads[p["load"]]
        if role not in a.roles:
            fails.append(a.criteria[0])
        if ld["status"] != "delivered":
            fails.append(a.criteria[1])
        if p["load"] in world.open_claims:
            fails.append(a.criteria[2])
        if p["amount"] > HANDLER_LIMIT and role != "claims supervisor":
            fails.append(a.criteria[3])
    else:
        o = world.orders[p["order"]]
        if role not in a.roles:
            fails.append(a.criteria[0])
        if world.loads[o["load"]]["status"] == "delivered":
            fails.append(a.criteria[1])
        if p["new_date"] < TODAY:
            fails.append(a.criteria[2])
        if abs((p["new_date"] - o["promised"]).days) > MOVE_DAYS:
            fails.append(a.criteria[3])
    return fails


def apply(world, req):
    """Apply a request if every criterion holds: one writeback row, one
    audit row and the side effect recorded; otherwise an audit row of
    the refusal and nothing else. Returns (applied, fails)."""
    fails = check(world, req)
    a = BY_NAME.get(req["action"])
    if fails:
        world.audit.append(
            (
                req["rid"],
                req["action"],
                req["role"],
                "refused",
                "; ".join(fails),
            )
        )
        return False, fails
    p = req["params"]
    if a.name == "hold_load":
        world.holds.add(p["load"])
        row = (
            a.writeback,
            p["load"],
            f"held until {p['until']}",
            p["reason"],
        )
    elif a.name == "open_claim":
        world.open_claims.add(p["load"])
        row = (
            a.writeback,
            p["load"],
            f"{p['kind']} ${p['amount']:,}",
            "open",
        )
    else:
        old = world.orders[p["order"]]["promised"]
        world.orders[p["order"]] = dict(
            world.orders[p["order"]], promised=p["new_date"]
        )
        row = (
            a.writeback,
            p["order"],
            f"{old} to {p['new_date']}",
            p["reason"],
        )
    world.writeback.append(row)
    world.audit.append(
        (
            req["rid"],
            req["action"],
            req["role"],
            "applied",
            a.side_effect,
        )
    )
    return True, []


# ------------------------------------------------------ the requests
ROLES = (
    "operations lead",
    "claims handler",
    "claims supervisor",
    "customer service",
    "claims-desk assistant",
)


def make_requests(n=N_REQUESTS, seed=REQUEST_SEED):
    """n requests as people made them by hand on TODAY. Most are well
    formed and allowed; some come from the wrong role, name a load in
    the wrong state, ask too much or repeat an earlier request. One in
    ten is the assistant asking, which no action type allows."""
    rng = random.Random(seed)
    loads, orders, claimed = _base()
    planned = sorted(
        k for k, v in loads.items() if v["status"] == "planned"
    )
    delivered = sorted(
        k for k, v in loads.items() if v["status"] == "delivered"
    )
    open_o = sorted(
        k
        for k, v in orders.items()
        if loads[v["load"]]["status"] != "delivered"
    )
    done_o = sorted(
        k
        for k, v in orders.items()
        if loads[v["load"]]["status"] == "delivered"
    )
    reqs, held = [], []
    for i in range(n):
        kind = rng.choice(
            (
                "hold_load",
                "open_claim",
                "open_claim",
                "change_promised_date",
            )
        )
        r = rng.random()
        if kind == "hold_load":
            role = "operations lead"
            load = rng.choice(planned)
            until = TODAY + dt.timedelta(days=rng.randint(1, 3))
            if r < 0.15:
                load = rng.choice(delivered)
            elif r < 0.25:
                until = TODAY + dt.timedelta(days=7)
            elif r < 0.35 and held:
                load = held[0]
            held.append(load)
            params = dict(
                load=load,
                reason=rng.choice(
                    BY_NAME["hold_load"].params[1].values
                ),
                until=until,
            )
        elif kind == "open_claim":
            role = rng.choice(
                (
                    "claims handler",
                    "claims handler",
                    "claims supervisor",
                )
            )
            load = rng.choice(
                [d for d in delivered if d not in claimed]
            )
            amount = rng.choice((180, 420, 950, 1600, 2200, 3800))
            if r < 0.15:
                load = rng.choice(sorted(claimed))
            elif r < 0.25:
                load = rng.choice(planned)
            params = dict(
                load=load,
                kind=rng.choice(("late", "damaged", "detention")),
                amount=amount,
            )
        else:
            role = "customer service"
            order = rng.choice(open_o)
            delta = rng.randint(1, 4)
            if r < 0.15:
                order = rng.choice(done_o)
            elif r < 0.25:
                delta = 21
            new = orders[order]["promised"] + dt.timedelta(days=delta)
            params = dict(
                order=order,
                new_date=new,
                reason=rng.choice(
                    BY_NAME["change_promised_date"].params[2].values
                ),
            )
        if rng.random() < 0.1:
            role = "claims-desk assistant"
        reqs.append(
            dict(
                rid=f"RQ-{i + 1:02d}",
                action=kind,
                role=role,
                params=params,
            )
        )
    return reqs


def replay():
    wd = world()
    res = [(q, *apply(wd, q)) for q in make_requests()]
    return wd, res


# ------------------------------------------------------ sections
def s1():
    rule("1. object types and link types, bound to the lab's tables")
    S = L.setup()
    g = L.graphs()["er"]
    nodes = Counter(v["label"] for v in g.node.values())
    edges = Counter(r for es in g.out.values() for r, _ in es)
    print(
        f"{'object':<10}{'backing dataset':<36}{'key':<6}"
        f"{'objects':>8}"
    )
    for name, ds, key, label, _ in OBJECT_TYPES:
        print(f"{name:<10}{ds:<36}{key:<6}{nodes[label]:>8}")
    print(f"{'link type':<11}{'from':<8}{'to':<10}{'links':>6}")
    for rel, a, b in LINK_TYPES:
        print(f"{rel:<11}{a:<8}{b:<10}{edges[rel]:>6}")
    out(
        f"Carrier objects: {nodes['Carrier']} for "
        f"{len(S.w['carriers'])} carriers; Customer objects: "
        f"{nodes['Customer']} for {len(S.w['customers'])} customers. "
        "The objects are only as good as the resolution under them."
    )


def s2():
    rule("2. three action types")
    for a in ACTIONS:
        print(f"{a.name}: owner {a.owner}")
        print(f"  writeback:  {a.writeback}")
        print("  may submit: " + ", ".join(a.roles))
        print(
            "  parameters: "
            + ", ".join(f"{p.name} ({p.kind})" for p in a.params)
        )
        for c in a.criteria:
            print(f"  criterion:  {c}")
        print(f"  side effect: {a.side_effect}")
    out(
        f"definitions digest {definitions_digest()}; the claims-desk "
        "assistant is in no action type's list of who may submit."
    )


def s3():
    rule("3. one day of requests through the registry")
    wd, res = replay()
    by_kind = Counter(q["action"] for q, *_ in res)
    ok = Counter(q["action"] for q, a, _ in res if a)
    print(
        f"{'action type':<22}{'asked':>6}{'applied':>8}{'refused':>8}"
    )
    for a in ACTIONS:
        n, k = by_kind[a.name], ok[a.name]
        print(f"{a.name:<22}{n:>6}{k:>8}{n - k:>8}")
    tot = sum(ok.values())
    print(f"{'all':<22}{len(res):>6}{tot:>8}{len(res) - tot:>8}")
    reasons = Counter(f for q, a, fs in res for f in fs)
    print("criteria not met (a request can fail two):")
    for k, v in sorted(reasons.items(), key=lambda t: (-t[1], t[0])):
        print(f"  {v:>2}  {k}")
    asst = [q for q, *_ in res if q["role"] == "claims-desk assistant"]
    out(
        f"requests from the claims-desk assistant: {len(asst)}, applied "
        f"{sum(1 for q, a, _ in res if a and q in asst)}. writeback rows "
        f"{len(wd.writeback)}; audit rows {len(wd.audit)}."
    )


def s4():
    rule("4. one refused and one applied, in full")
    wd, res = replay()
    bad = next(r for r in res if len(r[2]) >= 2)
    good = next(
        r
        for r in res
        if r[1] and r[0]["action"] == "change_promised_date"
    )
    for q, ok, fs in (bad, good):
        p = ", ".join(f"{k}={v}" for k, v in q["params"].items())
        out(f"{q['rid']} {q['action']} by {q['role']}: {p}")
        if fs:
            for f in fs:
                print(f"  not met: {f}")
        else:
            row = next(
                r
                for r in wd.writeback
                if r[1] == q["params"].get("order")
            )
            out(
                f"  writeback: {row[0]}, {row[1]}, {row[2]} "
                f"({row[3]})"
            )
        aud = next(a for a in wd.audit if a[0] == q["rid"])
        out(f"  audit: {aud[3]}" + ("" if fs else f"; {aud[4]}"))


# ------------------------------------------- the review band, priced
PRICE = {"small": 0.15, "large": 2.50}  # $ per million input tokens
TOKENS = dict(pair=160, select_base=120, per_candidate=45)


def _rank(r):
    return ("tms", "contract", "ratecon", "note").index(r["system"])


def band_calls():
    """Counts for three ways of sending the held-out half's pairs to a
    model: every candidate pair one at a time; only the review band one
    pair at a time; the review band grouped by its anchor record (the
    record from the less trusted system) so that one call selects among
    that record's candidates."""
    S = L.setup()
    cl, match, band, looked, n = E.resolve_records(
        S.held, S.model, 0.99, 0.5, True
    )
    by = {r["rid"]: r for r in S.held}
    anchors = Counter()
    for a, b in band:
        x = a if _rank(by[a]) > _rank(by[b]) else b
        anchors[x] += 1
    return dict(
        candidates=n,
        auto=len(match),
        band=len(band),
        looked=looked,
        anchors=len(anchors),
        max_cands=max(anchors.values()),
    )


def cost(calls, tokens, size):
    return calls * tokens * PRICE[size] / 1e6


def s5():
    rule("5. what the review band would cost to send to a model")
    c = band_calls()
    sel_tokens = (
        c["anchors"] * TOKENS["select_base"]
        + c["band"] * TOKENS["per_candidate"]
    )
    rows = (
        (
            "all candidate pairs, one each",
            c["candidates"],
            c["candidates"] * TOKENS["pair"],
        ),
        (
            "band pairs, one call each",
            c["band"],
            c["band"] * TOKENS["pair"],
        ),
        ("band by anchor record (select)", c["anchors"], sel_tokens),
    )
    print(
        f"{'route':<34}{'calls':>6}{'tokens':>8}{'small $':>8}"
        f"{'large $':>8}"
    )
    for name, calls, tok in rows:
        print(
            f"{name:<34}{calls:>6}{tok:>8}"
            f"{tok * PRICE['small'] / 1e6:>8.4f}"
            f"{tok * PRICE['large'] / 1e6:>8.4f}"
        )
    out(
        f"held-out half: {c['candidates']} candidate pairs, "
        f"{c['auto']} matched and "
        f"{c['candidates'] - c['auto'] - c['band']} set aside by the "
        f"scorer alone, {c['band']} in the band, {c['anchors']} anchor records (at most "
        f"{c['max_cands']} candidates each); a person looks at "
        f"{c['looked']}."
    )
    per_m = 1_000_000
    band_share = c["band"] / c["candidates"]
    out(
        f"scaled to {per_m:,} candidate pairs at the fixture's band "
        f"share ({band_share:.3f}): every pair to the large model "
        f"${per_m * TOKENS['pair'] * PRICE['large'] / 1e6:,.0f}; band "
        f"pairs to the large model "
        f"${per_m * band_share * TOKENS['pair'] * PRICE['large'] / 1e6:,.0f}"
        f"; band pairs to the small model "
        f"${per_m * band_share * TOKENS['pair'] * PRICE['small'] / 1e6:,.0f}"
        ". Prices and token counts are assumptions (configs/ch28.yaml)."
    )


def main():
    for f in (s1, s2, s3, s4, s5):
        f()


if __name__ == "__main__":
    main()
