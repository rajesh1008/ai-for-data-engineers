"""Chapter 28 lab: one carrier under many names, and what a graph, an
ontology and an entity-resolution step give the assistant that a table
of passages and a vector search do not.

Run: python -m westbrook_kit.ch28
Sections: 1 the world and its four systems; 2 blocking; 3 the key map;
4 similarity of names; 5 Fellegi-Sunter weights; 6 thresholds, a review
band and clusters; 7 the graph and its shape checks; 8 judged questions
by hops; 9 a graph in front of the search; 10 one claim in full.
No model, graph database or search engine is called; every record is
invented. Assumptions: configs/ch28.yaml.
"""
import textwrap
from collections import Counter
from functools import lru_cache

from . import entities as E
from . import graphqa as G


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


@lru_cache(maxsize=None)
def setup():
    S = G.Setup()
    G.prepare(S)
    return S


@lru_cache(maxsize=None)
def questions():
    return G.make_questions(setup())


@lru_cache(maxsize=None)
def pairs():
    return G.make_pairs(setup(), 60)


@lru_cache(maxsize=None)
def graphs():
    S = setup()
    return {a: S.graph(a) for a in ("raw", "keymap", "er")}


def held_scores(S, cl):
    by = {r["rid"]: r for r in S.held}
    tp = E.true_pairs(list(by), by)
    p, r, f = E.pair_scores(None, E.cluster_pairs(cl), tp)
    n, mixed, wrong = E.cluster_stats(cl, by)
    return p, r, f, n, mixed


def held_clusters(S, how):
    held = S.held
    if how == "keymap":
        return E.keymap_clusters(held, S.km)
    if how == "name":
        return E.resolve_by_name(held)[0]
    hi, lo, rev = how
    return E.resolve_records(held, S.model, hi, lo, rev)[0]


def s1():
    rule("1. the world: four systems, one carrier")
    S = setup()
    w = S.w
    c = Counter(r["system"] for r in w["records"])
    out(f"{len(w['carriers'])} carriers, {len(w['customers'])} customers "
        f"and {len(w['sites'])} sites; {len(w['loads'])} loads on "
        f"{len(w['orders'])} orders, {len(w['claims'])} claims and "
        f"{len(w['notes'])} handler notes; as of {E.AS_OF}.")
    print(f"{'system':<10}{'records':>8}  carrier strings come from")
    why = dict(tms="the TMS (code and short name)",
               contract="the contract register (legal name)",
               ratecon="rate confirmations (typed per load)",
               note="handler notes (free text)",
               oms="the order system (customer name)",
               email="customer emails (spellings)")
    for s in ("tms", "contract", "ratecon", "note", "oms", "email"):
        print(f"{s:<10}{c[s]:>8}  {why[s]}")
    for cid in ("CAR-015", "CAR-059"):
        k = w["carriers"][int(cid[4:]) - 1]
        print(f"{cid}:")
        for s in ("tms", "contract", "ratecon", "note"):
            names = [S.by[r]["name"] for r in k[s]]
            print(f"  {s:<9}" + " | ".join(names))
    out("Two carriers share the first word Prairie (CAR-015 and CAR-016) "
        "and three pairs share a dispatch phone number (same owner, "
        "different carriers).")
    feeds = Counter(l["feed"] for l in w["loads"])
    print("how loads name their carrier: " + ", ".join(
        f"{k} {v}" for k, v in sorted(feeds.items())))


