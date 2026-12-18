"""Chapter 20 lab: forty thousand documents without their references.

Run: python -m westbrook_kit.ch20
Sections: 1 the month; 2 what each scrub removed; 3 how the reader
found the order; 4 the checks and the tests; 5 the table that looked
complete; 6 what was wrong, and what was silent; 7 what each control
showed, by day; 8 what it cost; 9 the repair through the record.
No model is called. Orders, documents, people and every rate are
invented; the assumptions are in configs/ch20.yaml.
"""
import statistics
import textwrap
from collections import Counter

from . import refscrub as R
from . import versions as V

MONEY = dict(reader_usd_per_1000=10.0, minutes_a_mismatch=6,
             minutes_a_hold=4, cost_of_cash_a_year=0.08)   # assumed
DISCOVERED = R.START.replace(year=2027, month=1, day=20)
LIMITS = dict(survival=0.99, fallback=None, mismatch=None)


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def tax_caught(docs, pol):
    """Tax numbers left with no digit of them readable."""
    n = got = 0
    for d in docs:
        if not d.tax:
            continue
        n += 1
        page = R.scrub(d, pol)
        got += all(t not in R.text(page).split() for t in d.tax.split())
    return got, n


def p_limit(p, n):
    """Upper control limit of a p-chart at three standard errors."""
    return p + 3 * (p * (1 - p) / n) ** 0.5


def share(c, key):
    return c[key] / (c["keyed"] if key == "kept" else c["docs"])


def first_alarm(rows, key, limit):
    for day, c in rows:
        if (share(c, key) < limit) if key == "kept" else \
                (share(c, key) > limit):
            return day
    return None


def total(rows, key):
    c = Counter()
    for _, x in rows:
        c += x
    return share(c, key)


