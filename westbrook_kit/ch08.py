"""Chapter 8 lab: where the agent's tables live, and which copy serves.

Run: python -m westbrook_kit.ch08
Sections: 1 the stores; 2 every copy of every table, with its
properties on 19 June; 3 the 10 June replay; 4 the serving plan on 11
and 19 June; 5 three plans compared; 6 cost and quota arithmetic.
No model is called. Stores, copies, lags and the 10 June answers are
synthetic fixtures (stores.py); the evaluation is real code built on
the Chapter 7 register (readiness.py) and question bank.
"""
import textwrap

from . import stores as S


SHORT = {"content freshness check": "content check",
         "validated source": "validated"}


def yn(b):
    return "yes" if b else "no"


def short(props):
    return ", ".join(SHORT.get(p, p) for p in props)


def main():
    print("== 1. The stores (kind, owner, how data arrives)")
    for s in S.STORES.values():
        print(f"{s.name:<17} {s.kind:<12} {s.owner:<16} {s.refresh}")

    print(f"== 2. Every copy, as of {S.AS_OF}")
    print(f"{'table':<27} {'store':<16} {'lag':>5} {'entitled':<11} "
          "lin con chk access")
    for c in S.copies():
        st = S.state(c, S.AS_OF)
        note = f"  available {c.available}" if c.available else ""
        print(f"{c.table:<27} {c.store:<16} {st.lag_min:>5} "
              f"{st.entitlement:<11} {yn(st.lineage):<3} "
              f"{yn(st.contract):<3} {yn(st.fresh_check):<3} "
              f"{c.access}{note}")

    print("== 3. The 10 June replay: 12 answers to Q01 for Halvorsen Home")
    for copy in ("Lakehouse", "EDW", "TMS replica"):
        rows = S.replay(copy)
        ages = sorted(r[3] for r in rows)
        print(f"read from {copy:<12}: stale {sum(r[4] for r in rows)} "
              f"of {len(rows)}; median age {(ages[5] + ages[6]) // 2} "
              f"min; oldest {ages[-1]} min")
    for at, load, ct, age, stale in S.replay():
        if stale:
            print(f"  {at} {load} answered from content of {ct} "
                  f"({age // 60} h {age % 60:02d} min old)")

    for day in ("2026-06-11 09:00", S.AS_OF):
        cells = S.evaluate(day)
        r, n, k = S.summary(cells)
        print(f"== 4. Serving plan as of {day}: {r} of {n} cells ready, "
              f"{k} of 400 sampled contacts")
        for c in cells:
            print(f"{c.qid} {c.customer.split()[0]:<9} {c.contacts:>2} "
                  f"{c.status}")
            for ch in c.choices:
                f = short(ch.fails) if ch.fails else "serves"
                print(f"           {ch.table:<27} {ch.store:<16} {f}")
            for b in c.meaning:
                print(f"           meaning: {b.why}")

    print(f"== 5. Three plans compared, as of {S.AS_OF}")
    for label, plan, filt in (("serving plan", "serving", False),
                              ("point the model at the lake", "lake",
                               False),
                              ("federate everything", "federation", False),
                              ("federate, with engine row filters",
                               "federation", True)):
        cells = S.evaluate(S.AS_OF, plan, filt)
        r, n, k = S.summary(cells)
        props = ", ".join(f"{SHORT.get(p, p)} {v}" for p, v in
                          S.failing_props(cells).items())
        print(f"{label:<34} {r:>2} of {n} cells, {k:>3} contacts")
        for line in textwrap.wrap("cells blocked by: " + props, 72):
            print("    " + line)

    print("== 6. Cost and quota arithmetic")
    for opt, rows, usd in S.q15_costs():
        print(f"Q15 {opt:<34} {rows:>13,} rows  ${usd:.4f} an answer")
    for k, v in S.eta_calls().items():
        print(f"ETA calls a day, {k:<38} {v:>9,}")


if __name__ == "__main__":
    main()