def s2():
    rule("2. blocking: which pairs are worth comparing")
    S = setup()
    held = S.held
    n = len(held)
    allp = n * (n - 1) // 2
    cand = E.candidate_pairs(held)
    by = {r["rid"]: r for r in held}
    tp = E.true_pairs(list(by), by)
    got = {(held[i]["rid"], held[j]["rid"]) for i, j in cand}
    print(f"{'rule':<26}{'pairs':>7}{'true kept':>11}{'of true':>9}")
    rows = [("none (all pairs)", allp, len(tp))]
    for name, fn in (
            ("first 4 letters of name",
             lambda r: {("n", E.norm(r["name"])[:4])}),
            ("MC number or phone",
             lambda r: {(k, r[k]) for k in ("mc", "phone") if r[k]}),
            ("all three (the rule)", E.block_keys)):
        cp = E.candidate_pairs(held, fn)
        g = {(held[i]["rid"], held[j]["rid"]) for i, j in cp}
        rows.append((name, len(cp), len(g & tp)))
    for name, k, t in rows:
        print(f"{name:<26}{k:>7}{t:>11}{t / len(tp):>9.3f}")
    print(f"records scored {n}; reduction {1 - len(cand) / allp:.3f}; "
          f"true pairs {len(tp)}")
    lost = Counter("-".join(sorted((by[a]["system"], by[b]["system"])))
                   for a, b in tp - got)
    out(f"the {sum(lost.values())} true pairs the rule loses, by "
        "systems: " + ", ".join(f"{k} {v}" for k, v in
                                sorted(lost.items())))


def s3():
    rule("3. the key map: exact strings someone wrote down")
    S = setup()
    km = S.km
    out(f"{len(km)} entries: every TMS code and name, every contract "
        "name and order-system name, 50% of rate-confirmation strings "
        "and 15% of handler-note strings (assumed, not measured).")
    print(f"{'system':<10}{'records':>8}{'in the map':>12}{'share':>8}")
    for s in ("tms", "contract", "ratecon", "note"):
        rs = [r for r in S.car if r["system"] == s]
        k = sum(E.norm(r["name"]) in km or (r["code"] or "").lower() in km
                for r in rs)
        print(f"{s:<10}{len(rs):>8}{k:>12}{k / len(rs):>8.3f}")
    p, r, f, n, mixed = held_scores(S, held_clusters(S, "keymap"))
    out(f"held-out half, pairs: precision {p:.3f} recall {r:.3f} "
        f"F1 {f:.3f}; {n} clusters, {mixed} mixed")


def s4():
    rule("4. similarity of names")
    S = setup()
    pairs_ = [("prairie", "Prairie Express"),
              ("prairie", "Prairie Haul"),
              ("Prairie Express", "Prairie Haul"),
              ("PRAIRIE EXPRESS LTD", "Prairie Exp."),
              ("Prairie Express", "Prarie Express"),
              ("Gateway Freight Inc.", "GATEWAY FREIGHT"),
              ("martha", "marhta")]
    print(f"{'a':<22}{'b':<18}{'normalised a':<18}{'JW':>6}")
    for a, b in pairs_:
        na, nb = E.norm(a), E.norm(b)
        print(f"{a:<22}{b:<18}{na:<18}{E.jaro_winkler(na, nb):>6.3f}")
    held = S.held
    print(f"{'name only, threshold':<24}{'precision':>10}{'recall':>8}"
          f"{'F1':>7}{'mixed':>7}")
    by = {r["rid"]: r for r in held}
    tp = E.true_pairs(list(by), by)
    for thr in (0.85, 0.92, 0.97):
        cl, _ = E.resolve_by_name(held, thr)
        p, r, f = E.pair_scores(None, E.cluster_pairs(cl), tp)
        mixed = E.cluster_stats(cl, by)[1]
        print(f"{thr:<24}{p:>10.3f}{r:>8.3f}{f:>7.3f}{mixed:>7}")


