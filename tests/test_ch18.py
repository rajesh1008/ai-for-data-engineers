"""Pins every Chapter 18 number quoted in the book. No model is
called: pages, words, values, redactions and leak verdicts are the
kit's own; the timeline, the two scrub policies, the answer log and
the constructed drifts are invented and labelled in the chapter."""
from westbrook_kit import ch17 as L
from westbrook_kit import ch18 as M
from westbrook_kit import provlab as G
from westbrook_kit import textquality as Q
from westbrook_kit import versions as V


def test_content_ids_are_stable_and_keyed_ids_differ():
    a = V.content_id("POD page text", "read")
    assert a == V.content_id("POD page text", "read")
    assert a != V.content_id("POD page text", "scrubbed")
    assert a != V.content_id("POD page text", "read", V.KEY)
    assert len(a) == 16


def test_policy_hash_ignores_order_and_sees_changes():
    a = dict(mode="raster", pad=5.0)
    assert V.policy_hash(a) == V.policy_hash(dict(pad=5.0,
                                                  mode="raster"))
    assert V.policy_hash(a) != V.policy_hash(dict(a, pad=2.0))
    assert V.policy_hash(G.POLICY_A) != V.policy_hash(G.POLICY_B)


def test_word_diff_counts():
    d = V.word_diff("Tel: 312-555-0143 Dana Whitcombe",
                    "Tel: Dana Whitcombe")
    assert d == {"kept": 3, "removed": 1}
    assert V.word_diff("a b c", "a x c") == {"kept": 2, "replaced": 1}


def test_store_walks_both_ways_and_explains():
    st = V.ProvStore()
    a = st.entity("arrived", "page")
    r = st.entity("read", "page read")
    v = st.entity("value", "WB-1", key=V.KEY)
    st.record(st.activity("read", "reader@1", "c1"), [a], [r])
    st.record(st.activity("extract", "x@16"), [r], [v])
    assert st.ancestors(v) == [r, a]
    assert st.descendants(a) == [r, v]
    rows = st.explain(v)
    assert [x[1] for x in rows] == ["x@16", "reader@1", "(arrived)"]
    st.invalidate([v], "erase:1")
    assert not st.live(v) and st.live(r)


def test_psi_is_zero_for_the_same_sample_and_pins_the_drift():
    xs = [0.5, 0.75, 0.85, 0.92, 0.97, 0.99]
    assert Q.psi(xs, xs) == 0
    ref = M.scores([f for w in M.weeks()[:2] for f in w])
    assert round(Q.psi(ref, M.scores(M.drift_weeks()[0][1])), 3) \
        == 0.323
    assert round(M.null_psi()[0], 3) == 0.070


def test_completeness_and_repeats_see_what_readability_cannot():
    prior = [f for w in M.weeks()[:3] for f in w]
    _, trunc = M.drift_weeks()[1]
    _, again = M.drift_weeks()[2]
    assert Q.completeness(trunc) == (270, 298)
    assert Q.completeness(M.weeks()[3]) == (298, 298)
    assert Q.repeats(again, prior) == (27, 14)
    ref = M.scores([f for w in M.weeks()[:2] for f in w])
    assert Q.psi(ref, M.scores(trunc)) < M.null_psi()[0]


def test_drifted_pages_do_not_touch_earlier_caches():
    f = M.weeks()[3][0]
    g = Q.degrade(f)
    assert all(p.file_id.endswith("#18s") for p in g.pages
               if p.kind != "born_digital")
    assert all(pd.page.file_id.endswith("#17") for pd in L.pds())


def test_graph_counts():
    st, pages, answers = G.build()
    k = st.by_kind(st.ent)
    assert (k["arrived"], k["read"], k["scrubbed"]) == (1100,) * 3
    assert k["value"] == 5542 and k["summary_row"] == 933
    assert k["chunk"] == 2197 and len(answers) == 400
    same = sum(pg["chunks"][0] == pg["chunks"][1]
               for pg in pages.values())
    assert same == 3


def test_which_version_and_which_policy():
    st, pages, answers = G.build()
    assert G.version_question(answers, pages) == (400, 85, 345, 2)
    pq = G.policy_question(st, pages)
    assert (pq[("A", "pages")], pq[("A", "leak")]) == (550, 132)
    assert (pq[("B", "pages")], pq[("B", "leak")]) == (550, 26)
    assert G.rescrub_A(pages) == (132, 28)


def test_a_reader_upgrade():
    assert G.changed_values() == (617, 2978, 790, 217)


def test_erasure_reaches_derived_values():
    st, pages, _ = G.build()
    docs, walk, search, _ = G.erasure_reach(98)
    assert len(docs) == 25 and len(walk) == 262
    for d in docs:
        for name, f, v in pages[d]["values"]:
            assert v in walk
        if "row" in pages[d]:
            assert pages[d]["row"] in walk
    hold = {e for e in walk if G.holds(st, pages, e, 98)}
    assert len(hold) == 54 and len(search) == 44
    assert search <= hold <= walk


def test_storage_cost():
    st, _, _ = G.build()
    n, b = st.size()
    assert n == 26133 and 1_990_000 < b < 2_000_000
