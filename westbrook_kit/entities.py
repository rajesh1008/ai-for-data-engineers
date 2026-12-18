"""Chapter 28: one carrier under many names, and what can be built on
top once the names are resolved.

An invented world of 60 carriers, 40 customers and 8 sites that appear
in four systems under different spellings and identifiers, with the
true identity of every record known so that each method can be scored.
Then: blocking, string similarity, a Fellegi-Sunter scorer with a
review band, clusters, a property graph in plain Python, a walk over
it, shape checks in the spirit of SHACL, and a hybrid search over the
handler notes from which the graph is compared. Nothing here calls a
model or a graph database. Seeds 280 and up.
"""
import datetime as dt
import math
import random
import re
from collections import Counter, defaultdict

from . import retrieval as R
from . import vectors as V

AS_OF = dt.date(2027, 10, 18)
START = AS_OF - dt.timedelta(days=90)

FIRST = ["Prairie", "Lakeshore", "Gateway", "Summit", "Ironwood",
         "Bluegrass", "Northfield", "Riverbend", "Cedar", "Harbor",
         "Redline", "Midland", "Keystone", "Pinnacle", "Sable",
         "Granite", "Meadow", "Copperhead", "Eastgate", "Westfield",
         "Falcon", "Maple", "Thunder", "Oakridge", "Beacon", "Crescent",
         "Sterling", "Juniper", "Stonebridge", "Lantern", "Cobalt",
         "Heron", "Alder", "Tallgrass", "Quarry", "Silverline",
         "Bayou", "Foxglove", "Hollow", "Windmill"]
SECOND = ["Express", "Haul", "Freight", "Logistics", "Transport",
          "Carriers", "Lines", "Trucking"]
SUFFIX = ["LLC", "Inc.", "Ltd", "Co."]
LEGAL_WORDS = {"llc", "inc", "ltd", "co"}
CITIES = ["Joliet", "Gary", "Peoria", "Dayton", "Toledo", "Madison",
          "Omaha", "Fort Wayne", "Rockford", "Davenport", "Springfield",
          "Terre Haute"]
SITES = [("CHI-04", "Chicago Crossdock"), ("CHI-11", "Chicago South DC"),
         ("IND-02", "Indianapolis Warehouse"), ("MKE-01", "Milwaukee Depot"),
         ("STL-07", "St Louis Crossdock"), ("DET-03", "Detroit Hub"),
         ("MSP-05", "Minneapolis Yard"), ("KCY-02", "Kansas City Depot")]
CUST_A = ["Harlan", "Orchard", "Pemberton", "Quayside", "Rowan",
          "Sandhurst", "Tamsin", "Underhill", "Vickery", "Wexford",
          "Yarrow", "Ashgrove", "Brockley", "Calder", "Dunmore",
          "Elmstead", "Fairlie", "Gresham", "Holloway", "Ingleby"]
CUST_B = ["Hardware", "Foods", "Pharma", "Paper", "Tools", "Textiles",
          "Plastics", "Beverages", "Furniture", "Electrical"]
ISSUES = ("late", "damaged", "detention")
SHARED_PHONE = [(2, 3), (6, 7), (18, 19)]       # 0-based carrier ids


def typo(rng, s):
    """Drop one letter or swap two neighbours, away from the first."""
    if len(s) < 6:
        return s
    i = rng.randint(2, len(s) - 2)
    if rng.random() < 0.5:
        return s[:i] + s[i + 1:]
    return s[:i] + s[i + 1] + s[i] + s[i + 2:]


