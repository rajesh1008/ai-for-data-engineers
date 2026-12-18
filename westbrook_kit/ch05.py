"""Chapter 5 lab: the Claim-Status Ledger and the board-pack check.

Run: python -m westbrook_kit.ch05
Sections: 1 how the 90% travelled, 2 one week and eight true numbers, 3 the ledger, 4 slide 14 as
drafted through the board-pack check, 5 slide 14 as restated, 6 the ledger by status.
No model is called. The week of PODs is a synthetic record of outcomes (ledger.py).
"""
from collections import Counter

from . import ledger as G

AS_OF = "2026-05-08"


def main():
    print("== 1. How the number travelled (four documents, newest last)")
    for doc, when, who, said in G.TRACE:
        print(f"{when}  {doc}  [{who}]\n            {said}")

    week = G.build_week()
    print("== 2. One week, eight true numbers (PODs at Chicago South and Joliet, 20 to 24 April 2026)")
    for label, a, b in G.definitions(week):
        print(f"{label:<88} {a:>6,} / {b:>6,} = {100 * a / b:5.1f}%")

    L = G.build_ledger()
    print(f"== 3. The ledger on {AS_OF} (recorded status | status the evidence supports)")
    for c in L.values():
        sup = G.supported_status(c, AS_OF, L)
        flag = "" if sup == c.status else "  <- check"
        shown = c.text if len(c.text) <= 64 else c.text[:61] + "..."
        print(f"{c.cid} {c.kind:<11} {c.status:<30} | {sup:<30} {c.owner:<16} {shown}{flag}")

    for title, slide in (("4. Slide 14 as drafted on 28 April, through the board-pack check", G.ORIGINAL_SLIDE),
                         ("5. Slide 14 as restated on 8 May, through the board-pack check", G.restated_slide(L))):
        print(f"== {title}")
        passed = 0
        for cid, line in slide:
            fails = G.board_check(cid, line, L, AS_OF)
            passed += not fails
            shown = line if len(line) <= 70 else line[:67] + "..."
            print(f"{cid} {'PASS' if not fails else 'REFUSE'}  {shown}")
            for f in fails:
                print(f"           {f}")
        print(f"lines passed {passed} of {len(slide)}")

    print("== 6. The ledger by status")
    cnt = Counter(c.status if c.kind == "measurement" else c.kind for c in L.values())
    for k in G.STATUSES + ["forecast", "plan"]:
        if cnt[k]:
            print(f"{k:<31} {cnt[k]:>2}")


if __name__ == "__main__":
    main()
