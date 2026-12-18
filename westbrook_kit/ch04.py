"""Chapter 4 lab: Brightline's phase-two list, tested on twenty of Westbrook's own items each.

Run: python -m westbrook_kit.ch04
Sections: 1 the five claims against Westbrook's twenty, 2 carrier contracts, 3 nightly run logs,
4 dock photographs, 5 analytics query logs, 6 invoice-dispute emails, 7 the Scoreboard baseline.
Every "model" answer comes from a deterministic stand-in in phase2.py, not from a real model.
"""
from . import phase2 as P


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def main():
    results = P.run_all()
    print("== 1. The five claims against Westbrook's twenty (stand-in, Brightline's configuration)")
    print(f"{'input':<24}{'claim (other customer)':>24}{'answers':>9}{'right':>7}{'wrong':>7}{'invented':>10}{'missed':>8}{'right %':>9}")
    for name, ans in results.items():
        t = P.tally(ans)
        _, claim, who = P.BRIGHTLINE_CLAIMS[name]
        print(f"{name:<24}{str(claim) + '% (' + who.split()[-1] + ')':>24}{t['n']:>9}{t['right']:>7}{t['wrong']:>7}{t['invented']:>10}{t['missed']:>8}{pct(t['right'], t['n']):>9}")
    allans = [a for v in results.values() for a in v]
    t = P.tally(allans)
    print(f"{'all five':<24}{'':>24}{t['n']:>9}{t['right']:>7}{t['wrong']:>7}{t['invented']:>10}{t['missed']:>8}{pct(t['right'], t['n']):>9}")

    print("== 2. Carrier contracts: three configurations of the same reader (20 questions, 4 contracts)")
    for name, cfg in P.CONTRACT_CONFIGS.items():
        t = P.tally(P.run_contracts(cfg))
        print(f"{name:<46} right {t['right']:>2}  wrong {t['wrong']}  invented {t['invented']}  | accepted {t['accepted']:>2} (wrong {t['accepted_wrong']})  to a person {t['routed']:>2}")
    for a in P.run_contracts(P.CONTRACT_CONFIGS["A Brightline demo: MSA only, required fields"]):
        if a.verdict != P.RIGHT:
            print(f"   A: {a.item:<21} {a.field:<28} read {a.value!s:<5} truth {a.truth!s:<5} {a.verdict:<9} -> {a.route}")

    print("== 3. Nightly run logs: 20 failed runs, stand-in summariser (last 200 lines) against Westbrook's checks")
    logs = P.run_logs()
    t = P.tally(logs)
    print(f"summariser right {t['right']} of {t['n']}; checks disagree and route {t['routed']}; accepted wrong {t['accepted_wrong']}")
    for a in logs:
        if a.verdict != P.RIGHT:
            print(f"   {a.item} {a.note:<58} summary: {a.value}")
    s, n = P.deterministic_log_share()
    print(f"signatures + scheduler exit codes + upstream status alone: {s} of {n} causes right")

    print("== 4. Dock photographs: 20 photos, pallet count and visible damage (40 answers)")
    for label, flag in (("blind (no expected count)", False), ("expected count in the prompt", True)):
        ans = P.run_photos(flag)
        t = P.tally(ans)
        short = [a for a in ans if a.field == "pallets" and a.truth != int(a.note.split("WMS ")[1])]
        caught = sum(1 for a in short if a.route != "accepted")
        print(f"{label:<30} right {t['right']:>2}/40 ({pct(t['right'], 40)})  to a person {t['routed']:>2}  accepted wrong {t['accepted_wrong']}  short loads caught {caught} of {len(short)}")

    print("== 5. Analytics query logs: 20 questions answered by adapting the nearest logged query")
    for th in (0.0, 0.30):
        ans = P.run_query_log(th)
        t = P.tally(ans)
        print(f"similarity floor {th:.2f}: right {t['right']:>2}  wrong {t['wrong']:>2}  invented {t['invented']}  declined {sum(1 for a in ans if 'declined' in a.note)}  | accepted wrong {t['accepted_wrong']}  to a person {t['routed']}")
    for a in P.run_query_log(0.0):
        flag = "" if a.route == "accepted" else f" -> {a.route}"
        print(f"   {a.item} {a.verdict:<8} {a.note}{flag}")
    db = P.build_warehouse()
    for qid in ("Q01", "Q11", "Q13"):
        _, question, gold = next(x for x in P.QUESTIONS if x[0] == qid)
        q, _s = P.nearest(question)
        got = P.run_sql(db, P.adapt(q.sql, question))
        print(f"   worked {qid} via {q.log_id}: answer key {P.run_sql(db, gold)}  reused query {got}")

    print("== 6. Invoice-dispute emails: 20 emails, four fields each")
    em = P.run_emails()
    for f in ("category", "invoice", "amount", "customer right"):
        t = P.tally([a for a in em if a.field == f])
        print(f"{f:<15} right {t['right']:>2}  wrong {t['wrong']:>2}  invented {t['invented']}  accepted wrong {t['accepted_wrong']}  to a person {t['routed']}")
    for a in em:
        if a.note:
            print(f"   {a.item}: {a.note} (verdict field routed to {a.route})")

    print("== 7. Scoreboard baseline, written down on 24 April 2026 (stand-in; replace with a real-model run)")
    for name, ans in results.items():
        t = P.tally(ans)
        print(f"{name:<24} answers {t['n']:>3}  accepted {t['accepted']:>3}  accepted wrong {t['accepted_wrong']}  to a person {t['routed']:>3} ({pct(t['routed'], t['n'])})")
    for k, (a, b) in P.deterministic_share().items():
        print(f"deterministic, no model: {k:<26} {a} of {b}")


if __name__ == "__main__":
    main()
