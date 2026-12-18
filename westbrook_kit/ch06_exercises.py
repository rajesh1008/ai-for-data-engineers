"""Chapter 6 worked exercises. Run: python -m westbrook_kit.ch06_exercises
No model is called; the April deliveries are a synthetic record with planted counts (register.py)."""
import copy

from . import register as R


def _defn(reg, did):
    return next(d for t in reg.values() for d in t.definitions if d.did == did)


def ex1_two_by_two():
    print("== Exercise 6.1: the scorecard against the contract, delivery by delivery")
    w, reg = R.build_april(), R.build_register()
    for c, contract in (("Pellham Foods", "OT-P"), ("Halvorsen Home", "OT-H")):
        k, sc = _defn(reg, contract), _defn(reg, "OT-SC")
        rs = [d for d in w if d.customer == c]
        both = sum(R.on_time(d, k.date_field) and R.on_time(d, sc.date_field) for d in rs)
        k_only = sum(R.on_time(d, k.date_field) and not R.on_time(d, sc.date_field) for d in rs)
        sc_only = sum(not R.on_time(d, k.date_field) and R.on_time(d, sc.date_field) for d in rs)
        neither = len(rs) - both - k_only - sc_only
        cc = sum(d.customer_caused for d in rs)
        print(f"{c:<15} on time on both {both:,}; contract only {k_only}; scorecard only {sc_only}; neither {neither} "
              f"(of which customer-caused {cc})")


def ex2_credits():
    print("== Exercise 6.2: what each definition would cost in April")
    w, reg = R.build_april(), R.build_register()
    for c, ids in (("Pellham Foods", ("OT-SC", "OT-P", "OT-PSP")), ("Halvorsen Home", ("OT-SC", "OT-H"))):
        for did in ids:
            a, b = R.figure(w, c, _defn(reg, did))
            pts, share, usd = R.credit(c, 100 * a / b)
            print(f"{c:<15} {did:<6} {100 * a / b:5.1f}%  points below {pts}  credit {share:.1f}% of "
                  f"${R.SERVICE_LEVEL[c]['invoice']:,} = ${usd:,}")
    a, b = R.figure(w, "Pellham Foods", _defn(reg, "OT-PSP"))
    need = -(-int(R.SERVICE_LEVEL["Pellham Foods"]["level"] * b) // 100)
    print(f"Pellham's programme: {need:,} of {b:,} on time by receipt to reach 92.0%; April had {a:,}, {need - a} short")
    rs = [d for d in w if d.customer == "Pellham Foods" and R.on_time(d, "pod_signed") and not R.on_time(d, "receipt_posted")]
    print(f"Pellham deliveries on time by the POD but late by the receipt: {len(rs)}; "
          f"receipt posted before 08:00 the next day: {sum(int(d.receipt_posted[11:13]) < 8 for d in rs)}")


def ex3_freshness():
    print("== Exercise 6.3: when the Halvorsen figure stopped being usable")
    reg = R.build_register()
    a9 = next(a for a in R.artefacts() if a.aid == "A9")
    for t in ("2026-05-20 07:00", "2026-05-21 07:05", "2026-05-21 09:00", "2026-05-22 09:00"):
        x = copy.deepcopy(a9); x.as_of = t
        f = R.check(x, reg)
        print(f"as of {t}: {'PASS' if not f else 'REFUSE'}" + ("" if not f else "  " + f[0]))


def ex4_agent_answer():
    print("== Exercise 6.4: four versions of the shipment agent's answer")
    reg = R.build_register()
    for i, (did, text) in enumerate((("", "Your shipment WB-271884 was delivered on 7 April."),
                                     ("DEL-1", "Delivered 7 April 16:52 (TMS delivery event)."),
                                     ("DEL-2", "Delivered 7 April: signed proof of delivery, 14:20 (MSA Sch. 4 s2.1)."),
                                     ("DEL-4", "Received 8 April 06:10 in your receiving system.")), 1):
        a = R.Artefact(f"V{i}", text, "contract", [R.Use("delivered", did, "Pellham Foods")])
        f = R.check(a, reg)
        print(f"version {i}: {'PASS' if not f else 'REFUSE'}  {text}")
        for x in f:
            print(f"           {x}")


def ex5_readiness():
    print("== Exercise 6.5: which terms the shipment agent's first questions can rely on")
    reg = R.build_register()
    day = "2026-05-22"
    for term in ("delivered", "on time", "shipment", "exception"):
        t = reg[term]
        for c in R.CUSTOMERS:
            live = [d for d in t.definitions if R.active(d, day) and d.scope in ("all", c)]
            contract = [d for d in live if d.purpose == "contract" and d.scope == c]
            units = sorted({d.unit for d in live})
            why = []
            if t.steward not in R.WESTBROOK_PEOPLE:
                why.append("no steward")
            if term in ("delivered", "on time") and len(contract) != 1:
                why.append("no single contract definition")
            if len(units) > 1:
                why.append(f"{len(units)} units ({', '.join(units)})")
            for d in contract:
                f = R.check(R.Artefact("X", term, "contract", [R.Use(term, d.did, c)]), reg)
                why += [x.split(" ", 1)[0] + " " + d.system_of_record + " stale" for x in f if x.startswith("S6")]
            print(f"{term:<10} {c:<15} {'ready' if not why else 'not ready: ' + '; '.join(why)}")


def main():
    ex1_two_by_two(); ex2_credits(); ex3_freshness(); ex4_agent_answer(); ex5_readiness()


if __name__ == "__main__":
    main()