def main():
    orders, docs = R.month()
    B, B2 = R.run("B"), R.run("B2")
    rule("1 the month")
    by = Counter(d.dtype for d in docs)
    sd = Counter((o.site, o.day) for o in orders)
    shared = sum(v for v in sd.values() if v > 1)
    out(f"{len(orders):,} orders, {len(docs):,} documents: "
        f"{by['pod']:,} proofs of delivery, {by['receipt']:,} "
        f"receipts, {by['customs']:,} customs entries")
    out(f"consignee sites used {len({o.site for o in orders}):,}; "
        f"orders sharing a site and day with another {shared:,} "
        f"({pct(shared, len(orders))})")
    forms = Counter(d.ref_form for d in docs)
    out(f"reference read clean {forms['clean']:,}, split by the "
        f"reader {forms['split']:,}, smudged {forms['smudged']:,}")

    rule("2 what each scrub removed (words)")
    print(f"{'':16}{'B':>9}{'B2':>9}{'B3':>9}")
    rem = {p: Counter() for p in ("B", "B2", "B3")}
    for d in docs:
        for p in rem:
            rem[p] += R.removed(d, R.POLICIES[p])
    kinds = ["name", "phone", "licence", "tax number", "reference",
             "purchase order"]
    for k in kinds:
        print(f"{k:16}" + "".join(f"{rem[p][k]:>9,}" for p in rem))
    for p in ("B", "B2", "B3"):
        g, n = tax_caught(docs, R.POLICIES[p])
        kd = [R.keyed(d) for d in docs]
        kept = sum(k and R.key_survives(d, pg) for d, pg, k in
                   zip(docs, R.run(p)["pages"], kd))
        out(f"{p}: tax numbers removed {g:,} of {n:,} ({pct(g, n)}); "
            f"readable references that reach the reader {kept:,} of "
            f"{sum(kd):,} ({pct(kept, sum(kd))})")

    rule("3 how the reader found the order")
    for name, fb in (("B", "all"), ("B2", "all"), ("B3", "all"),
                     ("B3", "unique")):
        x = R.run(name, fb)
        c = Counter(e.path for e in x["exs"])
        out(f"{name} ({fb}): read {c['read']:,}, token {c['token']:,}, "
            f"recovered {c['recovered']:,}, inferred "
            f"{c['inferred']:,}, none {c['none']:,}")

    rule("4 the checks and the tests")
    for name, x in (("B", B), ("B2", B2)):
        v = Counter(x["verdict"])
        nulls = sum(e.ref is None for e in x["exs"])
        orphans = sum(e.ref is not None and e.ref not in x["by_ref"]
                      for e in x["exs"])
        dup = len(docs) - len({e.did for e in x["exs"]})
        out(f"{name}: pass {v['pass']:,}, record_mismatch "
            f"{v['record_mismatch']:,}, no_record_anchor "
            f"{v['no_record_anchor']:,}")
        out(f"    tests failing: not_null(order_ref) {nulls}, "
            f"relationships {orphans}, unique(doc_no) {dup}; rows "
            f"{len(x['exs']):,} of {len(docs):,}")

    rule("5 the table that looked complete (proofs of delivery)")
    want, got = R.summary_by_customer(B2)
    print(f"{'customer':18}{'orders':>8}{'with a POD':>12}")
    for c in sorted(want, key=lambda k: (k == "other accounts", k)):
        print(f"{c:18}{want[c]:>8,}{got[c]:>12,}")
    for name, x in (("B", B), ("B2", B2)):
        g = R.order_grain(x)
        out(f"{name}: orders by the POD attached: its own "
            f"{g['its own']:,}, another order's "
            f"{g[chr(97) + 'nother order' + chr(39) + 's']:,}, none "
            f"{g['none']:,}, two or more {g['two or more']:,}")

    rule("6 what was wrong, and what was silent (B2)")
    ok = R.right(B2)
    wrong = Counter(d.dtype for d, k in zip(docs, ok) if not k)
    silent = Counter(d.dtype for d, k, v in zip(docs, ok, B2["verdict"])
                     if not k and v == "pass")
    for t in R.TYPES:
        out(f"{t}: on the wrong order {wrong[t]:,} of {by[t]:,} "
            f"({pct(wrong[t], by[t])}); passed every check "
            f"{silent[t]:,}")
    out(f"all: wrong {sum(wrong.values()):,} "
        f"({pct(sum(wrong.values()), len(docs))}); silent "
        f"{sum(silent.values()):,}")

    rule("7 what each control showed, by day")
    rb, r2 = R.daily(B), R.daily(B2)
    n = statistics.mean(c["docs"] for _, c in rb)
    base = {k: total(rb, k) for k in ("fallback", "mismatch")}
    lim = {k: p_limit(base[k], n) for k in base}
    out(f"documents a day {n:,.0f}; under B: fallback "
        f"{100 * base['fallback']:.2f}%, mismatch "
        f"{100 * base['mismatch']:.2f}%")
    out(f"alarm lines: survival under {100 * LIMITS['survival']:.0f}%, "
        f"fallback over {100 * lim['fallback']:.2f}%, mismatch over "
        f"{100 * lim['mismatch']:.2f}%")
    for k, lab, limit in (("kept", "reference survives",
                           LIMITS["survival"]),
                          ("fallback", "fallback share",
                           lim["fallback"]),
                          ("mismatch", "mismatch share",
                           lim["mismatch"])):
        a = first_alarm(r2, k, limit)
        out(f"{lab:18} B {100 * total(rb, k):5.1f}%  B2 "
            f"{100 * total(r2, k):5.1f}%  first alarm "
            f"{a.isoformat() if a else 'never'}")
    for p, rows in (("B", rb), ("B2", r2)):
        c = Counter()
        for _, x in rows:
            c += x
        out(f"record, {p}: policy hash "
            f"{V.policy_hash(R.POLICIES[p])}, words removed a page "
            f"{c['removed'] / c['docs']:.2f}")
    out("summary by customer, not_null, relationships: no alarm")
    out(f"order-to-cash reconciliation: {DISCOVERED.isoformat()}")

    rule("8 what it cost (assumed unit costs)")
    held, value = R.billing(B2)
    hb, vb = R.billing(B)
    days = statistics.mean((DISCOVERED - o.day).days for o in orders)
    mm = Counter(B2["verdict"])["record_mismatch"]
    coc = value * days / 365 * MONEY["cost_of_cash_a_year"]
    out(f"invoices held for want of a proof of delivery: B {hb:,}; "
        f"B2 {held:,}, ${value:,.0f}")
    out(f"cost of cash at {100 * MONEY['cost_of_cash_a_year']:.0f}% "
        f"a year over {days:.1f} days on average: ${coc:,.0f}")
    out(f"mismatch exceptions worked: {mm:,}, "
        f"{mm * MONEY['minutes_a_mismatch'] / 60:,.0f} hours")
    out(f"documents to re-read: {len(docs):,}, "
        f"${len(docs) / 1000 * MONEY['reader_usd_per_1000']:,.0f}"
        f" at ${MONEY['reader_usd_per_1000']:.0f} a thousand")
    out(f"customs entries on the wrong order that passed: "
        f"{silent['customs']:,}")

    rule("9 the repair through the record")
    st = R.provenance(B2, "B2")
    h2 = V.policy_hash(R.POLICIES["B2"])
    sel = [e for e in st.ent.values() if e.kind == "scrubbed" and
           st.act[st.gen[e.eid]].config == h2]
    arr = {a for e in sel for a in st.src[e.eid]}
    vals = {v for e in sel for v in st.out[e.eid]}
    out(f"selected by policy hash {h2}: {len(sel):,} scrubbed "
        f"versions, {len(arr):,} arrived versions behind them, "
        f"{len(vals):,} values made from them")
    B3 = R.run("B3", "unique")
    ok3 = R.right(B3)
    v3 = Counter(B3["verdict"])
    held3, val3 = R.billing(B3)
    g3, n3 = tax_caught(docs, R.POLICIES["B3"])
    out("re-scrubbed under B3 from the arrived versions; fallback "
        "for a single candidate only")
    wrong3 = sum(x.ref is not None and not k
                 for x, k in zip(B3["exs"], ok3))
    out(f"on the wrong order {wrong3:,}; held for a person, with no "
        f"order {v3['no_record_anchor']:,}; pass {v3['pass']:,}")
    out(f"tax numbers removed {g3:,} of {n3:,}; invoices held "
        f"{held3:,}, ${val3:,.0f}")
    fixed = sum((not a) and b for a, b in zip(ok, ok3))
    out(f"documents moved to their own order in the repair {fixed:,}")


if __name__ == "__main__":
    main()
