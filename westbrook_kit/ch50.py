"""Chapter 50 lab: the method at the scale of one analyst. Saltmarsh
Freight (300 staff, one analyst, a shared mailbox and a bought mailbox
assistant) runs the three tests on twelve actions, its pilot's six
items through the seven ready checks, a held-out cut of 30 questions
through the bound, a weekly check of the vendor's tool settings, the
exit test, and keeps a register of its own.

Run: python -m westbrook_kit.ch50
Sections: 1 the carrier and its day; 2 twelve actions, three tests;
3 would Westbrook's list have helped; 4 six pilot items, seven checks;
5 thirty questions and the bound; 6 the weekly check; 7 the exit row;
8 the analyst's calendar; 9 what carries and what shrinks; 10 the
register. Nothing is called. Assumptions: configs/ch50.yaml.
"""

import textwrap

from . import never46 as N
from . import sprint48 as S
from . import smallteam50 as T
from . import gates37 as P


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


CHECKS = tuple(
    c.replace("Westbrook", "Saltmarsh") for c in S.READY_CHECKS
)


def marks(ck):
    return "".join("x" if c else "." for c in ck)


def s1():
    rule("1. the carrier and its day")
    out(
        f"{T.STAFF} staff, {T.ANALYSTS} analyst, "
        f"{T.QUESTIONS_PER_DAY} customer questions a day, "
        f"{T.QUESTIONS_PER_DAY * T.WORKING_DAYS} a month"
    )
    out(
        f"reading every draft: {T.QUESTIONS_PER_DAY} x "
        f"{T.READ_MINUTES} min = {T.drafts_minutes()} min a day"
    )
    out(
        f"in a 60-minute block one reader reads "
        f"{T.max_daily_questions()} questions a day"
    )
    for q in (12, 20, 40):
        need, share = T.sampled(q)
        out(
            f"  at {q:>2} a day: read all {T.drafts_minutes(q):>3} min; "
            f"sample {need} a week to see a 5% fault "
            f"({share:.0%} of the week)"
        )


def s2():
    rule("2. twelve actions, three tests")
    out(f"{'action':<25} effect        undo check nobody")
    for a in T.ACTIONS:
        u, c, nb = N.three_tests(a)
        yn = lambda b: "yes" if b else "no"
        out(
            f"{a.name:<25} {N.effect_class(a):<13} {yn(u):>4} "
            f"{yn(c):>5} {yn(nb):>6}{' NEVER' if N.on_the_list(a) else ''}"
        )
    eff, never, below = T.classes()
    out(
        f"effects: reversible {eff['reversible']}, compensable "
        f"{eff['compensable']}, irreversible {eff['irreversible']}"
    )
    out(f"on the list {len(never)}; below the line {len(below)}")
    for lid, nm in T.LINES.items():
        out(f"  {lid} {nm}: {T.REASONS[lid]}", "      ")


def s3():
    rule("3. would Westbrook's list have helped")
    w = T.westbrook_names()
    out(
        f"Westbrook's list has {len(w)} of {len(N.ACTIONS)} actions: "
        + ", ".join(w),
        "      ",
    )
    hit = T.copied_list_catches()
    out(
        f"Saltmarsh's lines named by it: {len(hit)} of "
        f"{len(T.LINES)}"
    )
    out(
        f"Westbrook's names shared with Saltmarsh's twelve: "
        f"{len(set(w) & {a.name for a in T.ACTIONS})}"
    )
    out(f"lines from Saltmarsh's own tests: {T.lines_agree()}")


def s4():
    rule("4. six pilot items, seven checks")
    for i, c in enumerate(CHECKS, 1):
        out(f"  check {i}: {c}")
    for after in (False, True):
        out("as proposed:" if not after else "after the repairs:")
        n = 0
        for sid, ck, ok in T.ready_rows(after):
            n += ok
            out(
                f"  {sid}  {marks(ck)}  {'ready' if ok else 'NOT ready'}"
            )
        out(
            f"  ready {n} of 6; fee weight in ready items "
            f"{T.fee_weight(after)} of 100"
        )
    out(
        "repairs: B the owner owns the reading rule (H1); C a count of "
        "minutes from the mailbox's timestamps; D lands in Saltmarsh's "
        "drive; E the analyst accepts; F waits for its input"
    )


