"""Chapter 54 lab: choosing and exiting a platform. The exit test of
Chapter 47 is run on the four slice builds of Chapter 53. The lab
sorts what each build made into what carries, what reads and what
stays; checks the table an open-format reader sees; writes the
definition as an Ossie document and evaluates it by the standard's
rule; models the platform's own export as its page describes it;
sorts three agent configurations; prices each exit in hours; shows
how the price grows while a team stays; applies the choosing rule
and extends the register.

Run: python -m westbrook_kit.ch54
Sections: 1 what leaving means; 2 the table; 3 the definition as an
Ossie document; 4 the platform's own export; 5 agent configurations;
6 the exit test; 7 exit cost while you stay; 8 the choosing rule; 9
the register. Nothing is called; no platform is run and no export
was taken. Assumptions: configs/ch54.yaml.
"""

import textwrap

from . import exit54 as E
from . import gates37 as P
from . import slice53 as X


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. what leaving means (illustrative: classes assumed)")
    print("build        carries  reads  stays")
    for b in E.BUILDS:
        c = E.classes(b)
        print(
            f"{b:<12} {c[E.CARRIES]:>7} {c[E.READS]:>6} "
            f"{c[E.STAYS]:>6}"
        )
    print("what stays behind, by build:")
    for b in E.BUILDS:
        st = [a for a, c in E.items(b) if c == E.STAYS]
        out(f"  {b}: {'; '.join(st) if st else 'nothing'}")


def s2():
    rule("2. the table an open-format reader sees (verified: modelled")
    print("   from the documented asynchronous generation)")
    g = E.generations()
    out(
        f"31 daily commits, {E.COMMIT_EVERY} s apart; one generation "
        f"takes {E.GEN_SECONDS} s; generations started at commits "
        f"{', '.join(map(str, g))}"
    )
    for synced in (False, True):
        t = E.table_check(synced)
        lab = "after a manual sync" if synced else "as generated"
        print(
            f"{lab:<20} version {t['version']:>2}  rows {t['rows']:>5}"
            f"  on time {t['on_time']:>5}  "
            f"{'PASS' if t['passed'] else 'FAIL'}"
        )
    t = E.table_check(False)
    days = [str(d) for d in range(t["version"] + 1, 32)]
    when = (
        f" (deliveries promised on {' and '.join(days)} March)"
        if days
        else ""
    )
    out(f"rows missing before the sync: {t['missing']}{when}")


def s3():
    rule("3. the definition as an Ossie document (verified: generated")
    print(
        "   from the file; evaluated by the standard's DATEDIFF rule)"
    )
    doc = E.ossie()
    fs, ms = E.portable_count(doc)
    out(
        f"version {doc['version']}; 1 dataset; {fs} fields and {ms} "
        f"metric with a portable sql; digest {P.digest(doc)}"
    )
    out(f"metric: {E.metric_sql()}")
    for lab, d in (
        ("seconds, 1,800", X.DEFINITION),
        ("minutes, 30", X.first_draft()),
    ):
        got = E.ossie_eval(E.ossie(d))
        a, n = X.total(got)
        ok = "matches" if got == E.ref() else "differs from"
        print(
            f"  counted in {lab:<15} {a:>5} of {n}; {ok} the reference"
        )


def s4():
    rule(
        "4. the platform's own export, as its page reads (illustrative:"
    )
    print("   modelled, not run)")
    doc, led = E.export_ossie()
    for k, where in led:
        print(f"  {k:<30} {where}")
    print("a 0.3.0.dev0 reader, before migration:")
    for e in E.validate_03(doc):
        print(f"  rejected: {e}")
    fs, ms = E.portable_count(E.migrate(doc))
    fs0, ms0 = E.portable_count(E.ossie())
    out(
        f"after migration: {fs} of {fs0} fields and {ms} of {ms0} "
        "metrics carry a portable sql"
    )
    dr = E.drift()
    out(
        f"held on the platform, not in the rendering: {len(dr)} items "
        f"({len(dr) - 1} verified queries, custom instructions)"
    )


def s5():
    rule("5. three agent configurations (illustrative: shapes from the")
    print("   documentation; keys assumed)")
    for b in E.BUILDS:
        c = E.config_classes(b)
        print(
            f"--- {b}: carries {c[E.CARRIES]}, reads {c[E.READS]}, "
            f"stays {c[E.STAYS]}"
        )
        for k, cl in E.CONFIGS[b]:
            print(f"  {cl:<7} {k}")


def s6():
    rule("6. the exit test on the four builds (verified checks; hours")
    print("   assumed)")
    print("build       checks  rerender table rebuild replay  hours")
    for b in E.BUILDS:
        ck = E.exit_test(b)
        h = E.exit_hours(b)
        n = sum(1 for _k, v in ck if v)
        print(
            f"{b:<12} {n}/{len(ck)} {h['rerender']:>9} {h['table']:>5} "
            f"{h['rebuild']:>7} {h['replay']:>6} {h['total']:>6}"
        )
    print(
        "checks: " + ", ".join(k for k, _v in E.exit_test("postgres"))
    )


def s7():
    rule("7. exit hours while the team stays (illustrative: rates")
    print("   assumed)")
    ms = (0, 3, 6, 9, 12)
    print("build       habit         " + "".join(f"{m:>7}" for m in ms))
    for b in E.BUILDS:
        for lab, cb in (
            (E.habit(E.COPY_BACK_DAYS), E.COPY_BACK_DAYS),
            ("none", None),
        ):
            row = "".join(f"{E.hours_at(m, b, cb):>7.1f}" for m in ms)
            print(f"{b:<11} {lab:<13} {row}")
    for b in E.BUILDS:
        m = E.crossing(b, E.CAP_YEAR, None)
        if m is not None:
            out(
                f"{b} passes {E.CAP_YEAR} hours in month {m} without copy-back"
            )


def s8():
    rule("8. the choosing rule (verified against sections 6 and 7)")
    for k, v in E.rule().items():
        out(f"{k:<8} {v}", ind="         ")
    for lab, cb in (
        (
            f"rule as set ({E.habit(E.COPY_BACK_DAYS)})",
            E.COPY_BACK_DAYS,
        ),
        ("no copy-back", None),
    ):
        ch = E.choose(cb)
        s = [b for b in E.BUILDS if ch[b]["shortlisted"]]
        out(f"{lab}: shortlisted {len(s)} of 4 ({', '.join(s)})")


def s9():
    rule("9. the register (verified: hash chain)")
    es = E.register54()
    for e in es[69:]:
        out(
            f"{es.index(e) + 1:>4} {e['recorded']} {e['kind']}",
            ind="       ",
        )
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain "
        f"{'intact' if v is None else f'broken at {v}'}; head "
        f"{es[-1]['chain']}"
    )
    print(f"earlier head (line 69) {es[68]['chain']}")
    print(f"next exit test due by {E.next_retest()}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