def make_world(seed=280, n_carriers=60, n_customers=40, n_loads=1500):
    """Carriers with their strings in four systems, customers, sites,
    orders, loads, handler notes and claims, all invented. `truth` on a
    record is the entity it really is."""
    rng = random.Random(seed)
    names, used = [], set()
    forced = {14: ("Prairie", "Express"), 15: ("Prairie", "Haul"),
              58: ("Gateway", "Freight")}
    while len(names) < n_carriers:
        i = len(names)
        f, s = forced.get(i) or (rng.choice(FIRST), rng.choice(SECOND))
        if f + s in used:
            continue
        used.add(f + s)
        names.append((f, s, rng.choice(SUFFIX)))
    mcs = rng.sample(range(100000, 999999), n_carriers)
    phones = [f"{rng.choice([312, 317, 414, 314, 313])}-555-"
              f"{rng.randint(1000, 9999)}" for _ in range(n_carriers)]
    for a, b in SHARED_PHONE:
        phones[b] = phones[a]
    homes = [rng.choice(CITIES) for _ in range(n_carriers)]
    carriers, records = [], []

    def rec(system, name, truth, mc=None, phone=None, city=None,
            code=None):
        records.append(dict(rid=f"R{len(records):04d}", system=system,
                            name=name, mc=mc, phone=phone, city=city,
                            code=code, truth=truth))
        return records[-1]["rid"]

    for i, (f, s, suf) in enumerate(names):
        cid = f"CAR-{i + 1:03d}"
        base = f"{f} {s}"
        forms = dict(cid=cid, base=base, tms=[], contract=[],
                     ratecon=[], note=[])
        mc = f"MC-{mcs[i]}"
        forms["tms"].append(rec(
            "tms", base.upper()[:18], cid, code=cid,
            mc=mc if rng.random() < 0.9 else None,
            phone=phones[i] if rng.random() < 0.7 else None))
        legal = f"{base} {rng.choice(['Freight', '', ''])} {suf}"
        legal = re.sub(r"\s+", " ", legal).replace("Freight Freight",
                                                   "Freight")
        forms["contract"].append(rec(
            "contract", legal, cid, mc=mc, city=homes[i],
            phone=phones[i] if rng.random() < 0.8 else None))
        pool = [f"{f} {s[:3]}.", f"{base.upper()} {suf.upper()}",
                typo(rng, base), f"{f[0]}{s[0]} {suf}", f"{base}, {suf}"]
        weights = [3, 3, 3, 1, 2]
        seen = set()
        for _ in range(rng.choice([1, 2, 2, 3])):
            nm = rng.choices(pool, weights)[0]
            if nm in seen:
                continue
            seen.add(nm)
            m = f"MC-{mcs[i]}" if rng.random() < 0.85 else None
            if m and rng.random() < 0.03:
                m = m[:-1] + str((int(m[-1]) + 1) % 10)
            forms["ratecon"].append(rec(
                "ratecon", nm, cid, mc=m, city=homes[i]
                if rng.random() < 0.8 else None,
                phone=phones[i] if rng.random() < 0.9 else None))
        npool = [f.lower(), base.lower(), typo(rng, base.lower()),
                 f"{f.lower()} {s[:2].lower()}"]
        seen = set()
        for _ in range(rng.choice([1, 2, 2, 3])):
            nm = rng.choices(npool, [2, 4, 2, 1])[0]
            if nm in seen:
                continue
            seen.add(nm)
            forms["note"].append(rec("note", nm, cid))
        carriers.append(forms)
    # customers: an order-system name and one to three spellings
    customers, used_c = [], set()
    while len(customers) < n_customers:
        nm = f"{rng.choice(CUST_A)} {rng.choice(CUST_B)}"
        if nm in used_c:
            continue
        used_c.add(nm)
        cid = f"CUS-{len(customers) + 1:03d}"
        forms = dict(cid=cid, base=nm, oms=[], email=[])
        forms["oms"].append(rec("oms", nm, cid))
        a, b = nm.split()
        pool = [f"{nm} Inc", nm.upper(), f"{a} {b[:4]}.", typo(rng, nm),
                f"{a} {b} Co."]
        seen = set()
        for _ in range(rng.choice([1, 2, 3])):
            sp = rng.choice(pool)
            if sp not in seen:
                seen.add(sp)
                forms["email"].append(rec("email", sp, cid))
        customers.append(forms)
    sites = []
    for code, nm in SITES:
        v = [nm, nm.upper(), f"{code.split('-')[0]} {nm.split()[-1]}",
             code.lower()]
        sites.append(dict(code=code, name=nm, variants=v))
    # who serves where: a carrier works two to four sites
    serve = {i: rng.sample(range(len(sites)), rng.choice([2, 3, 3, 4]))
             for i in range(n_carriers)}
    cserve = {j: rng.sample(range(len(sites)), rng.choice([2, 3, 4]))
              for j in range(n_customers)}
    at_site = defaultdict(list)
    for i, ss in serve.items():
        for s in ss:
            at_site[s].append(i)
    wts = [1 / (1 + i % 7) for i in range(n_carriers)]
    orders, loads = [], []
    for k in range(n_loads):
        s = rng.randrange(len(sites))
        ci = rng.choices(at_site[s], [wts[i] for i in at_site[s]])[0]
        cj = rng.choice([j for j in range(n_customers)
                         if s in cserve[j]])
        if orders and rng.random() < 0.2 and \
                orders[-1]["cust"] == cj:
            o = orders[-1]
        else:
            o = dict(oid=f"PO-{47000 + len(orders)}", cust=cj,
                     ref=rng.choice(customers[cj]["oms"]
                                    + customers[cj]["email"]
                                    if rng.random() < 0.3
                                    else customers[cj]["oms"]))
            orders.append(o)
        feed = rng.choices(["tms", "ratecon", "manual"],
                           [60, 25, 15])[0]
        key = "note" if feed == "manual" else feed
        ref = rng.choice(carriers[ci][key])
        day = START + dt.timedelta(days=rng.randrange(90))
        issue = rng.choice(ISSUES) if rng.random() < 0.5 else "none"
        loads.append(dict(lid=f"LD-{4000 + k}", oid=o["oid"], site=s,
                          carrier=ci, cref=ref, feed=feed,
                          sref=rng.choice(sites[s]["variants"])
                          if rng.random() < 0.15 else sites[s]["code"],
                          day=day, issue=issue))
    notes = []
    tmpl = {"none": ["{L} delivered to {S} for {C}, picked up by {K}; "
                     "no problems on the dock",
                     "{K} brought {L} to {S} for {C} on time and the "
                     "paperwork matched"],
            "late": ["{L} for {C} reached {S} late; {K} blamed the "
                     "weather and the appointment was missed",
                     "{K} arrived at {S} hours after the window with "
                     "{L}; {C} asked for a call back"],
            "damaged": ["{L} for {C}: pallets damaged on arrival at {S}, "
                        "{K} driver signed with exceptions",
                        "crushed cartons, damaged freight on {L} at {S}; {K} "
                        "says the load shifted, {C} wants a claim"],
            "detention": ["{K} waited at {S} with {L} for {C}; the dock "
                          "was full and detention started",
                          "{L} held at {S} for {C}, {K} asking about "
                          "free time and detention"]}
    cust_of = {o["oid"]: customers[o["cust"]] for o in orders}
    for ld in loads:
        k = rng.choice(carriers[ld["carrier"]]["note"]
                       if rng.random() < 0.9 else
                       carriers[ld["carrier"]]["ratecon"])
        c = cust_of[ld["oid"]]
        cs = rng.choice(c["oms"] + c["email"])
        s = rng.choice(sites[ld["site"]]["variants"])
        txt = rng.choice(tmpl[ld["issue"]]).format(
            L=ld["lid"], S=s, C=_name(records, cs),
            K=_name(records, k))
        notes.append(dict(nid=f"N{len(notes):04d}", lid=ld["lid"],
                          kind="load", text=txt, issue=ld["issue"],
                          carrier=f"CAR-{ld['carrier'] + 1:03d}",
                          customer=c["cid"], site=sites[ld["site"]]["code"]))
    claims = []
    for j, ld in enumerate(rng.sample(loads, 150)):
        kinds = {"late": "late delivery", "damaged": "damaged freight",
                 "detention": "detention charge"}
        issue = ld["issue"] if ld["issue"] != "none" else \
            rng.choice(ISSUES)
        k = rng.choice(carriers[ld["carrier"]]["note"])
        s = rng.choice(sites[ld["site"]]["variants"])
        cl = dict(clid=f"CL-{100 + j}", lid=ld["lid"])
        claims.append(cl)
        notes.append(dict(
            nid=f"N{len(notes):04d}", lid=ld["lid"], kind="claim",
            issue=issue, carrier=f"CAR-{ld['carrier'] + 1:03d}",
            customer=cust_of[ld["oid"]]["cid"],
            site=sites[ld["site"]]["code"],
            text=f"Claim {cl['clid']} on {ld['lid']}: {kinds[issue]}, "
                 f"carrier {_name(records, k)}, delivered to {s}"))
    return dict(carriers=carriers, customers=customers, sites=sites,
                records=records, orders=orders, loads=loads,
                notes=notes, claims=claims)