def s5():
    rule("5. Fellegi-Sunter weights, fitted on the other half")
    S = setup()
    m = S.model
    print(f"prior weight {m.prior:.2f} (log2 odds that two records "
          "are the same carrier)")
    print(f"{'field':<8}{'level':<8}{'m':>8}{'u':>8}{'weight':>8}")
    for (f, v), (mm, uu, wt) in m.w.items():
        print(f"{f:<8}{v:<8}{mm:>8.3f}{uu:>8.3f}{wt:>8.2f}")
    def pick(cid, system):
        return next(r for r in S.car if r["truth"] == cid
                    and r["system"] == system)
    t1 = pick("CAR-015", "tms")
    for label, o in (("its contract name", pick("CAR-015", "contract")),
                     ("its handler spelling", pick("CAR-015", "note")),
                     ("CAR-016's TMS name", pick("CAR-016", "tms")),
                     ("CAR-016's contract", pick("CAR-016", "contract"))):
        w = m.weight(t1, o)
        out(f"{t1['name']} vs {o['name']!r} ({label}): weight "
            f"{w:.2f}, probability {E.FS.prob(w):.3f}")
    a, b = pick("CAR-003", "contract"), pick("CAR-004", "contract")
    w = m.weight(a, b)
    out(f"{a['name']} vs {b['name']} (same phone, different "
        f"carriers): weight {w:.2f}, probability {E.FS.prob(w):.3f}")


def s6():
    rule("6. thresholds, a review band and clusters")
    S = setup()
    print(f"{'method':<30}{'prec':>6}{'recall':>8}{'F1':>6}"
          f"{'clusters':>9}{'mixed':>6}")
    for name, how in (("key map", "keymap"),
                      ("name only, 0.92", "name"),
                      ("FS auto only (0.99)", (0.99, 0.5, False)),
                      ("FS with review", (0.99, 0.5, True)),
                      ("FS auto, loose (0.90)", (0.90, 0.5, False))):
        p, r, f, n, mixed = held_scores(S, held_clusters(S, how))
        print(f"{name:<30}{p:>6.3f}{r:>8.3f}{f:>6.3f}{n:>9}{mixed:>6}")
    cl, match, band, looked, n = E.resolve_records(
        S.held, S.model, 0.99, 0.5, True)
    out(f"held-out half: {n} candidate pairs; {len(match)} matched "
        f"automatically; {len(band)} in the review band; a person "
        f"looks at {looked} once pairs already joined are skipped. "
        f"The truth has {len({r['truth'] for r in S.held})} carriers.")
    sing = Counter(S.by[v[0]]["system"] for v in S.cl_er.values()
                   if len(v) == 1)
    out(f"all {len(S.car)} carrier records: {len(S.cl_er)} clusters "
        f"for {len(S.w['carriers'])} carriers; the "
        f"{sum(sing.values())} single-record clusters by system: "
        + ", ".join(f"{k} {v}" for k, v in sorted(sing.items())) + ".")
    c = S.cl_cust_er
    by = {r["rid"]: r for r in S.cust}
    tp = E.true_pairs(list(by), by)
    p, r, f = E.pair_scores(None, E.cluster_pairs(c), tp)
    n_, mixed, wrong = E.cluster_stats(c, by)
    out(f"customers, name only at 0.92: precision {p:.3f} recall "
        f"{r:.3f}; {mixed} clusters hold more than one customer.")
    hb = {x["rid"]: x for x in S.held}
    htp = E.true_pairs(list(hb), hb)
    miss = set(htp) - set(E.cluster_pairs(cl))
    notes = sum(1 for x, y in miss
                if "note" in (hb[x]["system"], hb[y]["system"]))
    out(f"true pairs still apart after review: {len(miss)}, of which "
        f"{notes} involve a handler note.")


def s7():
    rule("7. the graph, and shape checks on it")
    S = setup()
    G_ = graphs()
    print(f"{'resolution':<12}{'nodes':>7}{'carriers':>9}"
          f"{'customers':>10}{'edges':>7}{'loads w/o carrier':>19}")
    for arm in ("raw", "keymap", "er"):
        g = G_[arm]
        nc, ec = g.counts()
        lone = sum(1 for n, v in g.node.items()
                   if v["label"] == "Load" and not any(
                       r == "CARRIED_BY" for r, _ in g.out[n]))
        print(f"{arm:<12}{sum(nc.values()):>7}{nc.get('Carrier', 0):>9}"
              f"{nc.get('Customer', 0):>10}{sum(ec.values()):>7}"
              f"{lone:>19}")
    out("edges: " + ", ".join(f"{k} {v}" for k, v in sorted(
        G_["er"].counts()[1].items())))
    for arm in ("keymap", "er"):
        bad = E.validate(G_[arm])
        print(f"shape violations on the {arm} graph: {len(bad)}")
    g = S.graph("er")
    planted = E.plant_defects(g)
    bad = E.validate(g)
    out(f"after planting {sum(planted.values())} defects "
        f"({planted}): {len(bad)} violations")
    for n, m in bad[:4]:
        print(f"  {n}: {m}")


