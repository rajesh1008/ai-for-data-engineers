"""Chapter 8 worked exercises. Run: python -m westbrook_kit.ch08_exercises

8.1 point the model at the lake; 8.2 federate everything; 8.3 the
2.4-billion-row question; 8.4 Harrow & Pike: fresh by commit, stale by
content; 8.5 Saltmarsh Freight's smallest architecture that passes.
No model is called; every input is a synthetic fixture in stores.py.
"""
from . import stores as S
from .ch08 import SHORT


def plan_line(label, cells):
    r, n, k = S.summary(cells)
    return f"{label}: {r} of {n} cells ready, {k} contacts"


def main():
    print("== Exercise 8.1: point the model at the lake (19 June)")
    lake = S.evaluate(S.AS_OF, "lake")
    print(plan_line("lake plan", lake))
    props = S.failing_props(lake)
    for p in ("entitlement", "freshness", "lineage", "contract"):
        print(f"  cells blocked on {p}: {props[p]} of {len(lake)}")
    print(f"  tables the agent needs that have no lake copy: "
          f"{', '.join(sorted(S.not_in_lake()))}")
    c = next(x for x in lake if (x.qid, x.customer)
             == ("Q08", "Pellham Foods"))
    for ch in c.choices:
        print(f"  Q08 Pellham, {ch.table} from the lake: "
              f"{', '.join(SHORT.get(p, p) for p in ch.fails)}")

    print("== Exercise 8.2: federate everything (19 June)")
    fed = S.evaluate(S.AS_OF, "federation")
    filt = S.evaluate(S.AS_OF, "federation", True)
    print(plan_line("one service account per source", fed))
    print(plan_line("with row filters in the engine", filt))
    fp = S.failing_props(filt)
    print(f"  with filters, cells blocked on freshness: "
          f"{fp.get('freshness', 0)}; on contract: {fp['contract']}")
    cust = S.choose("customer_accounts", "Q04", 2, S.AS_OF,
                    "federation", True)
    print(f"  freshest copy of customer_accounts: {cust.store}, "
          f"fails {', '.join(cust.fails)}")
    best = S.choose("customer_accounts", "Q04", 2, S.AS_OF)
    print(f"  serving plan reads it from {best.store}: "
          f"{', '.join(best.fails) or 'serves'}")

    print("== Exercise 8.3: the 2.4-billion-row question (Q15)")
    year = S.q15_answers_per_year()
    for opt, rows, usd in S.q15_costs():
        ok = "within" if usd <= S.COST_BUDGET else "over"
        print(f"  {opt:<34} ${usd:.4f} an answer ({ok} budget); "
              f"${usd * year:,.2f} a year")
    print(f"  Q15 answers a year at the sampled share: {year:,}")
    print(f"  monthly refresh of the aggregate (12 months, full scan): "
          f"${S.q15_costs()[0][2]:.4f} a month")

    print("== Exercise 8.4: Harrow & Pike, fresh by commit, stale by "
          "content")
    hf = S.harrow_freshness()
    for name, by_commit, by_content, op in hf:
        print(f"  {name:<19} commit check {'fresh' if by_commit else 'STALE':<5} "
              f"content check {'fresh' if by_content else 'STALE':<5} "
              f"last operation {op}")
    print(f"  fresh by commit {sum(x[1] for x in hf)} of 4; fresh by "
          f"content {sum(x[2] for x in hf)} of 4")

    print("== Exercise 8.5: Saltmarsh Freight")
    for q, store, f in S.saltmarsh_plan():
        print(f"  {q:<17} {store:<44} {', '.join(f) or 'passes'}")
    for q, store in S.saltmarsh_choice().items():
        print(f"  choose for '{q}': {store}")


if __name__ == "__main__":
    main()