def s5():
    rule("5. thirty questions and the bound")
    out(
        f"target {T.TARGET:.2f}, one-sided {T.CONF:.0%}; fewest clean "
        "questions that clear it:"
    )
    for t in (0.80, 0.85, 0.90, 0.95):
        out(f"  target {t:.2f}: {T.clean_n(t)} clean questions")
    out(
        f"{'passed':>8}  {'exact':>6}  {'Wilson':>6}  clears {T.TARGET:.2f}"
    )
    for k in (30, 29, 28):
        lb, ok = T.verdict(k)
        out(
            f"{k:>5} of 30  {lb:>6.3f}  {T.wilson_lower(k, 30):>6.3f}  "
            f"{'yes' if ok else 'no'}"
        )
    out(f"{'n':>4}  {'clean exact':>11}  {'one miss exact':>14}")
    for n in (10, 20, 30, 60, 100):
        out(
            f"{n:>4}  {T.cp_lower(n, n):>11.3f}  "
            f"{T.cp_lower(n - 1, n):>14.3f}"
        )
    out(
        f"labelling {T.HELD_OUT} questions at {T.LABEL_MIN} minutes "
        f"each takes {T.label_minutes()} minutes"
    )
    out(
        f"the cut: {len(T.cut())} of "
        f"{T.QUESTIONS_PER_DAY * T.WORKING_DAYS} questions, first "
        + ", ".join(T.cut()[:4])
    )


def s6():
    rule("6. the weekly check")
    out("vendor settings, by week, enabled tools:")
    for d, tools in T.VENDOR_WEEKS:
        out(f"  {d}: {', '.join(tools)}", "      ")
    out(f"{'week':<12} by exact name   by aliases")
    for (d, a), (_, b) in zip(T.weekly_rows(False), T.weekly_rows()):
        out(f"{d:<12} {','.join(a) or '-':<14}  {','.join(b) or '-'}")
    out(
        "the vendor's new tool, update_delivery_address, is caught "
        "only by an alias"
    )


def s7():
    rule("7. the exit row")
    a = T.exit_cost(False)
    b = T.exit_cost(True)
    out(
        f"as delivered: {len(a['lost'])} of 12 templates lost, "
        f"credential held {a['cred']}, exit {a['days']:g} days"
    )
    out(
        f"keeping three things: {len(b['lost'])} lost, credential held "
        f"{b['cred']}, exit {b['days']:g} days"
    )
    name, ok1, n1, ok2, n2 = T.exit_row()
    out(f"row: {name}", "      ")
    out(
        f"  first delivery {'PASS' if ok1 else 'FAIL'}: {n1}",
        "        ",
    )
    out(
        f"  as fixed       {'PASS' if ok2 else 'FAIL'}: {n2}",
        "        ",
    )


def s8():
    rule("8. the analyst's calendar")
    out(f"{'task':<46} first  month")
    for t, f, m in T.CALENDAR:
        out(f"{t:<46} {f:>5}  {m:>5}")
    first, month, spare = T.calendar_totals()
    out(f"{'total':<46} {first:>5}  {month:>5}")
    out(
        f"first time {first} min ({first / 60:.1f} h); each month "
        f"{month} min against a budget of {T.BUDGET_MIN}; spare {spare}"
    )
    out(
        f"reading drafts is not in the table: {T.drafts_minutes()} min a "
        f"day, {T.drafts_minutes() * T.WORKING_DAYS} min a month"
    )


def s9():
    rule("9. what carries and what shrinks")
    out(f"{'part':<20} {'mode':<8} detail")
    for part, mode, detail in T.modes():
        out(f"{part:<20} {mode:<8} {detail}", "      ")
    c = T.mode_counts()
    out(
        f"carry {c['carry']}, tighten {c['tighten']}, shrink "
        f"{c['shrink']} of 6"
    )
    k, n = T.pack_share()
    out(
        f"pack: {k} artefacts of Westbrook's {n}: " + "; ".join(T.PACK4)
    )
    p = T.POSTINGS
    out(
        f"postings read 11 December 2026: {p['read']} for one role; "
        f"{p['ask_for_a_lake']} ask for a data lake, "
        f"{p['name_ai_tools']} name AI tools, {p['name_a_control']} "
        "name a check on them"
    )


def s10():
    rule("10. the register")
    es = T.register50()
    for i, e in enumerate(es, 1):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    out(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    out(f"next exit test by {T.next_exit()}")
    n, head, nxt = T.westbrook_untouched()
    out(
        f"Westbrook's register: {n} lines, head {head}, next exit "
        f"test {nxt}; unchanged"
    )


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