def _name(records, rid):
    return records[int(rid[1:])]["name"]


# ------------------------------------------------------- similarity
def norm(name):
    """Lower case, punctuation removed, legal words dropped."""
    t = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    return " ".join(w for w in t if w not in LEGAL_WORDS)


def jaro(a, b):
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    win = max(la, lb) // 2 - 1
    ma, mb = [False] * la, [False] * lb
    m = 0
    for i in range(la):
        for j in range(max(0, i - win), min(lb, i + win + 1)):
            if not mb[j] and a[i] == b[j]:
                ma[i] = mb[j] = True
                m += 1
                break
    if not m:
        return 0.0
    t, k = 0, 0
    for i in range(la):
        if ma[i]:
            while not mb[k]:
                k += 1
            t += a[i] != b[k]
            k += 1
    t //= 2
    return (m / la + m / lb + (m - t) / m) / 3


def jaro_winkler(a, b, p=0.1):
    j = jaro(a, b)
    l = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        l += 1
    return j + l * p * (1 - j)


# ---------------------------------------------------------- blocking
def block_keys(r):
    """Records share a block if they share any key: the first four
    letters of the normalised name, the MC number or the phone."""
    ks = {("n", norm(r["name"])[:4])}
    if r["mc"]:
        ks.add(("m", r["mc"]))
    if r["phone"]:
        ks.add(("p", r["phone"]))
    return ks


