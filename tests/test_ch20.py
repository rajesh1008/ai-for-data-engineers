"""Pins the mechanisms behind every Chapter 20 number. No model is
called; every order, document, person and rate is invented."""
from collections import Counter

from westbrook_kit import ch20 as L
from westbrook_kit import ch20_exercises as X
from westbrook_kit import refscrub as R
from westbrook_kit import versions as V


def test_month_has_forty_thousand_documents():
    orders, docs = R.month()
    assert len(orders) == 16000 and len(docs) == 39973
    assert Counter(d.dtype for d in docs)["customs"] == 7973
    assert Counter(d.ref_form for d in docs) == \
        {"clean": 36970, "split": 2387, "smudged": 616}


def test_policy_b_keeps_keys_and_b2_removes_them():
    _, docs = R.month()
    d = X.one_pod()
    b = R.text(R.scrub(d, R.POLICY_B))
    b2 = R.text(R.scrub(d, R.POLICY_B2))
    assert d.order.ref in b and d.order.po in b
    assert d.order.ref not in b2 and d.order.po not in b2
    assert d.did in b2                      # six digits: not a target
    split = next(x for x in docs if x.ref_form == "split")
    assert R.key_survives(split, R.scrub(split, R.POLICY_B2))


def test_b2_catches_the_damaged_tax_numbers_b_misses():
    _, docs = R.month()
    assert L.tax_caught(docs, R.POLICY_B) == (6787, 7973)
    assert L.tax_caught(docs, R.POLICY_B2) == (7973, 7973)


def test_b3_tokens_keep_the_key_and_remove_the_person():
    d = X.one_pod()
    keys = {d.order.ref, d.order.po}
    t = R.text(R.scrub(d, R.POLICY_B3, keys))
    assert R.token(d.order.ref) in t and d.order.ref not in t
    assert d.lines[5][-1] not in t          # the receiver's telephone
    assert R.token(d.order.ref, key=b"another-key") != \
        R.token(d.order.ref)


def test_reader_paths_under_each_policy():
    paths = {p: Counter(x.path for x in R.run(p, fb)["exs"])
             for p, fb in (("B", "all"), ("B2", "all"))}
    assert paths["B"] == {"read": 39357, "recovered": 419,
                          "inferred": 197}
    assert paths["B2"] == {"read": 2387, "recovered": 26328,
                           "inferred": 11258}
    p3 = Counter(x.path for x in R.run("B3", "unique")["exs"])
    assert p3 == {"token": 36970, "read": 2387, "recovered": 419,
                  "none": 197}


def test_the_tests_pass_while_the_joins_are_wrong():
    B2 = R.run("B2")
    assert all(x.ref in B2["by_ref"] for x in B2["exs"])   # relationships
    assert Counter(B2["verdict"])["record_mismatch"] == 2572
    assert len(B2["docs"]) - sum(R.right(B2)) == 7406


def test_summary_by_customer_looks_complete():
    B2 = R.run("B2")
    want, got = R.summary_by_customer(B2)
    assert want == got
    g = R.order_grain(B2)
    assert g["another order's"] == 1350 and g["none"] == 0


def test_customs_entries_are_wrong_and_silent():
    B2 = R.run("B2")
    rows = [(d, k, v) for d, k, v in zip(B2["docs"], R.right(B2),
                                         B2["verdict"])
            if d.dtype == "customs" and not k]
    assert len(rows) == 4725
    assert all(v == "pass" for _, _, v in rows)


def test_daily_lines_alarm_on_the_first_day():
    rb, r2 = R.daily(R.run("B")), R.daily(R.run("B2"))
    lim = L.p_limit(L.total(rb, "fallback"), 1289)
    assert L.first_alarm(r2, "kept", 0.99) == R.START
    assert L.first_alarm(r2, "fallback", lim) == R.START
    assert L.first_alarm(rb, "kept", 0.99) is None
    assert L.first_alarm(rb, "fallback", lim) is None


def test_repair_selects_by_policy_hash_and_holds_the_rest():
    B2 = R.run("B2")
    st = R.provenance(B2, "B2")
    h = V.policy_hash(R.POLICY_B2)
    sel = [e for e in st.ent.values() if e.kind == "scrubbed"
           and st.act[st.gen[e.eid]].config == h]
    assert len(sel) == 39973
    B3 = R.run("B3", "unique")
    v = Counter(B3["verdict"])
    assert v["no_record_anchor"] == 197
    assert sum(x.ref is not None and not k for x, k in
               zip(B3["exs"], R.right(B3))) == 0
    assert R.billing(B3)[0] == 40


def test_fallback_is_right_only_when_the_rest_were_read():
    key, orders, rows = X.one_site_day()
    assert len(orders) == 3 and len(rows) == 3
    assert all(x.path == "inferred" and v == "record_mismatch"
               for _, x, v in rows)
    B = R.run("B")
    assert all(k for x, k in zip(B["exs"], R.right(B))
               if x.path == "inferred" and x.dtype != "customs")


def test_exercise_numbers():
    n, res = X.tax_and_keys()
    assert res["B"][0] == 258 and res["B2"][0] == 300
    assert res["B2"][1]["purchase order"] == 0
    lim, days, first = X.rollout(0.01)
    assert days == 13
