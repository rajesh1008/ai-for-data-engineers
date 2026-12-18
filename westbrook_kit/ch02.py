"""Chapter 2 lab: build Westbrook's value map from its own records.

Run: python -m westbrook_kit.ch02
Sections: 1 keying, 2 credits, 3 decisions, 4 migration, 5 the agent, 6 break-even, 7 the two maps.
"""
from . import money as m
from . import value_map as v


def main():
    rows, hours, cost = v.keying_baseline()
    print("== 1. Keying hours by document type (per year)")
    for r in rows:
        print(f"{r['doc_type']:<20} {r['per_month']:>7,}/month  {r['minutes']:.2f} min  {r['hours_year']:>6,} h  ${r['cost_year']:>8,}")
    print(f"total {hours:,} h (capacity {v.capacity_hours():,} h), ${cost:,} a year")
    per, overall, fields, wrong = v.rekey_error_rates()
    print(f"rekey audit: {wrong} of {fields:,} fields wrong ({overall:.2%}); highest {max(per, key=per.get)} {max(per.values()):.2%}")
    k_h, k_gross, k_run, k_net = v.keying_value()
    print(f"validated extraction removes {k_h:,} h (${k_gross:,}); model calls ${k_run:,}; net ${k_net:,}")

    print("== 2. Service-level credits, April 2025 to March 2026")
    raw, total = v.credits_by_cause(apportioned=False)
    app, _ = v.credits_by_cause(apportioned=True)
    print(f"all credits ${total:,}")
    print(f"as recorded:   keying ${raw['keying']:,}  stale ${raw['stale']:,}  not data ${raw['none']:,}")
    print(f"after review:  keying ${app['keying']:,}  stale ${app['stale']:,}  not data ${app['none']:,}")
    cv = v.credits_value()
    print(f"prevented (60% keying, 80% stale): keying ${cv['keying']:,}  stale ${cv['stale']:,}")

    print("== 3. Decisions taken on wrong figures, last twelve months")
    dv, counted, unq = v.decisions_value()
    for i in counted:
        print(f"counted   {i.incident_id} ${i.cost:>9,.0f}  ({i.estimated_by}; {i.evidence})")
    for i in unq:
        print(f"listed    {i.incident_id}  not quantified: {i.decision_taken}")
    print(f"counted total ${dv:,}")

    print("== 4. Migration")
    change, licence = v.migration_value()
    print(f"change cost saved ${change:,} a year from 2027-Q2; licence ${licence:,} a year from 2028-Q1")

    print("== 5. The agent that cannot start")
    ready, rows5, blockers = v.agent_readiness()
    print(f"tables ready {len(ready)} of {len(rows5)}: {', '.join(ready)}")
    print(f"blockers {len(blockers)}: " + "; ".join(f"{t} ({x})" for t, x in blockers[:4]) + " ...")
    print(f"vendor deflection value ${v.agent_value(0.90):,} (90%, vendor claim); counted $0 until the gates pass")

    print("== 6. Break-even confidence by field")
    for f, review, wrong, p in v.thresholds():
        print(f"{f:<22} review ${review:.3f}  wrong ${wrong:>6.0f}  act automatically only above p = {p:.4f}")

    print("== 7. The vendor's map and the second map")
    vt = 0
    for name, how, amt in m.VENDOR_LINES:
        vt += amt
        print(f"vendor   {name:<30} ${amt:>12,.0f}  ({how})")
    print(f"vendor total ${vt:,.0f}")
    lines = v.value_map()
    for ln in lines:
        print(f"{ln.grade}  {ln.arc:<10} {ln.line:<52} ${ln.amount:>10,.0f}  from {ln.starts}")
    g = v.totals_by_grade(lines)
    print("by grade: " + ", ".join(f"{k} ${g[k]:,.0f}" for k in sorted(g)))
    print(f"business case (A+B, full run rate) ${g.get('A', 0) + g.get('B', 0):,.0f}; "
          f"year one (lines starting by 2026-Q4) ${sum(l.amount for l in lines if l.grade in 'AB' and l.starts <= '2026-Q4'):,.0f}")


if __name__ == "__main__":
    main()
