"""Chapter 51 lab: teams, stewardship, roles and the language of the
job market. Westbrook's method has eighteen recurring duties and a
vendor lead who leaves on 31 January 2029. The lab prices the duties,
runs a steward's queue of agent proposals under three policies, sets
three team shapes against the same duties, checks the skills, reads
four saved postings for the duties they name, checks a market
analysis's arithmetic, reads a vendor survey with its interval and
extends Westbrook's register.

Run: python -m westbrook_kit.ch51
Sections: 1 the ledger; 2 the steward's queue; 3 four shapes; 4 the
shape as is; 5 the hub's loads and role cards; 6 skills; 7 what four
postings name; 8 the market's arithmetic; 9 a survey claim; 10 the
register. Nothing is called. Assumptions: configs/ch51.yaml.
"""

import textwrap

from . import gates37 as P
from . import team51 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the ledger of recurring duties")
    print("id   minutes  skill   indep  duty")
    for d in T.DUTIES:
        print(
            f"{d.id:<4} {T.duty_minutes(d):>7}  {d.skill:<6}  "
            f"{'yes' if d.indep else 'no':<5}  {d.name[:34]}"
        )
    tot = T.total_minutes()
    out(
        f"{len(T.DUTIES)} duties, {tot} minutes a month "
        f"({tot / 60:.0f} hours, {tot / (60 * 140):.2f} of one "
        "person's month)"
    )
    n = sum(d.indep for d in T.DUTIES)
    out(f"{n} duties need an acceptor who is not the doer")


def s2():
    rule("2. the steward's queue of agent proposals")
    rows = T.proposals()
    out(
        f"{len(rows)} proposals a month; "
        f"{sum(not r['ok'] for r in rows)} are wrong; reading takes "
        f"{T.REVIEW_MIN} min, writing a reason {T.RECORD_MIN} min, and "
        f"a reading catches {T.CATCH:.0%} of the wrong ones"
    )
    print(
        "policy       read  sampled  minutes  caught  reach production"
    )
    for p in ("accept_all", "review_all", "triage"):
        q = T.queue(p)
        print(
            f"{p:<11} {q['reviewed']:>5} {q['sampled']:>8} "
            f"{q['minutes']:>8} {q['caught']:>7} "
            f"{q['reaches_production']:>9}"
        )
    out(
        f"triage passes confidence {T.AUTO_AT} and above unread and "
        f"reads {T.Z.sample_needed(T.FAULT)} of those, the number that "
        f"sees a {T.FAULT:.0%} fault with 95% confidence"
    )
    for p in ("review_all", "triage"):
        out(
            f"a {T.BY_NAME['Imani'].allot}-minute allotment fills at "
            f"{T.break_even(T.BY_NAME['Imani'].allot, p)} proposals a "
            f"month under {p}"
        )


def s3():
    rule("3. four shapes against the same duties")
    print(
        "shape      minutes over  unowned orphan single self  "
        "handoff unskilled"
    )
    for k in T.SHAPES:
        r = T.shape_row(k)
        print(
            f"{k:<10} {r['minutes']:>7} {r['overloaded']:>4} "
            f"{r['unowned']:>7} {r['orphaned']:>6} {r['single']:>6} "
            f"{r['self_accepted']:>4} {r['handoffs']:>7} "
            f"{r['unskilled']:>8}"
        )
    out(
        "over: people above their allotment; orphan: duties whose "
        "doer or acceptor leaves with the vendor lead; single: duties "
        "with no deputy; self: duties that need an independent "
        "acceptor and have the doer; handoff: sign-offs across units; "
        "unskilled: doer or deputy below level 2 in the skill"
    )


def s4():
    rule("4. the shape as it is in January 2029")
    ld = T.load("asis")
    for n in T.INTERNAL + ("Luc",):
        a = T.BY_NAME[n].allot
        pc = f"{100 * ld[n] / a:>4.0f}%" if a else " gone"
        if ld[n] or n == "Luc":
            print(f"{n:<7} {ld[n]:>5} of {a:>5}  {pc}")
    out(f"over the allotment: {', '.join(T.overloaded('asis'))}")
    out(f"orphaned when Luc leaves: {', '.join(T.after_luc('asis'))}")
    out(f"no one assigned: {', '.join(T.unowned('asis'))}")
    out(f"self-accepted: {', '.join(T.self_accepted('asis'))}")
    out(
        f"no deputy: {len(T.single_points('asis'))} of "
        f"{len(T.DUTIES)} duties"
    )


