"""Chapter 16 lab: extraction with validation.

Run: python -m westbrook_kit.ch16
Sections: 1 what a schema guarantees; 2 check digits; 3 how crowded
an identifier space is; 4 the record; 5 dates; 6 a second reading;
7 the ladder of layers; 8 where a held value goes; 9 audit and money.
No model is called. The pages are Chapter 15's fixture; the extractor
is a stand-in; the records are built from the answer key and damaged
(sor.py); the checks, the verdicts and the arithmetic are real code.
"""
import random
import textwrap
from collections import Counter

from . import ch15 as C
from . import extraction as X
from . import fixtures as F
from . import sor
from . import validation as V

FIELD_SECONDS = 20     # a person checking one held field (assumed)
HOURS_FTE = 120        # productive hours a month (assumed)
LADDER = [("schema only", ("format",), False),
          ("confidence 0.90", ("format", "conf"), False),
          ("+ address", ("format", "address"), False),
          ("+ record", ("format", "address", "record"), False),
          ("+ second reader", V.LAYERS, False),
          ("+ record breaks ties", V.LAYERS, True)]

_C = {}


def say(s=""):
    """print, wrapped at 72 columns (long lines only)."""
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_long_words=False) if len(s) > 72 else s)


def docs():
    if "d" not in _C:
        _C["d"] = X.extract_corpus(C.corpus())
    return _C["d"]


def records():
    if "r" not in _C:
        _C["r"] = sor.build(docs())
    return _C["r"]


def run(layers=V.LAYERS, conf_min=0.90, corr=0.0, ds=None, rec=None,
        adj=True):
    return V.validate_docs(ds or docs(), rec or records(), layers,
                           conf_min, corr, adj)


def tally(res):
    acc = [v for d, v in res if v.status == "accept"]
    wrong = sum(not v.right for v in acc)
    held_right = sum(v.right for d, v in res if v.status != "accept"
                     and v.present_in_truth)
    return len(res), len(acc), wrong, held_right


# ---- 2 and 3: studies that need no pages ---------------------------

def _digits(r, n):
    return "".join(r.choice("0123456789") for _ in range(n))


def check_digit_study(n=2000, seed=164):
    """Brute-force what a check digit catches. Returns rows
    (scheme, error, caught, total)."""
    r = random.Random(seed)
    rows = {}

    def add(scheme, err, caught):
        a = rows.setdefault((scheme, err), [0, 0])
        a[0] += caught
        a[1] += 1

    for _ in range(n):
        body = r.choice(X.OWNERS) + _digits(r, 6)
        num = body + str(X.iso6346_check(body))
        ok = X.iso6346_ok
        for i in range(4, 11):
            for dgt in "0123456789":
                if dgt != num[i]:
                    add("ISO 6346", "one digit changed",
                        not ok(num[:i] + dgt + num[i + 1:]))
        for i in range(4, 10):
            if num[i] != num[i + 1]:
                t = num[:i] + num[i + 1] + num[i] + num[i + 2:]
                add("ISO 6346", "two neighbours swapped", not ok(t))
        for i in range(3):
            for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                if ch != num[i]:
                    add("ISO 6346", "one letter changed",
                        not ok(num[:i] + ch + num[i + 1:]))
        i, j = r.sample(range(4, 11), 2)
        t = list(num)
        t[i], t[j] = r.choice("0123456789"), r.choice("0123456789")
        if "".join(t) != num:
            add("ISO 6346", "two digits changed", not ok("".join(t)))
        body = _digits(r, 17)
        num = body + str(X.gs1_check(body))

        def gok(s):
            return X.gs1_check(s[:-1]) == int(s[-1])
        for i in range(18):
            for dgt in "0123456789":
                if dgt != num[i]:
                    add("GS1 mod 10", "one digit changed",
                        not gok(num[:i] + dgt + num[i + 1:]))
        for i in range(17):
            if num[i] != num[i + 1]:
                t = num[:i] + num[i + 1] + num[i] + num[i + 2:]
                add("GS1 mod 10", "two neighbours swapped", not gok(t))
        i, j = r.sample(range(18), 2)
        t = list(num)
        t[i], t[j] = r.choice("0123456789"), r.choice("0123456789")
        if "".join(t) != num:
            add("GS1 mod 10", "two digits changed", not gok("".join(t)))
    return [(s, e, a, b) for (s, e), (a, b) in rows.items()]