def s8():
    rule("8. judged questions by number of hops")
    S = setup()
    qs = questions()
    arms = ["keymap-join", "er-join", "graph:raw", "graph:keymap",
            "graph:er", "hybrid"]
    res = {}
    gs = graphs()
    for a in arms:
        g = gs[a.split(":")[1]] if a.startswith("graph") else None
        res[a] = G.score_arm(S, qs, a, g)
    print(f"{'arm (mean F1)':<16}" + "".join(
        f"{G.HOP_NAMES[k]:>12}" for k in range(4)))
    for a in arms:
        print(f"{a:<16}" + "".join(f"{res[a][k]:>12.3f}"
                                   for k in range(4)))
    agree = 0
    for k, i, _ in qs:
        a = G.graph_answer(gs["er"], S, k, i, "er")
        b = G.join_answer(S, k, i, "er")
        agree += a == b
    out(f"graph walk and joins on the same resolved keys give the "
        f"same set on {agree} of {len(qs)} questions")
    out("three hops with the customers resolved from the truth: "
        f"{G.three_hops_true_customers(S, qs):.3f}")
    nq = Counter(k for k, _, _ in qs)
    out("questions per kind: " + ", ".join(
        f"{G.HOP_NAMES[k]} {nq[k]}" for k in range(4)))


def s9():
    rule("9. a graph in front of the search")
    S = setup()
    ps = pairs()
    g = {a: graphs()[a] for a in ("keymap", "er")}
    out(f"{len(ps)} questions: what did handlers write about an "
        "issue for a carrier at a site?")
    print(f"{'arm':<30}{'P@3':>7}{'not placed':>12}")
    for name, arm in (("hybrid search alone", "hybrid"),
                      ("key map, then search", "keymap"),
                      ("graph, unranked", "er-only"),
                      ("graph, then search (question)", "er-full"),
                      ("graph, then search (topic)", "er")):
        p, r, fall = G.retrieval_arm(S, ps, arm, 3, g)
        print(f"{name:<30}{p:>7.3f}{fall:>12}")
    out("'not placed' counts questions where the carrier or site "
        "could not be found in the graph and the arm fell back to the "
        "plain hybrid search.")


def s10():
    rule("10. one claim in full")
    S = setup()
    cid = "CL-137"
    cl = S.claims[cid]
    ld = S.loads[cl["lid"]]
    k = ld["carrier_id"]
    out(f"{cid} names {ld['lid']}: {ld['day']} at {ld['site_code']}, "
        f"carried by {k}; the load names its carrier by "
        f"'{S.by[ld['cref']]['name']}' ({ld['feed']} feed).")
    g = graphs()["er"]
    near = lambda v: abs((v["day"] - ld["day"]).days) <= 7
    ks = g.walk(ld["lid"], [("AT_SITE",), ("AT_SITE", "in", near),
                            ("CARRIED_BY",)])
    print(f"carriers at {ld['site_code']} within a week: "
          f"{len(ks)} nodes, {len(S.true_of(ks))} carriers; truth "
          f"{len(G.truth_sets(S, 2, cid))}")
    for arm in ("keymap-join", "er-join", "hybrid"):
        got = G.score_arm(S, [(2, cid, "Which carriers served the "
                               "site that handled the load named in "
                               f"claim {cid} in the week around it?")],
                          arm)
        print(f"  {arm:<12} F1 {got[2]:.3f}")
    out("walk: Claim -ON_LOAD-> Load -AT_SITE-> Site <-AT_SITE- Load "
        "-CARRIED_BY-> Carrier")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