def candidate_pairs(records, keys=block_keys):
    blocks = defaultdict(list)
    for i, r in enumerate(records):
        for k in keys(r):
            blocks[k].append(i)
    pairs = set()
    for ids in blocks.values():
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                pairs.add((ids[x], ids[y]))
    return sorted(pairs)


def all_pairs(n):
    return [(i, j) for i in range(n) for j in range(i + 1, n)]


# ----------------------------------------------- Fellegi-Sunter scorer
NAME_LEVELS = ("exact", "close", "near", "far")


def compare(a, b):
    """The level of agreement on each field; None where either side
    has no value."""
    na, nb = norm(a["name"]), norm(b["name"])
    sim = jaro_winkler(na, nb)
    out = dict(name="exact" if na == nb else "close" if sim >= 0.92
               else "near" if sim >= 0.85 else "far")
    for f in ("mc", "phone", "city"):
        x, y = a[f], b[f]
        out[f] = None if not x or not y else ("same" if x == y
                                              else "differ")
    return out


class FS:
    """Match weights from labelled pairs: for every field and level,
    m = share of true pairs at that level and u = share of false pairs,
    with one added to every count so that no weight is infinite. The
    prior is the share of true pairs among `prior_pairs`, which must
    be all pairs of the records, not only the pairs blocking keeps."""

    def __init__(self, records, pairs, prior_pairs):
        self.cache = {}
        cm, cu = defaultdict(int), defaultdict(int)
        nm = nu = 0
        for i, j in pairs:
            lv = compare(records[i], records[j])
            true = records[i]["truth"] == records[j]["truth"]
            nm, nu = nm + true, nu + (not true)
            for f, v in lv.items():
                if v is not None:
                    (cm if true else cu)[(f, v)] += 1
        self.w = {}
        yn = ("same", "differ")
        for f, vals in (("name", NAME_LEVELS), ("mc", yn),
                        ("phone", yn), ("city", yn)):
            for v in vals:
                m = (cm[(f, v)] + 1) / (nm + len(vals))
                u = (cu[(f, v)] + 1) / (nu + len(vals))
                self.w[(f, v)] = (m, u, math.log2(m / u))
        t = sum(1 for i, j in prior_pairs
                if records[i]["truth"] == records[j]["truth"])
        lam = max(t, 1) / max(len(prior_pairs), 1)
        self.prior = math.log2(lam / (1 - lam))

    def weight(self, a, b):
        lv = compare(a, b)
        return self.prior + sum(self.w[(f, v)][2]
                                for f, v in lv.items() if v is not None)

    @staticmethod
    def prob(w):
        return 1 / (1 + 2 ** -w)


