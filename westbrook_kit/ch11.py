"""Chapter 11 lab: data contracts and schema evolution.

Run: python -m westbrook_kit.ch11
Sections: 1 Ridgeway's two payloads; 2 who reads the fields;
3 what the registry's compatibility modes accept; 4 an October day
through the gateway, four ways; 5 Ridgeway's test file against the
contract; 6 contract cards; 7 Q02's columns, validation and cells;
8 the first October messages. No model is called; every message,
reader and figure is synthetic (contracts.py, streams.py).
"""
import textwrap

from . import contracts as C
from . import feeds as F
from . import streams as S

hm = S.hm


def main():
    print("== 1. One Ridgeway estimate, version 1 and version 2")
    m = next(x for x in S.estimate_day() if x.carrier == C.RIDGEWAY)
    for v in (1, 2):
        print(f"v{v}:")
        for k, val in C.payload(m, v, phone=(v == 2)).items():
            print(f"  {k:<25} {val}")
    print(f"July parser on v2: eta {hm(C.minute(C.iso(m.eta, True), False))}"
          f" (true {hm(m.eta)}), appointment None")

    print("== 2. Who reads the appointment and the times")
    hit, by, orphans = C.census()
    for name, owner, how, _ in hit:
        print(f"  {name:<29} {owner or 'no owner':<15} {how}")
    print(f"readers {len(hit)}: known {by['known']}, consumer groups "
          f"{by['consumer groups']}, query logs {by['query log']}; "
          f"no owner {len(orphans)}")

    print("== 3. Compatibility modes on the canonical topic")
    print("change                        BACKWARD FORWARD FULL")
    for name, ok in C.compatibility_table():
        cells = "".join(f"{'accept' if o else 'reject':>9}" for o in ok)
        print(f"{name:<29}{cells}")

    print("== 4. 1 October through the gateway (12 Aug replayed)")
    rep = {n: C.scenario(mp, v) for n, mp, v in C.SCENARIOS}
    print(f"Ridgeway messages {sum(1 for _, p in C.october() if p)}; "
          f"Ridgeway tickets in the reference "
          f"{rep['A July gateway']['ridgeway_tickets']}")
    print("scenario                    held lost wrong-time eta-wrong "
          "missed")
    for n, r in rep.items():
        miss = "unknown" if r["missed"] is None else r["missed"]
        print(f"{n:<27}{r['held']:>5}{r['lost']:>5}{r['wrong_text']:>11}"
              f"{r['eta_wrong']:>10} {miss:>6}")
    print(f"A: no appointment on {rep['A July gateway']['no_appt']:,} "
          f"records; alerts skipped them")
    print(f"C: Ridgeway loads with no current estimate "
          f"{rep['C contract v1, fail closed']['no_estimate']}")
    print(f"D: driver_mobile dropped at the gateway "
          f"{rep['D contract v2 and parser']['dropped']:,} times")
    print(f"missed at Joliet (Ridgeway, Ch10 gate day): true "
          f"{C.gate_missed()}")

    print("== 5. Ridgeway's test file, 21 September, contract v2")
    smp = C.ridgeway_samples()
    bad, kinds, phones = C.sample_report(smp, C.ridgeway_contract("2"))
    print(f"payloads {len(smp)}; failing {bad}; with driver_mobile "
          f"{phones} (dropped)")
    for k, n in sorted(kinds.items()):
        print(f"  {k:<40} {n:>3}")

    print("== 6. Contract cards")
    for stage in ("8 September", "30 September"):
        cs = C.contract_cards(stage)
        print(f"{stage}: {sum(len(c.gaps()) for c in cs)} gap(s)")
        for c in cs:
            print(f"  {c.feed}; owner {c.owner}")
            for line in textwrap.wrap("gaps: " + (", ".join(c.gaps())
                                                  or "none"), 62):
                print("      " + line)
    edi = F.cards("10 July")[3]
    print(f"Ch9 card '{edi.feed}': gaps then {', '.join(edi.gaps())}")
    edi.promises["schema"] = True
    print(f"  with contract v2 in force: {', '.join(edi.gaps()) or 'none'}")

    print("== 7. Q02: carrier_eta contract and validation")
    print("columns: " + ", ".join(C.Q02_COLUMNS))
    M = S.estimate_day()
    act = C.actual_arrivals(M)
    print("estimate 2 h before arrival against the gate crossing")
    print("carrier            loads  median  within 30  offered")
    val = C.validate(M, act)
    for c, (n, med, share) in val.items():
        print(f"{c:<18}{n:>6}{med:>8}{share:>10.1%}  "
              f"{'yes' if C.offer(val)[c] else 'no'}")
    bad = C.validate(C.replay("renamed")[0], act)[C.RIDGEWAY]
    print(f"Ridgeway read the quick-fix way: median {bad[1]}, within 30 "
          f"{bad[2]:.1%}")
    q = sum(C.Q02_CELLS.values())
    print(f"Q02 contacts: Pellham {C.Q02_CELLS['Pellham Foods']}, "
          f"Halvorsen {C.Q02_CELLS['Halvorsen Home']}")
    print(f"ready cells {C.READY_CELLS} -> {C.READY_CELLS + 2}; sampled "
          f"contacts {C.READY_CONTACTS} -> {C.READY_CONTACTS + q} of "
          f"{C.SAMPLED}")

    print("== 8. Thursday 1 October, the first Ridgeway messages")
    for recv, load, verdict, sent_eta, eta, appt, extra in \
            C.first_messages():
        drop = f"; dropped {', '.join(extra)}" if extra else ""
        print(f"{hm(recv)} {load} {verdict}: eta {sent_eta} read "
              f"{hm(eta)} CDT")
        print(f"      appointment {hm(appt)} CDT{drop}")


if __name__ == "__main__":
    main()
