"""Chapter 28: judged questions about the invented world, and the
arms that answer them: joins through a key map, joins through resolved
identities, a graph of raw strings, a graph of resolved identities,
the hybrid search of Chapter 26 alone and with the graph in front of
it. Every question has a known answer. Seeds 282 and up."""
import random
from collections import Counter, defaultdict

from . import entities as E

HOP_NAMES = {0: "one table", 1: "one alias", 2: "two hops", 3: "three hops"}


class Setup:
    """The world, the fitted scorer, the clusterings and the
    resolvers of each arm, built once."""

    def __init__(self, seed=280, hi=0.99, lo=0.5):
        self.w = w = E.make_world(seed)
        self.by = {r["rid"]: r for r in w["records"]}
        car = [r for r in w["records"] if r["truth"].startswith("CAR")]
        self.car = car
        self.cust = [r for r in w["records"]
                     if r["truth"].startswith("CUS")]
        train, self.held = E.split(car)
        pa = E.all_pairs(len(train))
        self.model = E.FS(train, pa, pa)
        self.km = E.make_keymap(w)
        self.alias = {s["variants"][k].lower(): s["code"]
                      for s in w["sites"] for k in range(4)}
        self.alias.update({s["code"].lower(): s["code"]
                           for s in w["sites"]})
        cl, *_ = E.resolve_records(car, self.model, hi, lo, True)
        self.cl_er = cl
        self.cl_km = E.keymap_clusters(car, self.km)
        cc, _ = E.resolve_by_name(self.cust, 0.92)
        self.cl_cust_er = cc
        self.cl_cust_km = E.keymap_clusters(self.cust, self.km)
        self.node_er = {x: k for k, v in cl.items() for x in v}
        self.node_km = {x: k for k, v in self.cl_km.items() for x in v}
        self.cnode_er = {x: k for k, v in cc.items() for x in v}
        self.cnode_km = {x: k for k, v in self.cl_cust_km.items()
                         for x in v}
        # what each node really is: the majority entity of its records
        self.meaning = {}
        for cl_ in (self.cl_er, self.cl_km, cc, self.cl_cust_km):
            for k, v in cl_.items():
                self.meaning[k] = Counter(
                    self.by[x]["truth"] for x in v).most_common(1)[0][0]
        for r in car + self.cust:
            self.meaning["str:" + r["name"]] = self._str_truth(r["name"])
        self.loads = {l["lid"]: l for l in w["loads"]}
        self.orders = {o["oid"]: o for o in w["orders"]}
        self.claims = {c["clid"]: c for c in w["claims"]}
        self.notes = None

    def _str_truth(self, name):
        c = Counter(r["truth"] for r in self.w["records"]
                    if r["name"] == name)
        return c.most_common(1)[0][0]

    def search(self):
        if self.notes is None:
            self.notes = E.Notes(self.w)
        return self.notes

    # resolvers: record id -> node id or None
    def carrier_node(self, arm):
        if arm == "raw":
            return lambda rid: "str:" + self.by[rid]["name"]
        if arm == "keymap":
            return lambda rid: (self.node_km[rid]
                                if self.node_km[rid] in self.km.values()
                                else None)
        return lambda rid: self.node_er[rid]

    def customer_node(self, arm):
        if arm == "raw":
            return lambda rid: "str:" + self.by[rid]["name"]
        if arm == "keymap":
            return lambda rid: (self.cnode_km[rid]
                                if self.cnode_km[rid] in self.km.values()
                                else None)
        return lambda rid: self.cnode_er[rid]

    def site_node(self, arm):
        if arm == "raw":
            return lambda ref: ref
        return lambda ref: self.alias.get(ref.lower())

    def graph(self, arm):
        return E.build_graph(self.w, self.carrier_node(arm),
                             self.site_node(arm), self.customer_node(arm))

    def true_of(self, nodes):
        return {self.meaning.get(n, n) for n in nodes}