def neighbours(value, keys, alphabet="0123456789", tail=6):
    """Other keys one character away (same length), tail only."""
    out = []
    for i in range(len(value) - tail, len(value)):
        for ch in alphabet:
            if ch != value[i]:
                c = value[:i] + ch + value[i + 1:]
                if c in keys:
                    out.append(c)
    return out


def density(keys, tail=6):
    """Share of one-digit changes to the tail that land on another
    valid key, and the share of keys with such a neighbour."""
    ks = set(keys)
    hit = tot = withn = 0
    for k in ks:
        n = 0
        for i in range(len(k) - tail, len(k)):
            for ch in "0123456789":
                if ch != k[i]:
                    tot += 1
                    if k[:i] + ch + k[i + 1:] in ks:
                        hit += 1
                        n += 1
        withn += n > 0
    return hit / tot, withn / len(ks)


def repair_study():
    """What nearest-key repair does: fix a misread id, or 'fix' a
    correct id that the record does not have."""
    rec, ds = records(), docs()
    keys = set(rec.orders)
    fixed = wrong_fix = no_nb = 0
    absent_ok = absent_bad = 0
    for d in ds:
        f = d.fields.get("shipment")
        t = d.truth.get("shipment")
        if f is None or t is None or f.value in keys:
            continue
        nb = neighbours(f.value, keys)
        if f.value == t:           # right, but not in the record
            if nb:
                absent_bad += 1
            else:
                absent_ok += 1
        elif len(nb) == 1 and nb[0] == t:
            fixed += 1
        elif nb:
            wrong_fix += 1
        else:
            no_nb += 1
    return fixed, wrong_fix, no_nb, absent_ok, absent_bad


# ---- 5: dates --------------------------------------------------------

def date_study():
    rec = records()
    n = amb = 0
    right = Counter()
    for d in docs():
        f = d.fields.get("delivery_date")
        if f is None or "delivery_date" not in d.truth or \
                f.value != d.truth["delivery_date"]:
            continue
        n += 1
        c = V.date_candidates(f.value)
        two = len(c) == 2
        amb += two
        cust = d.truth.get("customer")
        o = rec.orders.get(d.truth.get("shipment"))
        for how, got in (
                ("month first", c[0] if c else None),
                ("convention", V.resolve_date(f.value, None, cust)[0]),
                ("record", V.resolve_date(
                    f.value, o.delivered if o else None, cust)[0])):
            if two:
                right[(how, "ok")] += got == d.true_date
                right[(how, "none")] += got is None
    return n, amb, right


def date_forms():
    k = Counter()
    for d in docs():
        if d.dtype == "proof_of_delivery" and \
                "delivery_date" in d.truth:
            t = d.truth["delivery_date"]
            k["ambiguous numeric" if len(V.date_candidates(t)) == 2
              else "one reading"] += 1
    return k


# ---- 8: where a held value goes ---------------------------------

def cause(d, v, rec):
    if not X.is_right(d.fields[v.name], d.truth):
        return "read error"
    sh = d.fields.get("shipment")
    if sh and v.name not in V.FREE and v.name != "shipment" and \
            "shipment" in d.truth and not X.is_right(sh, d.truth):
        return "anchor read wrong"
    key = d.truth.get("shipment")
    if v.name in ("invoice_no", "amount_due"):
        key = d.truth.get("invoice_no")
    if v.name in ("bl_ref", "rate"):
        key = d.truth.get("bl_ref")
    f = rec.fault.get(key)
    if f == "keying":
        return "record keyed wrong"
    if f == "real":
        return "real discrepancy"
    if f == "missing":
        return "not in record"
    if f == "collision":
        return "id collision (fixture)"
    if f == "paper" and v.name == "customer_po":
        return "paper wrong"
    return "no fault in record"


def route_table(res):
    rec = records()
    t = Counter()
    for d, v in res:
        if v.status != "accept":
            t[(v.route, cause(d, v, rec))] += 1
    return t