def half(r):
    """The half of the carriers, and customers, a record belongs to:
    pairs of neighbouring ids go together so planted look-alikes stay
    on one side."""
    return (int(r["truth"][4:]) - 1) // 2 % 2


def split(records):
    a = [r for r in records if half(r) == 0]
    b = [r for r in records if half(r) == 1]
    return a, b


# ------------------------------------------------------------ clusters
class UF:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)

    def clusters(self):
        out = defaultdict(list)
        for x in self.p:
            out[self.find(x)].append(x)
        return dict(out)


def cluster(rids, matched, cannot=None, by_rid=None):
    """Connected components of the matched pairs. With `cannot`, a
    merge is refused if it would put two records of the same system
    that must be unique (the TMS and contract records) in one cluster."""
    uf = UF(rids)
    for a, b in matched:
        if cannot:
            ca, cb = uf.find(a), uf.find(b)
            if ca != cb:
                sa = Counter(by_rid[x]["system"]
                             for x in rids if uf.find(x) in (ca, cb))
                if any(sa[s] > 1 for s in cannot):
                    continue
        uf.union(a, b)
    return uf.clusters()


def pair_scores(truth_of, found_pairs, all_true):
    tp = len(found_pairs & all_true)
    p = tp / len(found_pairs) if found_pairs else 1.0
    r = tp / len(all_true) if all_true else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def true_pairs(rids, by_rid):
    g = defaultdict(list)
    for x in rids:
        g[by_rid[x]["truth"]].append(x)
    return {(a, b) for v in g.values() for a in v for b in v if a < b}


def cluster_pairs(cl):
    return {(a, b) for v in cl.values() for a in v for b in v if a < b}


def cluster_stats(cl, by_rid):
    """(clusters, clusters holding more than one true entity, records
    in a cluster whose majority entity is not theirs)."""
    mixed = wrong = 0
    for v in cl.values():
        c = Counter(by_rid[x]["truth"] for x in v)
        if len(c) > 1:
            mixed += 1
            top = c.most_common(1)[0][0]
            wrong += sum(1 for x in v if by_rid[x]["truth"] != top)
    return len(cl), mixed, wrong


def resolve_records(records, model, hi=0.99, lo=0.05, review=True,
                    keys=block_keys, cannot=None, pairs=None):
    """Score the candidate pairs; matched above `hi`, sent to a person
    between `lo` and `hi`, dropped below `lo`. The review queue is
    worked best pair first and a pair whose records already share a
    cluster is skipped; a reviewer who is always right settles the rest
    when `review` is true. Returns the clusters, the automatic matches,
    the pairs in the band, the pairs a person actually looks at and the
    number of candidate pairs."""
    by = {r["rid"]: r for r in records}
    pairs = pairs if pairs is not None else candidate_pairs(records, keys)
    match, band = set(), []
    for i, j in pairs:
        p = FS.prob(model.weight(records[i], records[j]))
        pair = (records[i]["rid"], records[j]["rid"])
        if p >= hi:
            match.add(pair)
        elif p > lo:
            band.append((p, pair))
    use = set(match)
    looked = 0
    if review:
        base = cluster([r["rid"] for r in records], sorted(use), cannot,
                       by)
        uf = UF([r["rid"] for r in records])
        for v in base.values():
            for x in v[1:]:
                uf.union(v[0], x)
        for p, (a, b) in sorted(band, key=lambda t: (-t[0], t[1])):
            if uf.find(a) == uf.find(b):
                continue
            looked += 1
            if by[a]["truth"] == by[b]["truth"]:
                use.add((a, b))
                uf.union(a, b)
    cl = cluster([r["rid"] for r in records], sorted(use), cannot, by)
    return cl, match, {pr for _, pr in band}, looked, len(pairs)