def s5():
    rule("5. the hub shape: loads and role cards")
    ld = T.load("hub")
    for n in T.INTERNAL:
        a = T.BY_NAME[n].allot
        print(f"{n:<7} {ld[n]:>5} of {a:>5}  {100 * ld[n] / a:>4.0f}%")
    for title, who, mine, mins in T.role_cards():
        out(
            f"{title}: {'/'.join(who)}, {','.join(mine)}, {mins} min",
            "      ",
        )
    out(f"hub: {T.shape_row('hub')}")
    for k in ("asis", "hub"):
        who, n, pc, lost = T.worst_departure(k)
        out(
            f"{k}: if {who} left, {n} would reach {pc:.0f}% of an "
            f"allotment and {lost} duties would have nobody"
        )


def s6():
    rule("6. who holds each skill")
    for lv in (2, 3):
        print(f"level {lv} or above")
        for s, names in T.skill_holders(lv).items():
            print(f"  {s:<7} {len(names):>2}  {','.join(names)[:48]}")
    out(
        "held at level 3 by one person: "
        + ", ".join(f"{k} ({v})" for k, v in T.sole_holders().items())
    )
    out(
        "level 2 holders at most four: "
        + ", ".join(
            s for s, n in T.skill_holders(2).items() if len(n) <= 4
        )
    )


def s7():
    rule("7. what four saved postings name")
    for label, f, ph in T.POSTINGS:
        ok = all(T.phrase_in_text(f, p) for p, _ in ph)
        out(
            f"{label[:40]}: {','.join(sorted({d for _, d in ph}))} "
            f"(phrases found in the saved text: {'yes' if ok else 'NO'})",
            "      ",
        )
    named = T.duties_named()
    out(f"duties of the method named by any: {','.join(named)}")
    out(f"left out: {','.join(T.duties_left_out())}")
    out(
        f"{len(named)} of {len(T.METHOD)} method duties are named; "
        "none of the four names a held-out set, a never-list, an "
        "exit test or a register"
    )


def s8():
    rule("8. the market analysis, arithmetic checked")
    m, c = T.MARKET, T.market_checks()
    out(
        f"prompt {m['prompt_per_100k']} against context "
        f"{m['context_per_100k']} per 100,000: ratio {c['ratio']}, "
        f"stated {m['stated_ratio']}, "
        f"{'agrees' if c['ratio_ok'] else 'differs'}"
    )
    out(
        f"one employer: {m['meta_of_recent'][0]} of "
        f"{m['meta_of_recent'][1]} newest postings = {c['meta_pct']}%"
    )
    out(
        f"forward deployed engineer: {m['fde_now']} against "
        f"{m['fde_year_ago']}: ratio {c['fde']}, stated "
        f"{m['fde_stated']}, "
        f"{'agrees' if c['fde_ok'] else 'differs in the last digit'}"
    )
    out(
        f"data engineer: {m['de_now']:.0f} against "
        f"{m['de_year_ago']:.0f}: change {c['de_change']}%, stated "
        f"{m['de_stated_change']}%, "
        f"{'agrees' if c['de_ok'] else 'differs'}"
    )
    out(
        f"forward deployed engineer postings are {c['fde_share_of_de']}% "
        f"of data engineer postings ({m['fde_now']} against "
        f"{m['de_now']:.0f})"
    )


def s9():
    rule("9. a vendor's survey claim")
    k, lo, hi = T.survey(0.73, 201)
    out(
        f"73% of 201 is {k}; the 95% Wilson interval is {lo:.3f} to "
        f"{hi:.3f}, a half-width of {(hi - lo) / 2:.3f}"
    )
    out(
        f"if both percentages are of respondents, "
        f"{T.hiring_share():.1%} of all respondents have an opening "
        "for the role and 73% have the role"
    )
    out(
        "what the interval does not cover: who was asked, who "
        "answered, what 'dedicated' meant, and who paid for the survey"
    )


def s10():
    rule("10. the register")
    es = T.register51()
    for i, e in enumerate(es[59:], 60):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    out(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    out(f"earlier head (line 59) {es[58]['chain']}")
    out(f"next exit test due by {T.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