def main():
    ds, rec = docs(), records()
    n_f = sum(len(d.fields) for d in ds)
    say("== 1. What a schema guarantees")
    right = sum(X.is_right(f, d.truth) for d in ds
                for f in d.fields.values())
    ok_schema = [(d, f) for d in ds for f in d.fields.values()
                 if not V.schema_errors(f.name, f.value)]
    wrong_ok = sum(not X.is_right(f, d.truth) for d, f in ok_schema)
    say(f"documents {len(ds)}, fields extracted {n_f}, "
          f"right {right} ({right / n_f:.1%})")
    say(f"schema-valid {len(ok_schema)}, of which wrong {wrong_ok} "
          f"({wrong_ok / len(ok_schema):.2%})")
    cnt = Counter(f.defect or "read" for d in ds
                  for f in d.fields.values()
                  if not X.is_right(f, d.truth))
    say("wrong fields by origin: " + ", ".join(
        f"{k} {v}" for k, v in sorted(cnt.items())))
    ty = Counter(d.dtype for d in ds)
    say("documents by type: " + ", ".join(
        f"{k} {v}" for k, v in sorted(ty.items())))
    absent = sum(1 for d in ds for n, _, _, _ in X.SPEC[d.dtype]
                 if n not in d.truth)
    say(f"fields printed on no page: {absent}; filled in anyway: "
          f"{cnt['header_fill']}")

    say("== 2. Check digits")
    say("scheme       error                   caught       of")
    for s, e, a, b in check_digit_study():
        say(f"{s:<12} {e:<23} {a / b:>6.1%} {b:>7}")
    cs = [(d, f) for d in ds for f in d.fields.values()
          if f.name == "container"]
    bad = [(d, f) for d, f in cs if not X.is_right(f, d.truth)]
    caught = sum(bool(V.structure_errors("container", f.value))
                 for d, f in bad)
    say(f"containers read {len(cs)}, wrong {len(bad)}, "
          f"caught by schema or check digit {caught}")
    say(f"ISO 6346: CSQU3054383 ok {X.iso6346_ok('CSQU3054383')}; "
          f"CSQU3054388 ok {X.iso6346_ok('CSQU3054388')}")

    say("== 3. How crowded an identifier space is")
    ids = [d.truth["shipment"] for d in ds if "shipment" in d.truth]
    seq = [s.shipment_id for s in F.make_shipments()]
    for name, ks in (("page corpus ids", ids), ("TMS sequence", seq)):
        a, b = density(ks)
        say(f"{name:<16} keys {len(set(ks)):>4}: one-digit changes "
              f"on a valid key {a:.2%}; keys with a neighbour {b:.1%}")
    fx, wf, nn, ao, ab = repair_study()
    say(f"misread ids not in the record: repaired right {fx}, "
          f"repaired wrong {wf}, no neighbour {nn}")
    say(f"right ids missing from the record: no neighbour {ao}, "
          f"would be 'repaired' to another order {ab}")

    say("== 4. The record")
    say(f"orders {len(rec.orders)}, loads {len(rec.loads)}, "
          f"billing {len(rec.billing)}")
    fk = Counter(rec.fault.values())
    say("record faults (answer key): " + ", ".join(
        f"{k} {v}" for k, v in sorted(fk.items())))
    res = run()
    rc = Counter(r for d, v in res for r in v.reasons)
    say("reasons given: " + ", ".join(
        f"{k} {v}" for k, v in sorted(rc.items())))
    by = Counter((d.dtype, v.status) for d, v in res)
    for t in sorted(ty):
        n_t = sum(by[(t, s)] for s in ("accept", "hold", "refuse"))
        say(f"  {t:<19} fields {n_t:>5}"
              f"  accept {by[(t, 'accept')]:>5}"
              f"  hold {by[(t, 'hold')]:>4}"
              f"  refuse {by[(t, 'refuse')]:>3}")

    say("== 5. Dates")
    k = date_forms()
    say(f"proofs with a date: {sum(k.values())}; two readings "
          f"{k['ambiguous numeric']}, one {k['one reading']}")
    n, amb, rt = date_study()
    say(f"dates read right {n}; with two readings {amb}")
    for how in ("month first", "convention", "record"):
        say(f"  {how:<12} right {rt[(how, 'ok')]:>3} of {amb}, "
              f"none {rt[(how, 'none')]}")

    say("== 6. A second reading")
    fr = fw = ar = aw = 0
    for d in ds:
        if d.page.kind == "born_digital":
            continue
        for f in d.fields.values():
            if f.name not in X.MATTER:
                continue
            dis = V.P.norm(V.second_value(d, f)) != V.P.norm(f.value)
            if X.is_right(f, d.truth):
                ar += 1
                fr += dis
            else:
                aw += 1
                fw += dis
    say(f"values that matter on scanned pages: right {ar} "
          f"(second reader disagrees {fr}), wrong {aw} "
          f"(disagrees {fw})")
    say("share of the first reader's mistakes that the second repeats:")
    for c in (0.0, 0.3, 0.6):
        t1 = tally(run(("format", "address", "second"), 0.9, c))
        t2 = tally(run(V.LAYERS, 0.9, c))
        say(f"  repeat {c:.1f}: format+address+second wrong {t1[2]:>3}"
              f" of {t1[1]}; full stack wrong {t2[2]} of {t2[1]}")

    say("== 7. The ladder")
    say("policy                 accepted  wrong  held  held right")
    prev = None
    for name, layers, adj in LADDER:
        t = tally(run(layers, 0.9, 0.0, None, None, adj))
        say(f"{name:<22} {t[1]:>8} {t[2]:>6} {t[0] - t[1]:>5} "
              f"{t[3]:>11}")
        if prev and name != "confidence 0.90":
            dh, dw = (prev[0] - t[1]), prev[1] - t[2]
            say(f"    {dh:+d} held, {dw:+d} wrong avoided"
                + (f", {dh * FIELD_SECONDS / dw:,.0f} s each"
                   if dw > 0 and dh > 0 else ""))
        if name != "confidence 0.90":
            prev = (t[1], t[2])
    say("with one layer taken away from the final policy:")
    for L in V.LAYERS:
        t = tally(run(tuple(x for x in V.LAYERS if x != L)))
        say(f"  without {L:<8} accepted {t[1]:>5}  wrong {t[2]:>3}")
    t = tally(run(V.LAYERS + ("conf",)))
    say(f"  with a confidence gate added: accepted {t[1]}, "
          f"wrong {t[2]}")

    say("== 8. Where a held value goes")
    res = run()
    rt = route_table(res)
    routes = ["reread", "exception", "review", "refuse"]
    causes = ["read error", "record keyed wrong", "paper wrong",
              "real discrepancy", "not in record",
              "id collision (fixture)", "anchor read wrong",
              "no fault in record"]
    say(f"{'cause':<20}" + "".join(f"{r:>10}" for r in routes))
    for c in causes:
        say(f"{c:<20}" + "".join(f"{rt[(r, c)]:>10}" for r in routes))

    say("== 9. Audit and money")
    res = run()
    t = tally(res)
    say(f"full stack: accepted {t[1]} of {t[0]}, wrong {t[2]}, "
          f"held {t[0] - t[1]}")
    for m in (100, 300, 1000):
        say(f"  zero wrong in a sample of {m}: error rate below "
              f"{V.upper_bound(0, m):.2%} (95%)")
    share = len(ds) / sum(1 for p in C.pages() if p.doc_page == 1)
    per_doc = n_f / len(ds)
    fields_m = C.MONTH_DOCS * share * per_doc
    for name, layers, adj in (LADDER[0], LADDER[-1]):
        tt = tally(run(layers, 0.9, 0.0, None, None, adj))
        held = (tt[0] - tt[1]) / tt[0]
        h = V.hours(fields_m * held, FIELD_SECONDS)
        say(f"  {name:<12} held {held:.1%}: {fields_m * held:,.0f} "
              f"fields a month, {h:,.0f} hours, "
              f"{h / HOURS_FTE:.1f} FTE")
    say(f"fields a month {fields_m:,.0f} ({per_doc:.2f} a document, "
          f"{share:.1%} of documents in scope)")


if __name__ == "__main__":
    main()