def resolve_by_name(records, thr=0.92):
    """Name similarity alone: the same blocks, one threshold."""
    by = {r["rid"]: r for r in records}
    match = set()
    for i, j in candidate_pairs(records):
        if jaro_winkler(norm(records[i]["name"]),
                        norm(records[j]["name"])) >= thr:
            match.add((records[i]["rid"], records[j]["rid"]))
    return cluster([r["rid"] for r in records], sorted(match)), match


def make_keymap(world, seed=281, share=dict(ratecon=0.5, note=0.15,
                                            email=0.6)):
    """The hand-kept key map: every TMS code and name and every
    contract name, plus the share of other strings that somebody added
    when they met them. Keys are the normalised string."""
    rng = random.Random(seed)
    km = {}
    for r in world["records"]:
        if r["system"] in ("tms", "contract", "oms") or \
                rng.random() < share.get(r["system"], 0):
            km.setdefault(norm(r["name"]), r["truth"])
            if r["code"]:
                km.setdefault(r["code"].lower(), r["truth"])
    return km


def keymap_clusters(records, km):
    """A cluster per key-map entity; a string the map does not hold
    stays on its own."""
    g = defaultdict(list)
    for r in records:
        key = km.get(norm(r["name"]))
        g[key or r["rid"]].append(r["rid"])
    return {k: v for k, v in g.items()}


# ----------------------------------------------------------- the graph
class Graph:
    """A labelled property graph in two dictionaries."""

    def __init__(self):
        self.node = {}
        self.out = defaultdict(list)
        self.inn = defaultdict(list)

    def add_node(self, nid, label, **props):
        self.node[nid] = dict(label=label, **props)

    def add_edge(self, a, rel, b):
        self.out[a].append((rel, b))
        self.inn[b].append((rel, a))

    def step(self, nodes, rel, direction="out", where=None):
        """The set reached from `nodes` along one kind of edge."""
        adj = self.out if direction == "out" else self.inn
        got = set()
        for n in nodes:
            for r, m in adj.get(n, ()):
                if r == rel and m in self.node and \
                        (where is None or where(self.node[m])):
                    got.add(m)
        return got

    def walk(self, start, path):
        cur = {start} if isinstance(start, str) else set(start)
        for p in path:
            cur = self.step(cur, *p)
        return cur

    def counts(self):
        c = Counter(v["label"] for v in self.node.values())
        e = Counter(r for es in self.out.values() for r, _ in es)
        return dict(c), dict(e)


def build_graph(world, carrier_of, site_of, customer_of):
    """Nodes for claims, loads, orders, carriers, customers and sites.
    Each resolver maps the record or string a load, order or claim
    carries to a node id, or to None, in which case the edge is
    left out."""
    g = Graph()
    for s in world["sites"]:
        g.add_node(s["code"], "Site", name=s["name"])
    for o in world["orders"]:
        g.add_node(o["oid"], "Order")
        c = customer_of(o["ref"])
        if c is not None:
            g.add_node(c, "Customer")
            g.add_edge(o["oid"], "PLACED_BY", c)
    for ld in world["loads"]:
        g.add_node(ld["lid"], "Load", day=ld["day"])
        g.add_edge(ld["lid"], "FOR_ORDER", ld["oid"])
        k = carrier_of(ld["cref"])
        if k is not None:
            g.add_node(k, "Carrier")
            g.add_edge(ld["lid"], "CARRIED_BY", k)
        s = site_of(ld["sref"])
        if s is not None:
            g.add_edge(ld["lid"], "AT_SITE", s)
    for cl in world["claims"]:
        g.add_node(cl["clid"], "Claim")
        g.add_edge(cl["clid"], "ON_LOAD", cl["lid"])
    return g


