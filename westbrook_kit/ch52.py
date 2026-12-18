"""Chapter 52 lab: change without theatre. Westbrook's assistant has
twelve months of gateway log across six teams. The lab builds the log,
reads one month four ways, finds a script hiding in dispatch, draws
regular use by team, sets eight events against it, sets a pulse survey
beside it, reads overrides against use, classifies the reasons people
gave for not using it, puts intervals on small teams and extends the
register.

Run: python -m westbrook_kit.ch52
Sections: 1 the log; 2 one month, four numbers; 3 a script in one
team; 4 regular use by team; 5 eight events; 6 the pulse survey; 7
overrides against use; 8 the resistance log; 9 small teams; 10 the
register. Nothing is called. Assumptions: configs/ch52.yaml.
"""

import textwrap

from . import adopt52 as A
from . import gates37 as P


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pc(x):
    return f"{100 * x:.0f}%"


def s1():
    rule("1. the gateway log")
    rows = A.log()
    out(
        f"{len(A.TEAMS)} teams, {A.SEATS} seats, {len(A.MONTHS)} months "
        f"({A.MONTHS[0]} to {A.MONTHS[-1]}), {len(rows)} user-months, "
        f"{sum(r.requests for r in rows)} requests"
    )
    print("team   label                  seats")
    for t, (label, seats) in A.TEAMS.items():
        print(f"{t:<6} {label:<22} {seats:>5}")


def s2():
    rule("2. one month, four numbers (March 2029)")
    m = A.measures(A.log("2029-03"))
    for k, what in (
        ("seats", "can open the assistant"),
        ("active", "one request or more"),
        ("regular", f"{A.REGULAR_DAYS} or more working days"),
        ("kept", f"regular and keep {A.KEEP_AT:.0%} of answers"),
    ):
        print(f"{k:<8} {m[k]:>4}  {pc(m[k] / m['seats']):>4}  {what}")
    out(
        f"answers kept across all requests: "
        f"{pc(1 - m['overrides'] / m['requests'])} "
        f"({m['requests'] - m['overrides']} of {m['requests']})"
    )


def s3():
    rule("3. a script in one team (March 2029)")
    out(f"by requests, raw: {', '.join(A.ranking('2029-03', False))}")
    out(f"by requests, clean: {', '.join(A.ranking('2029-03', True))}")
    user, sh, night = A.top_share("2029-03", "dsp")
    raw = A.measures(A.log("2029-03"), "dsp", clean=False)
    cln = A.measures(A.log("2029-03"), "dsp")
    out(
        f"dispatch: {user} sent {pc(sh)} of the team's {raw['requests']} "
        f"requests, {pc(night)} of them outside 06:00 to 20:00"
    )
    out(
        f"without it dispatch sent {cln['requests']}; regular users "
        f"{raw['regular']} raw, {cln['regular']} clean"
    )
    flagged = sorted(A.scripted(A.log()), key=lambda x: x[1])
    out(
        "flagged in the twelve months: "
        + ", ".join(f"{u} {m}" for u, m in flagged)
    )


def s4():
    rule("4. regular use by team, % of seats")
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    print(
        "team  "
        + "".join(f"{names[int(m[5:]) - 1]:>5}" for m in A.MONTHS)
    )
    for t in list(A.TEAMS) + [None]:
        s = A.series(t)
        print(
            f"{t or 'all':<5} " + "".join(f"{100 * x:>5.0f}" for x in s)
        )
    k = A.series(None, "kept")
    print("kept  " + "".join(f"{100 * x:>5.0f}" for x in k))


def s5():
    rule("5. eight events against regular use")
    print("month    kind      before after change  bar  moved")
    for e in A.EVENTS:
        r = A.effect(e)
        if r is None:
            print(f"{e.month}  {e.kind:<8}  (no month before)")
            continue
        bar = 4 * A.yardstick(A.judged_teams(e))
        print(
            f"{e.month}  {e.kind:<8} {pc(r[0]):>6} {pc(r[1]):>5} "
            f"{100 * r[2]:>+6.1f} {100 * bar:>5.1f}  "
            f"{'yes' if A.moved(e) else 'no'}"
        )
    for e in A.EVENTS:
        out(
            f"{e.month} {e.what} ({','.join(A.judged_teams(e))})",
            "        ",
        )
    out(
        f"quiet-month movement, all teams: {100 * A.yardstick():.1f} "
        "points; a change counts above four times its teams' figure"
    )


def s6():
    rule("6. the pulse survey beside regular use")
    print("quarter   score  answers  regular at quarter end")
    for q, score, n in A.PULSE:
        print(
            f"{q:<9} {score:>5}  {n:>7}  "
            f"{pc(A.share(A.QUARTER_END[q])):>6}"
        )
    scores = [x[1] for x in A.PULSE]
    out(
        f"the score moved {max(scores) - min(scores):.1f} in a year; "
        "regular use moved "
        f"{100 * (A.share('2029-03') - A.share('2028-06')):.0f} points"
    )


def s7():
    rule("7. overrides against use")
    print("team   regular Nov  kept Nov  regular Mar  kept Mar")
    for t in A.TEAMS:
        print(
            f"{t:<6} {pc(A.share('2028-11', t)):>11} "
            f"{pc(A.kept_rate('2028-11', t)):>9} "
            f"{pc(A.share('2029-03', t)):>12} "
            f"{pc(A.kept_rate('2029-03', t)):>9}"
        )
    out(
        "kept: the share of answers not discarded, corrected or redone "
        "by hand"
    )


def s8():
    rule("8. the resistance log (February 2029)")
    out(f"{len(A.RESIST)} reasons from people not using it regularly")
    for c, n in A.causes().items():
        print(f"  {c:<31} {n:>2}")
    wh = A.causes(team="wh")
    out(
        "warehouse operations: "
        + ", ".join(f"{c} {n}" for c, n in wh.items())
    )
    for t, text in A.RESIST:
        if A.classify(text) == A.UNREAD:
            out(f"left for a person: {t}: '{text}'")
    out(
        "seats never used, April 2028 to January 2029: "
        + ", ".join(f"{t} {A.never_used(t)}" for t in A.TEAMS)
    )


def s9():
    rule("9. small teams: regular use in March 2029, 95% Wilson")
    for t in A.TEAMS:
        k, n, lo, hi = A.interval("2029-03", t)
        print(
            f"{t:<6} {k:>3} of {n:>3}  {pc(k / n):>4}  {lo:.3f} to {hi:.3f}"
        )


def s10():
    rule("10. the register")
    es = A.register52()
    for i, e in enumerate(es[63:], 64):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    out(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    out(f"earlier head (line 63) {es[62]['chain']}")
    out(f"next exit test due by {A.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
