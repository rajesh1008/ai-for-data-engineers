"""Chapter 23 lab: how much of this is AI?

Run: python -m westbrook_kit.ch23
Sections: 1 the ledger; 2 a month of receipts; 3 the rule tier,
field by field; 4 seven ways to read the month; 5 where the model
earns its place, field by field; 6 a new customer's paper; 7 the 809
transforms, step by step; 8 a month of alerts.
No model is called. The stand-in model is a seeded function with
assumed rates; the person is assumed always right. Assumptions:
configs/ch23.yaml.
"""
import textwrap
from collections import Counter

from . import deterministic as D


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def per_field_cost(r):
    return r["usd"] / r["fields"]


def breakeven(data, f):
    """Cost of one wrong accepted value at which sending the rule
    tier's leftovers to a person costs the same as sending them to
    the model (None if the model adds no wrong values)."""
    p = D.run(data, "rules, then a person", (f,))
    m = D.run(data, "rules, model, validators", (f,))
    extra = m["wrong"] - p["wrong"]
    if extra <= 0:
        return p, m, None
    return p, m, (p["usd"] - m["usd"]) / extra


def learn_c09():
    """The two entries a person adds after reading C09's first week:
    a date convention and the Spanish phrases. Returns an undo."""
    old_c, old_p = dict(D.CONVENTION), dict(D.PHRASES)
    D.CONVENTION["C09"] = "dmy."
    for c, ps in D.C09_NOTES.items():
        for p in ps:
            D.PHRASES[p.lower()] = c

    def undo():
        D.CONVENTION.clear()
        D.CONVENTION.update(old_c)
        D.PHRASES.clear()
        D.PHRASES.update(old_p)
    return undo


def main():
    data = D.make_receipts()
    recs = data["receipts"]

    rule("1 the ledger: where the book put a model")
    for k, v in D.EARLIER.items():
        out(f"{k}: {v}")
    out("keying a receipt's fields (Ch16), translating transforms "
        "(Ch22) and triaging alerts (Ch14): computed below")

    rule("2 a month of receipts (May 2027)")
    n = len(recs)
    print(f"receipts {n:,}, fields {n * len(D.FIELDS):,}")
    cust = Counter(r["customer"] for r in recs)
    out("by customer: " + ", ".join(f"{c} {cust[c]}"
                                    for c in sorted(cust)))
    ship = sum(not r["booking"]["container"][3] in "UJZ"
               for r in recs)
    short = sum(r["truth"]["pallets"] != r["booking"]["pallets"]
                for r in recs)
    hardn = sum(r["hard_note"] for r in recs)
    print(f"shipper-owned units {ship}; short deliveries {short}; "
          f"notes no list holds {hardn}")

    rule("3 the rule tier, field by field")
    print(f"{'field':10}{'settled':>9}{'share':>8}{'wrong':>7}"
          f"{'exceptions':>12}{'left':>6}")
    for f, v in D.rule_profile(data).items():
        left = v["n"] - v["accepted"] - v["exceptions"]
        print(f"{f:10}{v['accepted']:>9}{pct(v['accepted'], v['n']):>8}"
              f"{v['wrong']:>7}{v['exceptions']:>12}{left:>6}")
    k = D.rule_profile(data, "keywords")["note"]
    p = D.rule_profile(data, "phrases")["note"]
    out(f"note by keywords: settled {k['accepted']}, wrong "
        f"{k['wrong']}; by the phrase list: settled "
        f"{p['accepted']}, wrong {p['wrong']}")

    rule("4 seven ways to read the month (5,000 fields)")
    print(f"{'strategy':33}{'rules':>6}{'model':>6}{'held':>6}"
          f"{'wrong':>6}{'calls':>6}{'cost $':>8}")
    for s in D.STRATEGIES:
        r = D.run(data, s)
        print(f"{s:33}{r['rule']:>6}{r['model']:>6}{r['held']:>6}"
              f"{r['wrong']:>6}{r['calls']:>6}{r['usd']:>8.2f}")
    a = D.run(data, "person only")
    c = D.run(data, "rules, model, validators")
    out(f"cost per field: person only ${per_field_cost(a):.4f}; "
        f"rules, model, validators ${per_field_cost(c):.4f}; "
        f"model calls {c['calls']} of {c['fields']:,} fields "
        f"({pct(c['calls'], c['fields'])})")

    rule("5 where the model earns its place, field by field")
    print(f"{'field':10}{'left':>6}{'person $':>10}{'model $':>9}"
          f"{'+wrong':>8}{'break-even $':>14}")
    for f in D.FIELDS:
        p, m, be = breakeven(data, f)
        left = p["held"]
        b = "-" if be is None else f"{be:.2f}"
        print(f"{f:10}{left:>6}{p['usd']:>10.2f}{m['usd']:>9.2f}"
              f"{m['wrong'] - p['wrong']:>8}{b:>14}")
    out("break-even: the cost of one wrong accepted value at which a "
        "person and the model cost the same for that field's leftovers")

    rule("6 a new customer's paper (C09, 200 receipts)")
    d2 = D.make_receipts(new_customer=200)
    v = D.rule_profile(d2, customer="C09")
    out("rule tier on C09: " + ", ".join(
        f"{f} {v[f]['accepted']}/{v[f]['n']}" for f in D.FIELDS))
    for s in ("rules, model, validators", "rules that never abstain"):
        r = D.run(d2, s)
        print(f"{s:33} wrong {r['wrong']:>4}, calls {r['calls']:>4}, "
              f"${r['usd']:.2f}")
    undo = learn_c09()
    try:
        v = D.rule_profile(d2, customer="C09")
        r = D.run(d2, "rules, model, validators")
    finally:
        undo()
    out("after a date convention and six phrases are added: " +
        ", ".join(f"{f} {v[f]['accepted']}/{v[f]['n']}"
                  for f in D.FIELDS))
    print(f"{'rules, model, validators':33} wrong {r['wrong']:>4}, "
          f"calls {r['calls']:>4}, ${r['usd']:.2f}")

    rule("7 the 809 transforms, step by step")
    t = D.transform_split(D.make_steps())
    out(f"transforms 809: every step mappable {t['full']} "
        f"({pct(t['full'], 809)}); at least one step not "
        f"{t['part']}")
    print(f"steps {t['steps']:,}; not mappable {t['left']} "
          f"({pct(t['left'], t['steps'])})")
    for k, v in t["why"].most_common():
        print(f"  {k:22}{v:>5}")
    out(f"fully mappable jobs feeding a paid figure: {t['paid_full']}; "
        f"of the 12 untouched jobs still read, {t['old_part']} need a "
        "decision on at least one step")

    rule("8 a month of alerts")
    a = D.triage_alerts(D.make_alerts())
    out(f"alerts {a['alerts']}: behind one upstream failure "
        f"{a['grouped']} (incidents {a['incidents']}); runbook "
        f"{a['runbook']}; no runbook {a['novel']}")
    out(f"settled by lineage and the runbook table: "
        f"{a['grouped'] + a['runbook']} of {a['alerts']} "
        f"({pct(a['grouped'] + a['runbook'], a['alerts'])}); left for "
        f"a summary and a person: {a['novel']} alerts and "
        f"{a['incidents']} incidents")


if __name__ == "__main__":
    main()