SHAPES = [("Load", "CARRIED_BY", 1, 1), ("Load", "AT_SITE", 1, 1),
          ("Load", "FOR_ORDER", 1, 1), ("Order", "PLACED_BY", 1, 1),
          ("Claim", "ON_LOAD", 1, 1)]
RANGE = {"CARRIED_BY": "Carrier", "AT_SITE": "Site",
         "FOR_ORDER": "Order", "PLACED_BY": "Customer",
         "ON_LOAD": "Load"}


def validate(g):
    """Shape checks in the spirit of SHACL (not SHACL): a count of
    each required edge on every node of a class, and the class an edge
    must end in. Returns (node, rule) for every violation."""
    bad = []
    for n, v in g.node.items():
        for label, rel, lo, hi in SHAPES:
            if v["label"] != label:
                continue
            k = sum(1 for r, _ in g.out.get(n, ()) if r == rel)
            if not lo <= k <= hi:
                bad.append((n, f"{label} needs {lo} {rel}, has {k}"))
    for a, es in g.out.items():
        for rel, b in es:
            if b not in g.node:
                bad.append((a, f"{rel} points at {b}, which is not a "
                               "node"))
            elif g.node[b]["label"] != RANGE[rel]:
                bad.append((a, f"{rel} ends in a "
                               f"{g.node[b]['label']}"))
    return bad


# ---------------------------------------------------- the notes, searched
class Notes:
    """The hybrid search of Chapter 26 over the world's notes: BM25
    and the v2 stand-in vectors, fused by reciprocal rank."""

    def __init__(self, world):
        self.notes = world["notes"]
        texts = [n["text"] for n in self.notes]
        self.bm = R.BM25(texts)
        self.X = V.embed(texts, "ngram-v2")
        self.index = {n["nid"]: i for i, n in enumerate(self.notes)}

    def rank(self, q, k=100):
        a = self.bm.search(q, k)
        ids = V.exact(V.embed([q], "ngram-v2"), self.X, k)[0][0].tolist()
        return R.rrf([a, ids])

    def score_within(self, q, idx):
        """The fused order of a given subset of notes."""
        n = len(self.notes)
        a = self.bm.search(q, n)
        b = V.exact(V.embed([q], "ngram-v2"), self.X, n)[0][0].tolist()
        full = R.rrf([a, b], window=n)
        pos = {d: r for r, d in enumerate(full)}
        return sorted(idx, key=lambda d: (pos.get(d, 10 ** 6), d))


def plant_defects(g, seed=285):
    """Damage a graph the way real feeds do, and report what was
    planted: five loads that gain a second carrier, four claims on a
    load that does not exist, three loads that gain a second site that
    is really a carrier."""
    rng = random.Random(seed)
    loads = sorted(n for n, v in g.node.items() if v["label"] == "Load")
    carriers = sorted(n for n, v in g.node.items()
                      if v["label"] == "Carrier")
    claims = sorted(n for n, v in g.node.items() if v["label"] == "Claim")
    pick = rng.sample(loads, 8)
    for ld in pick[:5]:
        g.add_edge(ld, "CARRIED_BY", rng.choice(carriers))
    for ld in pick[5:]:
        g.add_edge(ld, "AT_SITE", rng.choice(carriers))
    for k, cl in enumerate(rng.sample(claims, 4)):
        g.out[cl] = [("ON_LOAD", f"LD-{9000 + k}")]
    return dict(second_carrier=5, wrong_class=3, dangling=4)
