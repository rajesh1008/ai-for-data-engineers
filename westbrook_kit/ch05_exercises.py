"""Chapter 5 worked exercises. Run: python -m westbrook_kit.ch05_exercises
No model is called; the week of PODs is a synthetic record of outcomes (ledger.py)."""
import copy

from . import ledger as G

AS_OF = "2026-05-08"


def ex1_sites():
    print("== Exercise 5.1: the same three definitions, site by site")
    week = G.build_week()
    for site in (None, "CHI11", "JOL"):
        defs = {lab[0]: (a, b) for lab, a, b in G.definitions(week, site)}
        name = "both sites" if site is None else G.SITES[site]
        row = "  ".join(f"{k} {100 * a / b:5.1f}% ({a:,}/{b:,})" for k, (a, b) in defs.items() if k in "ABE")
        print(f"{name:<14} {row}")
    rej = [r for r in week if r.rejected]
    for site in G.SITES:
        rs = [r for r in rej if r.site == site]
        print(f"{G.SITES[site]:<14} rejected before the reader {len(rs)}: illegible {sum(r.rejected == 'illegible' for r in rs)}, "
              f"not a POD {sum(r.rejected == 'not a POD' for r in rs)}")


def ex2_keying():
    print("== Exercise 5.2: 'keying effort down 40%', three ways")
    week = G.build_week()
    stp = sum(r.straight_through for r in week)
    pod_share = G.PODS_PER_MONTH / G.DOCS_PER_MONTH
    print(f"transformation office: 90.4% x PODs' share of documents {100 * pod_share:.1f}% = {90.4 * pod_share:.1f}% (rounded to 40%)")
    defs = {lab[0]: (a, b) for lab, a, b in G.definitions(week)}
    a, b = defs["G"]
    print(f"straight-through PODs / all documents that week: {a:,} / {b:,} = {100 * a / b:.1f}%")
    a, b = defs["H"]
    print(f"keying minutes no longer needed / all keying minutes: {a:,} / {b:,} = {100 * a / b:.1f}%")
    avg = G.KEYING_HOURS_A_YEAR * 60 / (G.DOCS_PER_MONTH * 12)
    print(f"a POD takes {G.POD_KEYING_MIN:.2f} min to key against {avg:.2f} min for the average document; {stp:,} PODs straight through")


def ex3_audit():
    print("== Exercise 5.3: how many audited fields does a claim need?")
    week = G.build_week()
    aud = G.audit_sample(week)
    for f in G.MODEL_FIELDS:
        n = len(aud)
        k = sum(not r.fields[f].right for r in aud)
        lo, hi = G.wilson(k, n)
        print(f"{f:<14} audited {n}  wrong {k}  error {100 * k / n:.2f}%  95% CI {100 * lo:.2f}% to {100 * hi:.2f}%")
    both = [r.fields[f] for r in aud for f in G.MODEL_FIELDS]
    k = sum(not x.right for x in both)
    lo, hi = G.wilson(k, len(both))
    print(f"{'both':<14} audited {len(both)}  wrong {k}  error {100 * k / len(both):.2f}%  95% CI {100 * lo:.2f}% to {100 * hi:.2f}%")
    target = 1 - 0.9991          # Chapter 2 break-even for acting automatically on pod_delivery_date
    need = G.audit_needed(target)
    print(f"break-even error for delivery dates (Chapter 2): {100 * target:.2f}%; error-free audited dates needed: {need:,}")
    for share, per_week in (("10%", 226), ("25%", 565), ("50%", 1130)):
        print(f"  auditing {share:>3} of straight-through PODs: {per_week:>5,} dates a week -> {-(-need // per_week):>2} weeks with no error found")
    print(f"zero errors in 226 audited dates bounds the error below {100 * G.zero_error_upper(226):.2f}% (one-sided 95%)")


def ex4_moves():
    print("== Exercise 5.4: legal and illegal moves, and a demotion")
    L = G.build_ledger()
    tries = [("C06", G.PROD, "Brightline case study", "Aidan Dunleavy"),
             ("C11", G.TESTED, "Brightline results sheet", "Luc Moreau"),
             ("C11", G.TESTED, "", "Aidan Dunleavy"),
             ("C12", G.WITHDRAWN, "phase-three outline withdrawn by Brightline", "Ray Marchant"),
             ("C11", G.TESTED, "Westbrook to re-run the twenty", "Aidan Dunleavy")]
    for cid, new, event, by in tries:
        c = copy.deepcopy(L[cid])
        try:
            G.move(c, new, event, by, AS_OF)
            print(f"{cid} {L[cid].status} -> {new}: recorded ({event}; {by})")
            if new != G.WITHDRAWN:
                L3 = dict(L, **{cid: c})
                print(f"           evidence still supports '{G.supported_status(c, AS_OF, L3)}'; board check: "
                      + "; ".join(G.board_check(cid, c.text, L3, AS_OF)[:1]))
        except ValueError as e:
            print(f"{cid} {L[cid].status} -> {new}: refused ({e})")
    c14 = copy.deepcopy(L["C14"])
    c14.evidence[0].monitor_last_check = "2026-04-29"
    L2 = dict(L, C14=c14)
    print(f"C14 with the nightly re-read monitor last run 29 April: supports '{G.supported_status(c14, AS_OF, L2)}'")
    for f in G.board_check("C14", c14.text, L2, AS_OF):
        print(f"           {f}")


def ex5_rewrites():
    print("== Exercise 5.5: four rewrites of the headline, through the check")
    L = G.build_ledger()
    rewrites = ["Document AI: 90.4% straight-through",
                "Proofs of delivery at Chicago South and Joliet: 90.4% straight-through in the week to 24 April",
                "Proofs of delivery at Chicago South and Joliet: 86.8% of scanned PODs needed no person in the week to 24 April",
                L["C14"].text]
    for i, line in enumerate(rewrites, 1):
        fails = G.board_check("C14", line, L, AS_OF)
        print(f"rewrite {i}: {'PASS' if not fails else 'REFUSE'}" + ("" if not fails else "  " + "; ".join(f.split(" ", 1)[0] for f in fails)))
        for f in fails:
            print(f"           {f}")


def main():
    ex1_sites(); ex2_keying(); ex3_audit(); ex4_moves(); ex5_rewrites()


if __name__ == "__main__":
    main()
