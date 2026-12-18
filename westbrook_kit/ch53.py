"""Chapter 53 lab: the same slice on four platforms. One definition of
Westbrook's on-time metric is run as SQL on the box for the reference
answer and rendered for Snowflake, Databricks, BigQuery and Postgres;
the renderings' arithmetic is read back and evaluated by each
platform's documented rule. The lab then shows where the definition
lives on each platform, runs one AI function task under four error
contracts, applies the same three schema changes, lists what each
build leaves only on the platform and extends the register.

Run: python -m westbrook_kit.ch53
Sections: 1 the slice; 2 the reference answer; 3 four renderings; 4
three answers from one definition; 5 where the definition lives; 6
the AI function on the same task; 7 the same schema change; 8 what
each build leaves behind; 9 the register. Nothing is called; no
platform is run. Assumptions: configs/ch53.yaml.
"""

import textwrap

from . import fixtures as F
from . import gates37 as P
from . import semantic23 as S
from . import slice53 as X


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pc(a, n, d=1):
    return f"{100 * a / n:.{d}f}%"


def s1():
    rule("1. the slice (verified: counts from the fixtures)")
    es = X.A.register52()
    out(
        f"deliveries in {X.MONTH}: {X.N}; origins {len(F.WAREHOUSES)}, "
        f"customers {len(F.CUSTOMERS)}, carriers {len(F.CARRIERS)}"
    )
    out(
        f"claim notes (Chapter 23): {S.N}; golden sample read by a "
        f"person: {S.GOLDEN}"
    )
    out(f"definition digest {X.def_digest()}")
    out(
        f"register at the start: {len(es)} lines, head "
        f"{es[-1]['chain']}"
    )


def s2():
    rule("2. the reference answer (verified: SQL run in SQLite)")
    res = X.reference()
    print("origin    on time  delivered    rate")
    for k, (a, n) in res.items():
        print(f"{k:<8} {a:>8} {n:>10} {pc(a, n):>7}")
    a, n = X.total(res)
    print(f"{'all':<8} {a:>8} {n:>10} {pc(a, n):>7}")
    out(f"reference digest {P.digest(sorted(res.items()))}")


def s3():
    rule("3. four renderings of one definition (verified as text; no")
    print("   platform ran them)")
    for p in X.PLATFORMS:
        lines = X.render(p)
        print(f"--- {p} ({len(lines)} lines, digest {P.digest(lines)})")
        for x in lines:
            print(x)
    out(
        f"lines shared by all four renderings: {X.shared_lines()}; "
        "every rendering is generated from the definition"
    )


def s4():
    rule("4. three answers from one definition (verified: arithmetic")
    print("   read back from each rendering, by each documented rule)")
    ref = X.total(X.reference())
    first, fixed = X.first_draft(), X.DEFINITION
    d1, d2 = X.disagreements(first), X.disagreements(fixed)
    print("platform    rule     minutes  rows off  seconds  rows off")
    for p in X.PLATFORMS:
        m = X.total(X.evaluate(p, X.render(p, first)))
        s = X.total(X.evaluate(p, X.render(p, fixed)))
        print(
            f"{p:<11} {X.DIFF[p][1]:<7} {m[0]:>8} {d1[p]:>9} "
            f"{s[0]:>8} {d2[p]:>9}"
        )
    print(
        f"{'reference':<11} {'exact':<7} {ref[0]:>8} {0:>9} {ref[0]:>8}"
    )
    out(
        f"of {ref[1]} deliveries; counting minutes gives "
        f"{len({X.total(X.evaluate(p, X.render(p, first)))[0] for p in X.PLATFORMS})}"
        " different on-time counts, counting seconds gives one"
    )


def s5():
    rule("5. where the definition lives (as documented 2026-12-11;")
    print("   illustrative)")
    for p in X.PLATFORMS:
        homes = X.HOMES[p]
        print(f"{p} ({len(homes)} homes besides the file)")
        for h, what in homes:
            out(f"  {h}: {what}", "      ")
    out(f"every platform: {X.FILE_HOME[0]}, {X.FILE_HOME[1]}")


def s6():
    rule("6. the AI function on the same task (verified on the")
    print("   fixture; error contracts as documented, not run)")
    ns = X.notes()
    out(
        f"question: does the note describe physical damage? {len(ns)} "
        f"notes, {X.truth_damage(ns)} of them truly do"
    )
    print("platform    function / contract       yes  dropped  routed")
    for p in X.PLATFORMS:
        for conf in (False, True):
            if p == "postgres" and conf:
                continue
            o = X.ai_outcomes(p, conf, ns)
            tag = "configured" if conf else "first"
            if p == "postgres":
                tag = "pipeline"
            name = (
                "cascade" if p == "postgres" else X.FUNC[p].split()[0]
            )
            state = "STOPPED" if o["failed"] else f"{o['yes']:>5}"
            print(
                f"{p:<11} {name:<12} {tag:<10} {state:>7} "
                f"{o['dropped']:>8} {o['routed']:>7}"
            )
    o = X.ai_outcomes("snowflake", True, ns)
    pg = X.ai_outcomes("postgres", True, ns)
    out(
        f"calls: {o['calls']} on each platform's row-wise function, "
        f"{pg['calls']} in the cascade (rules first, Chapter 23)"
    )
    errs = o["routed"]
    out(
        f"errors {errs} of {len(ns)} ({pc(errs, len(ns), 2)}); the rule "
        f"stops a run above {X.ERROR_STOP:.0%}"
    )
    right, null, n = X.golden_check(ns)
    out(
        f"golden sample: {right} of {n} right, {null} NULL, the same "
        "verdicts on every platform"
    )


def s7():
    rule("7. the same schema change on each (verified: SQL in SQLite)")
    print("change              result           not-null  accepted")
    for name, res, run, t in X.change_table():
        r = "query error" if res is None else pc(*res)
        print(
            f"{name:<19} {r:<16} {t['not_null']:>8} {t['accepted']:>9}"
        )
    a0, n0 = X.stl(X.deliveries())
    a1, n1 = X.stl(X.new_code())
    out(
        f"STL-07 alone: {a0} of {n0} before, {a1} of {n1} after the new "
        "code (the rest are filed under STL-07B)"
    )
    out(
        "a dropped column fails loudly on every platform; a renamed "
        "column kept empty and a new code run without a word on every "
        "platform, and only the contract tests see them"
    )


def s8():
    rule("8. what each build leaves only on the platform (inventory")
    print("   assumed; illustrative)")
    for p in X.PLATFORMS:
        inv = X.INVENTORY[p]
        lk = X.leaks(p)
        print(
            f"{p}: {len(inv) - len(lk)} of {len(inv)} in the repository"
        )
        for a in lk:
            out(f"  only on the platform: {a}", "      ")
    n = sum(len(X.leaks(p)) for p in X.PLATFORMS)
    out(f"{n} artefacts held only on a platform")


def s9():
    rule("9. the register (verified)")
    es = X.register53()
    for i, e in enumerate(es[66:], 67):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    out(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    out(f"earlier head (line 66) {es[65]['chain']}")
    out(f"next exit test due by {X.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        s()


if __name__ == "__main__":
    main()
