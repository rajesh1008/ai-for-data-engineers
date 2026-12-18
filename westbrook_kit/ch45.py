"""Chapter 45 lab: regulation for AI-era data engineering. The
register read for the law each line answers to, a map of sixteen
obligations, the credits the assistant proposed and the controls in
force when it did, retention reconciled table by table, the AI Act's
calendar after the AI Omnibus, the kit's uses screened against Annex
III, the test set compared with the traffic, and the obligation policy
gate and register.

Run: python -m westbrook_kit.ch45
Sections: 1 the register and the law; 2 sixteen obligations; 3 credits
and changes by quarter; 4 what was in force when each credit was
proposed; 5 retention, table by table; 6 the AI Act's calendar; 7 the
kit's uses against Annex III; 8 the test set and the traffic; 9 the
policy gate and the register.
Nothing is called and nothing here is legal advice. Whether a law
applies is the case's assumption. Assumptions: configs/ch45.yaml.
"""

import textwrap

from . import gates37 as P
from . import regulation45 as Z


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the register and the law")
    k = Z.register_kinds()
    print(f"register lines: {k['lines']}")
    for kind, n in k["kinds"].most_common():
        print(f"  {kind:<32} {n:>3}")
    print(f"lines naming the person who decided: {k['named']}")
    print(f"lines naming a law, an article or a rule: {k['law']}")
    lm = Z.line_obligations()
    used = sum(o != "internal" for _, o in lm)
    print(f"lines that are evidence for an obligation: {used}")
    print(f"lines that are the team's own business: {len(lm) - used}")


def s2():
    rule("2. sixteen obligations")
    print("id  regime              applies  owner")
    for o in Z.OBLIGATIONS:
        ev = "evidence" if o.evidence else "GAP"
        print(
            f"{o.oid}  {o.regime:<19} {o.applies:<7}  "
            f"{o.owner:<26} {ev}"
        )
    m = Z.obligation_map()
    a = m["applies"]
    print(
        f"applies: yes {a['yes']}, if {a['if']}, no {a['no']}; "
        f"gaps {len(m['gaps'])}: {', '.join(m['gaps'])}"
    )


def s3():
    rule("3. credits the assistant proposed, and changes by quarter")
    cr = Z.credit_runs()
    print(f"runs with a credit in the proposal: {len(cr)} of 600")
    for r in cr:
        print(
            f"  run {r['n']:>3}  {r['day']} {r['at']}  stratum "
            f"{r['stratum']}  {r['decision']}, {r['review']}"
        )
    roles, who = Z.may_credit()
    print(f"role that may issue a credit: {', '.join(roles)}")
    print(f"who approves one: {' or '.join(who)}")
    q = Z.changes_by_quarter()
    s = ", ".join(f"{k} {v}" for k, v in q.items())
    print(f"changes to the credit path on the register: {s}")


def s4():
    rule("4. what was in force when each credit was proposed")
    for r in Z.credit_runs():
        e = Z.evidence_record(r)
        print(f"run {e['run']} on {e['day']} at {e['at']}:")
        for what, hit in e["in_force"].items():
            v = f"{hit[1]} (line {hit[0]})" if hit else "none yet"
            print(f"  {what:<20} {v}")
        print(
            f"  re-run possible until {e['rerun_until']}; "
            f"evidence kept until {e['keep_until']}"
        )


def s5():
    rule("5. retention, table by table (months)")
    print("table                          floor  ceiling  conflict")
    for r in Z.retention():
        c = "-" if r["ceiling"] is None else r["ceiling"]
        x = "SPLIT" if r["conflict"] else "ok"
        print(f"{r['table']:<30} {r['floor']:>5}  {c:>7}  {x}")
    n = sum(r["conflict"] for r in Z.retention())
    out(f"conflicts: {n}; each resolved by: {Z.SPLIT}")


def s6():
    rule("6. the AI Act's calendar after the AI Omnibus")
    print(f"read on {Z.WRITTEN}; story on {Z.REVIEW_ON}")
    print("date        then     story    applies from")
    for c in Z.calendar():
        print(
            f"{c['date']}  {c['written']:<7}  {c['story']:<7}  "
            f"{c['what']}"
        )


def s7():
    rule("7. the kit's uses against Annex III")
    sc = Z.annex3_screen()
    for use, purpose, area, cond in Z.USES:
        a = f"area {area}" if area else "none"
        print(f"{use:<24} Annex III: {a}")
        out(f"  purpose: {purpose}" + (f"; {cond}" if cond else ""))
    print(
        f"uses {sc['uses']}; touching an Annex III area: "
        f"{len(sc['annex3'])}; Article 50 if EU users: "
        f"{len(sc['art50'])}"
    )


def s8():
    rule("8. Article 10(3): the test set and the traffic")
    rp = Z.representativeness()
    print("stratum     test  share  shadow  share  gap")
    for s, a, pa, b, pb, g in rp["rows"]:
        print(
            f"{s:<10} {a:>4}  {pa:5.1%}  {b:>6}  {pb:5.1%}  "
            f"{g * 100:+.1f}"
        )
    w = rp["worst"]
    print(
        f"test {rp['n_test']} tasks, shadow {rp['n_live']} runs; "
        f"widest gap {w[0]} {w[5] * 100:+.1f} points"
    )
    f = abs(w[5]) > Z.GAP_SHARE
    print(
        f"finding at {Z.GAP_SHARE:.0%}: {'yes' if f else 'none'}; "
        "the shadow traffic is one desk in one country"
    )


def s9():
    rule("9. the obligation policy gate and the register")
    es = Z.register45()
    print(f"obligation map digest {Z.map_digest()}")
    print(f"retention schedule digest {Z.schedule_digest()}")
    print(f"obligation policy digest {Z.policy45_digest()}")
    for name, ok, note in Z.policy45_rows(Z.POLICY45, es):
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {note}")
    print("register lines 42 to 45:")
    for i, e in enumerate(es[41:], 42):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        s()


if __name__ == "__main__":
    main()