# ------------------------------------------------------------ questions
def truth_sets(S, kind, item):
    """The known answer, from the world and not from any arm."""
    w = S.w
    if kind == 0:
        return {S.loads[item]["carrier_id"]}
    if kind == 1:
        k = S.by[item]["truth"]
        return {l["lid"] for l in w["loads"] if l["carrier_id"] == k}
    ld = S.loads[S.claims[item]["lid"]]
    if kind == 2:
        return {l["carrier_id"] for l in w["loads"]
                if l["site"] == ld["site"]
                and abs((l["day"] - ld["day"]).days) <= 7}
    if kind == 3:
        return {S.orders[l["oid"]]["cust_id"] for l in w["loads"]
                if l["carrier_id"] == ld["carrier_id"]}
    raise ValueError(kind)


def prepare(S):
    for l in S.w["loads"]:
        l["carrier_id"] = f"CAR-{l['carrier'] + 1:03d}"
        l["site_code"] = S.w["sites"][l["site"]]["code"]
    for o in S.w["orders"]:
        o["cust_id"] = S.w["customers"][o["cust"]]["cid"]


def make_questions(S, n=60, seed=282):
    """n questions of each kind: (kind, item, text)."""
    rng = random.Random(seed)
    w = S.w
    qs = []
    for l in rng.sample(w["loads"], n):
        qs.append((0, l["lid"], f"Which carrier hauled load {l['lid']}?"))
    pool = [r for r in S.car if r["system"] in ("ratecon", "note")]
    for r in rng.sample(pool, n):
        qs.append((1, r["rid"], f"Which loads did the carrier "
                   f"{r['name']} haul this quarter?"))
    for c in rng.sample(w["claims"], n):
        qs.append((2, c["clid"], f"Which carriers served the site that "
                   f"handled the load named in claim {c['clid']} in the "
                   f"week around it?"))
    for c in rng.sample(w["claims"], n):
        qs.append((3, c["clid"], f"Which customers did the carrier on "
                   f"the load named in claim {c['clid']} serve this "
                   f"quarter?"))
    return qs


def f1(got, truth):
    got, truth = set(got), set(truth)
    if not got and not truth:
        return 1.0
    tp = len(got & truth)
    if not tp:
        return 0.0
    p, r = tp / len(got), tp / len(truth)
    return 2 * p * r / (p + r)


# --------------------------------------------------------------- arms
def join_answer(S, kind, item, arm):
    """Tables only: loads, orders, claims, with the resolver of the
    arm applied to every string key. No graph is built."""
    w = S.w
    cn, sn, un = (S.carrier_node(arm), S.site_node(arm),
                  S.customer_node(arm))
    L = S.loads
    if kind == 0:
        return {cn(L[item]["cref"])} - {None}
    if kind == 1:
        k = cn(item)
        return {l["lid"] for l in w["loads"]
                if k is not None and cn(l["cref"]) == k}
    ld = L[S.claims[item]["lid"]]
    if kind == 2:
        s = sn(ld["sref"])
        return {cn(l["cref"]) for l in w["loads"]
                if s is not None and sn(l["sref"]) == s
                and abs((l["day"] - ld["day"]).days) <= 7} - {None}
    k = cn(ld["cref"])
    return {un(S.orders[l["oid"]]["ref"]) for l in w["loads"]
            if k is not None and cn(l["cref"]) == k} - {None}


def graph_answer(g, S, kind, item, arm):
    cn = S.carrier_node(arm)
    if kind == 0:
        return g.walk(item, [("CARRIED_BY",)])
    if kind == 1:
        k = cn(item)
        return g.walk(k, [("CARRIED_BY", "in")]) if k in g.node \
            else set()
    ld = g.walk(item, [("ON_LOAD",)])
    if kind == 2:
        day = S.loads[next(iter(ld))]["day"]
        near = lambda v: abs((v["day"] - day).days) <= 7
        return g.walk(ld, [("AT_SITE",), ("AT_SITE", "in", near),
                           ("CARRIED_BY",)])
    return g.walk(ld, [("CARRIED_BY",), ("CARRIED_BY", "in"),
                       ("FOR_ORDER",), ("PLACED_BY",)])


KIND_LIMIT = {0: 1, 1: 20, 2: 10, 3: 10}


def hybrid_answer(S, kind, item, text):
    """Search the notes with the question as the query and read what
    the top passages are about. The reading is an oracle, a perfect
    extractor, so the arm loses only what the search failed to bring."""
    N = S.search()
    top = N.rank(text, KIND_LIMIT[kind])
    notes = [N.notes[i] for i in top]
    if kind == 0:
        return {notes[0]["carrier"]} if notes else set()
    if kind == 1:
        return {n["lid"] for n in notes}
    if kind == 2:
        return {n["carrier"] for n in notes}
    return {n["customer"] for n in notes}


