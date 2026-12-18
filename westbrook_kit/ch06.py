"""Chapter 6 lab: one delivery and three dates, the source register, and the definitions checker.

Run: python -m westbrook_kit.ch06
Sections: 1 one delivery, three dates; 2 April on time under every definition; 3 the register;
4 conflicts; 5 the checker on nine artefacts; 6 the register in numbers.
No model is called. The April deliveries are a synthetic record with planted counts (register.py).
"""
from collections import Counter

from . import register as R

AS_OF = "2026-05-22"


def main():
    o = R.OPENING
    print(f"== 1. One delivery, three dates ({o['shipment_id']}, {o['customer']}, requested {o['requested']})")
    for label, k in (("gate arrival (yard log)", "gate_in"), ("POD signed by the receiver", "pod_signed"),
                     ("TMS 'delivered' event", "tms_event"), ("customer receipt posted", "receipt_posted")):
        print(f"{label:<28} {o[k]}  {'on time' if o[k][:10] <= o['requested'] else 'LATE'}")

    w = R.build_april()
    reg = R.build_register()
    print("== 2. April 2026 on time, every definition in the register")
    for c in R.CUSTOMERS:
        for d in reg["on time"].definitions:
            if d.scope not in ("all", c):
                continue
            a, b = R.figure(w, c, d)
            pct = 100 * a / b
            pts, share, usd = R.credit(c, pct)
            lvl = R.SERVICE_LEVEL[c]["level"]
            tag = f"below {lvl:.1f}%: credit {share:.1f}% = ${usd:,}" if pct < lvl else f"at or above {lvl:.1f}%"
            print(f"{c:<15} {d.did:<6} {d.status:<10} {a:>5,} / {b:>5,} = {pct:5.1f}%  {tag}")

    print(f"== 3. The register on {AS_OF} (term | steward | definitions: in force / announced / superseded)")
    for t in reg.values():
        st = Counter(d.status for d in t.definitions)
        print(f"{t.term:<21} {t.steward or '(none)':<16} {st['in force']} / {st['announced']} / {st['superseded']}")
        for d in t.definitions:
            print(f"    {d.did:<6} {d.status:<10} {d.scope:<15} {d.owner or '(no owner)':<16} {d.written_in}")

    cs = R.conflicts(reg, w, AS_OF)
    print(f"== 4. Conflicts ({len(cs)})")
    for term, a, b, why in cs:
        print(f"{term:<12} {a:<6} x {b:<6} {why}")

    print("== 5. The definitions checker (rules S1 to S6) on nine artefacts")
    passed = 0
    for art in R.artefacts():
        f = R.check(art, reg)
        passed += not f
        print(f"{art.aid} {'PASS' if not f else 'REFUSE'}  {art.name}")
        for x in f:
            print(f"           {x}")
    print(f"artefacts passed {passed} of {len(R.artefacts())}")

    print("== 6. The register in numbers")
    defs = [d for t in reg.values() for d in t.definitions]
    print(f"terms {len(reg)}; definitions {len(defs)}; in force {sum(d.status == 'in force' for d in defs)}; "
          f"announced {sum(d.status == 'announced' for d in defs)}; superseded {sum(d.status == 'superseded' for d in defs)}")
    print(f"definitions with no named owner {sum(d.owner not in R.WESTBROOK_PEOPLE for d in defs)}; "
          f"terms with no steward {sum(t.steward not in R.WESTBROOK_PEOPLE for t in reg.values())}; "
          f"contract clauses cited {len({d.clause for d in defs if d.clause and not d.clause.startswith('(')})}")
    by = Counter(c[0] for c in cs)
    print("conflicts by term: " + ", ".join(f"{k} {v}" for k, v in by.items()))


if __name__ == "__main__":
    main()
