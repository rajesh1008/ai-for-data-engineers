"""Chapter 16 worked exercises.

Run: python -m westbrook_kit.ch16_exercises
16.1 what a schema lets through; 16.2 what a check digit cannot see;
16.3 a confidence gate in front of the record; 16.4 how big an audit
sample must be; 16.5 which policy fits a review budget; 16.6 Harrow
& Pike and Saltmarsh. No model is called; every value is synthetic.
"""
from collections import Counter

from . import ch15 as C
from . import ch16 as L
from .ch16 import say
from . import extraction as X
from . import pagecorpus as P
from . import sor
from . import validation as V

BUDGET_HOURS = 400          # a review team's month (assumed)


def main():
    ds = L.docs()
    say("== Exercise 16.1: what a schema lets through")
    ok = [(d, f) for d in ds for f in d.fields.values()
          if not V.schema_errors(f.name, f.value)
          and not X.is_right(f, d.truth)]
    by = Counter(f.name for d, f in ok)
    say(f"  schema-valid and wrong: {len(ok)}; commonest fields: "
          + ", ".join(f"{k} {v}" for k, v in by.most_common(4)))
    by = Counter(f.defect or "digit or word misread" for d, f in ok)
    say("  by origin: " + ", ".join(
        f"{k} {v}" for k, v in sorted(by.items())))

    say("== Exercise 16.2: what a check digit cannot see")
    iso = X.iso6346_check("ZXQU123456")
    say(f"  ZXQU123456 takes check digit {iso}; GS1 body "
        f"629104150021 takes {X.gs1_check('629104150021')}")
    pairs = [(a, b) for a in sorted(X.ISO_VALUE)
             for b in sorted(X.ISO_VALUE) if a < b
             and (X.ISO_VALUE[a] - X.ISO_VALUE[b]) % 11 == 0]
    say(f"  letter pairs ISO 6346 cannot tell apart: {len(pairs)}, "
          f"for example {pairs[0][0]}/{pairs[0][1]}, "
          f"{pairs[1][0]}/{pairs[1][1]}")

    say("== Exercise 16.3: a confidence gate in front of the record")
    for cm in (0.5, 0.7, 0.9, 0.99):
        t = L.tally(L.run(("format", "address", "record", "conf"), cm,
                          0.0, None, None, False))
        say(f"  conf >= {cm:.2f}: accepted {t[1]}, wrong {t[2]}, "
              f"held right {t[3]}")

    say("== Exercise 16.4: how big an audit sample")
    n = 1
    while V.upper_bound(0, n) > 0.005:
        n += 1
    say(f"  zero wrong, bound 0.5% at 95%: sample {n}")
    say(f"  1 wrong in 1,000: bound {V.upper_bound(1, 1000):.2%}; "
          f"2 in 1,000: {V.upper_bound(2, 1000):.2%}")
    t = L.tally(L.run())
    say(f"  the final policy accepted {t[1]} with {t[2]} wrong "
          f"(observed {t[2] / t[1]:.3%})")

    say("== Exercise 16.5: which policy fits a review budget")
    share = len(ds) / sum(1 for p in C.pages() if p.doc_page == 1)
    fm = C.MONTH_DOCS * share * sum(len(d.fields) for d in ds) / len(ds)
    for name, layers, adj in L.LADDER:
        t = L.tally(L.run(layers, 0.9, 0.0, None, None, adj))
        h = V.hours(fm * (t[0] - t[1]) / t[0], L.FIELD_SECONDS)
        w = fm * t[2] / t[0]
        say(f"  {name:<22} {h:>5,.0f} h  wrong accepted a month "
              f"{w:>6,.0f}  {'fits' if h <= BUDGET_HOURS else 'over'}")

    say("== Exercise 16.6: Harrow & Pike and Saltmarsh")
    for name, mix, key in (("Harrow & Pike", [.25, .70, .05, 0], "h"),
                           ("Saltmarsh", [.80, 0, .20, 0], "s")):
        cs = P.make_corpus(n_files=300, seed=161, mix=mix)
        d2 = X.extract_corpus(cs, key)
        rec = sor.build(d2)
        n_f = sum(len(d.fields) for d in d2)
        a = L.tally(L.run(L.LADDER[0][1], 0.9, 0.0, d2, rec, False))
        b = L.tally(L.run(L.LADDER[-1][1], 0.9, 0.0, d2, rec, True))
        say(f"  {name}: documents {len(d2)}, fields {n_f}; "
              f"schema only wrong {a[2]} held {a[0] - a[1]}; "
              f"final wrong {b[2]} held {b[0] - b[1]} "
              f"({(b[0] - b[1]) / b[0]:.1%})")


if __name__ == "__main__":
    main()