def score_arm(S, qs, arm, g=None, depth=None):
    """Mean F1 by kind for one arm."""
    res = defaultdict(list)
    for kind, item, text in qs:
        truth = truth_sets(S, kind, item)
        if arm == "hybrid":
            got = hybrid_answer(S, kind, item, text)
            if kind == 1:
                pass
        elif arm in ("keymap-join", "er-join"):
            got = join_answer(S, kind, item,
                              "keymap" if arm == "keymap-join" else "er")
            got = got if kind == 1 else S.true_of(got)
        else:
            gg = g or S.graph(arm.split(":")[1])
            got = graph_answer(gg, S, kind, item, arm.split(":")[1])
            got = got if kind == 1 else S.true_of(got)
        if kind == 1 and arm.startswith(("keymap", "er", "graph")):
            pass
        res[kind].append(f1(got, truth))
    return {k: sum(v) / len(v) for k, v in sorted(res.items())}


# ------------------------------------------------ retrieval with a graph
def make_pairs(S, n=40, seed=283):
    """(carrier, site, issue) with at least three notes, and a question
    that names the carrier by a handler's spelling and the site by one
    of its variants."""
    rng = random.Random(seed)
    g = defaultdict(set)
    for note in S.w["notes"]:
        if note["issue"] != "none":
            g[(note["carrier"], note["site"], note["issue"])].add(
                note["nid"])
    keys = sorted(k for k, v in g.items() if len(v) >= 3)
    out = []
    for k in rng.sample(keys, min(n, len(keys))):
        recs = [r for r in S.car if r["truth"] == k[0]
                and r["system"] == "note"]
        rec = rng.choice(recs)
        site = next(s for s in S.w["sites"] if s["code"] == k[1])
        sv = rng.choice(site["variants"])
        out.append(dict(
            key=k, rid=rec["rid"], sv=sv, truth=g[k], topic=f"{k[2]} loads",
            text=f"What did handlers write about {k[2]} loads for "
                 f"{rec['name']} at {sv}?"))
    return out


def notes_of_pair(S, g, arm, carrier_node, site_node, rid, sv):
    """Note indices for the loads a graph links to this carrier and
    site, or None when either end cannot be placed."""
    k, s = carrier_node(rid), site_node(sv)
    if k not in g.node or s not in g.node:
        return None
    loads = g.walk(k, [("CARRIED_BY", "in")]) & \
        g.walk(s, [("AT_SITE", "in")])
    N = S.search()
    return [N.index[n["nid"]] for n in N.notes if n["lid"] in loads]


def retrieval_arm(S, pairs, arm, top=5, g=None):
    """Precision and recall at `top` over the pair questions."""
    N = S.search()
    P, Rc, fall = [], [], 0
    for q in pairs:
        if arm == "hybrid":
            ids = N.rank(q["text"], top)
        else:
            a = "keymap" if arm == "keymap" else "er"
            gg = g[a]
            cand = notes_of_pair(S, gg, a, S.carrier_node(a),
                                 S.site_node(a), q["rid"], q["sv"])
            if cand is None:
                fall += 1
                ids = N.rank(q["text"], top)
            elif arm == "er-only":
                ids = cand[:top]
            else:
                ask = q["text"] if arm == "er-full" else q["topic"]
                ids = N.score_within(ask, cand)[:top]
        got = {N.notes[i]["nid"] for i in ids}
        hit = len(got & q["truth"])
        P.append(hit / max(len(got), 1))
        Rc.append(hit / min(top, len(q["truth"])))
    n = len(pairs)
    return sum(P) / n, sum(Rc) / n, fall


def three_hops_true_customers(S, qs):
    """The three-hop score when carriers are resolved as usual and
    customers are resolved from the truth: what the weak customer
    matching costs."""
    g = E.build_graph(S.w, S.carrier_node("er"), S.site_node("er"),
                      lambda rid: S.by[rid]["truth"])
    f = [f1(S.true_of(graph_answer(g, S, 3, i, "er")),
            truth_sets(S, 3, i)) for k, i, _ in qs if k == 3]
    return sum(f) / len(f)
