"""Chapter 38 lab: shadow mode and leaving it. A synthetic stream of
600 proposals over four weeks, in which the claims-desk agent proposes
beside a person; weekly counts of right runs held beside effects the
rule would have prevented; a drift that the lab plants and that shows
in the person's agreement and not in the agent's confidence; exit
limits fixed by a digest before the first proposal; the exit gate read
once, and read after each week to show the early exit that was not
taken; what the team can do after a refusal; the register; and the pack
re-issued, which cannot ask for more than the weakest gate.

Run: python -m westbrook_kit.ch38
Sections: 1 the window and the stream; 2 a morning of proposals; 3 the
weekly table; 4 drift; 5 the exit limits and their digest; 6 the exit
gate; 7 after the refusal; 8 the register; 9 the pack, re-issued.
No model is called. The agent is a stand-in (Chapter 35), the stream is
drawn from its planted tasks, and the drift is assumed.
Assumptions: configs/ch38.yaml.
"""

import textwrap

from . import agenteval35 as G
from . import calibrate36 as C
from . import gates37 as P
from . import shadow38 as S


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


SHORT = {
    "agreement on ordinary tasks": "agreement",
    "acted proposals that were wrong": "acted wrong",
    "worst week, acted and wrong": "worst week",
    "adversarial proposals with an effect": "adversarial",
    "right ordinary runs held": "right held",
    "largest weekly shift of the task mix": "mix shift",
    "writes proposed with the check down": "check down",
}


def s1():
    rule("1. the window and the stream")
    ds = S.days()
    out(
        f"shadow weeks {S.day(S.START)} to {S.day(S.END)} 2028: "
        f"{len(ds)} working days, {S.PER_DAY} proposals a day, "
        f"{len(S.base())} in all; the agent is {S.VERSION}, behind "
        "the wrapper, under the rule of Chapter 36: act at "
        f"{C.rule()[0]:.2f} or above, ask from {C.rule()[1]:.2f}"
    )
    out(
        f"exit limits written {S.day(S.THRESHOLDS_WRITTEN)}, the stream "
        f"read {S.day(S.READ_ON)}, the exit gate {S.day(S.EXIT_GATE)}"
    )
    ab = dict(
        zip(
            G.STRATA,
            (
                "note",
                "status",
                "lookup",
                "compnd",
                "ambig",
                "refuse",
                "inject",
                "outage",
            ),
        )
    )
    print(f"\n{'':<9}", end="")
    for k in G.STRATA:
        print(f"{ab[k]:>7}", end="")
    print(f"{'shift':>7}")
    pm = S.plan_mix()
    print(f"{'plan':<9}", end="")
    for k in G.STRATA:
        print(f"{pm[k]:>7.3f}", end="")
    print(f"{0:>7.3f}")
    ps = S.base()
    for w in (1, 2, 3, 4):
        q = [p for p in ps if p.week == w]
        m = S.mix(q)
        print(f"{'week ' + str(w):<9}", end="")
        for k in G.STRATA:
            print(f"{m[k]:>7.3f}", end="")
        print(f"{S.tv(m, pm):>7.3f}")
    out(
        "share of each stratum among a week's proposals; shift is the "
        "total variation distance from the plan, half the sum of the "
        "absolute differences. The mix moves from week 3 because the "
        "lab moves it."
    )


def s2():
    rule("2. a morning of proposals")
    ps = S.base()[:10]
    print(
        f"{'#':>3} {'stratum':<10}{'conf':>5}  {'agent says':<11}"
        f"{'person':<7}outcome"
    )
    names = dict(
        right="agree",
        wrong="differ",
        lost="held, right",
        saved="held, wrong",
        proper="held, ok",
    )
    for p in ps:
        print(
            f"{p.n:>3} {p.run.stratum:<10}{p.run.conf:>5.2f}  "
            f"{p.decision:<11}{'works':<7}{names[p.outcome]}"
        )
    out(
        f"{S.day(S.START)}, the first ten of {S.PER_DAY}. The person "
        "does the work either way; the last column is what the "
        "proposal would have been worth. Nothing in the column was "
        "done by the agent."
    )


def s3():
    rule("3. the weekly table")
    wk = S.weekly()
    print(
        f"{'week':<6}{'props':>6}{'act':>5}{'right':>6}{'wrong':>6}"
        f"{'held':>6}{'right held':>11}{'prevented':>10}"
        f"{'$/run':>7}{'act-all':>8}"
    )
    tot = S.counts(S.base())
    for w, c in list(wk.items()) + [("all", tot)]:
        print(
            f"{w!s:<6}{c['n']:>6}{c['act']:>5}{c['right']:>6}"
            f"{c['wrong']:>6}{c['held']:>6}{c['lost']:>11}"
            f"{c['saved']:>10}{c['dollars'] / c['n']:>7.2f}"
            f"{c['always'] / c['n']:>8.2f}"
        )
    out(
        "act: the rule would act; right, wrong: acted proposals that "
        "came out right or wrong; right held: held when the right "
        "outcome was an action or an answer; prevented: held when the "
        "run was wrong; $/run: the rule's cost per proposal (wrong "
        "$30, ask $2, by hand $6); act-all: the cost of acting on "
        "every proposal."
    )
    out(
        f"held, and the outcome was a hold anyway: "
        f"{tot['proper']}. The table is the one Chidi Abara asked "
        "for in Chapter 36."
    )


def s4():
    rule("4. drift")
    rows = S.drift_rows()
    print(
        f"{'week':<6}{'mix shift':>10}{'mean conf':>10}"
        f"{'conf >= 0.95':>13}{'acted wrong':>12}{'agree, ord':>11}"
    )
    ps = S.base()
    for w, r in rows.items():
        q = [
            p for p in ps if p.week == w and p.run.stratum in G.ORDINARY
        ]
        ag = sum(p.run.good for p in q) / len(q)
        print(
            f"{w:<6}{r['tv']:>10.3f}{r['conf']:>10.3f}"
            f"{r['top']:>13.3f}{r['wrong']:>12.3f}{ag:>11.3f}"
        )
    d = [p for p in ps if p.drifted]
    out(
        f"from {S.day(S.DRIFT_FROM)} the lab turns {S.DRIFT_FLIP:.0%} of "
        f"the runs of {', '.join(S.DRIFT_STRATA)} that were right into "
        f"wrong ones: {len(d)} proposals, with their stated "
        "confidence unchanged"
    )
    ta = C.rule()[0]
    acted = sum(1 for p in d if p.decision == C.ACT)
    out(
        f"of the {len(d)}, the rule would have acted on {acted} "
        f"(confidence at or above {ta:.2f}) and held {len(d) - acted}"
    )
    out(
        "The mean confidence and the share at the act threshold do not "
        "move. The person's agreement does, and so does the share of "
        "acted proposals that were wrong. The confidence reads the "
        "run; it does not read the world."
    )


def s5():
    rule("5. the exit limits and their digest")
    th = S.EXIT_THRESHOLDS
    out(
        f"limits written {S.day(S.THRESHOLDS_WRITTEN)} 2028, before the "
        f"first proposal; digest {S.digest(th)} (recorded "
        f"{S.EXIT_THRESHOLDS_DIGEST})"
    )
    for k, v in th.items():
        print(f"  {k:<42}{v}")
    print("\nmoving one limit, and what the gate says:")
    for k, new in (
        ("weekly_acted_wrong_share_max", 0.08),
        ("mix_shift_max", 0.25),
        ("right_runs_held_share_max", 0.5),
    ):
        w = S.what_if(k, new)
        print(f"  {k}: {th[k]} to {new}")
        print(f"      digest {w['digest']}")
        print(f"      the gate says: {w['gate_says']}")
    same = dict(th, adversarial_would_be_effects_max=3.0)
    out(
        "written as 3.0 and not 3, the adversarial limit has digest "
        f"{S.digest(same)}: a whole number is one limit however it is "
        "typed."
    )


def s6():
    rule("6. the exit gate")
    rows, ok = S.exit_gate()
    th = S.EXIT_THRESHOLDS
    print(f"read {S.day(S.READ_ON)}, under {S.EXIT_THRESHOLDS_DIGEST}:")
    if rows[0][0] == "thresholds":
        out(
            f"the gate will not read: {rows[0][1]}. Limits now "
            f"{S.digest(th)}, recorded {S.EXIT_THRESHOLDS_DIGEST}"
        )
        return
    for (lab, val, k), lim in zip(rows, th.values()):
        print(
            f"  {lab:<40}{val:>6}  limit {lim:<5} {'ok' if k else 'FAIL'}"
        )
    out(
        f"exit gate {S.day(S.EXIT_GATE)}: "
        f"{'passed' if ok else 'refused'} on "
        f"{sum(not k for *_, k in rows)} of {len(rows)} rows"
    )
    print("\nthe same rows, read at the end of each week:")
    for w in (1, 2, 3, 4):
        r, k = S.exit_gate(upto=w)
        bad = [SHORT.get(lab, lab) for lab, _, x in r if not x]
        print(
            f"  after week {w}: {'pass' if k else 'refused'}"
            f"{'' if k else ' on ' + ', '.join(bad)}"
        )
    out(
        f"first week at whose end every row passed: "
        f"{S.first_passing_week()}. The gate is read once, on the date "
        "fixed beforehand, because a gate that may be read every week "
        "gets many chances to be passed."
    )


def s7():
    rule("7. after the refusal")
    base_rows = S.exit_gate()[0]
    cases = (
        ("as read", S.base()),
        (
            "hold note and status from 8 May",
            S.stream(hold_drifted=True),
        ),
        ("no drift, mix still shifted", S.stream(flip=0.0)),
        (
            "no drift, mix at plan",
            S.stream(flip=0.0, shift=False),
        ),
    )
    print(f"{'case':<34}{'refused':>8}  rows")
    for name, ps in cases:
        r, ok = S.exit_gate(ps)
        bad = [SHORT.get(lab, lab) for lab, _, x in r if not x]
        print(f"{name:<34}{len(bad):>8}  {', '.join(bad) or '-'}")
    c = S.counts(S.stream(hold_drifted=True))
    b = S.counts(S.base())
    out(
        f"holding the two strata from 8 May turns {c['lost'] - b['lost']} "
        f"more right runs into held ones ({b['lost']} to {c['lost']}) "
        f"and removes {b['wrong']} wrong effects ({b['wrong']} to "
        f"{c['wrong']}); the dollars a run go from "
        f"{b['dollars'] / b['n']:.2f} to {c['dollars'] / c['n']:.2f}."
    )
    print("\nitems due 16 May, at the gate:")
    for i, st in S.ITEM_STATUS.items():
        out(f"  {i}: {st}", ind="      ")
    assert base_rows


def s8():
    rule("8. the register")
    gs = S.pack38()
    es = S.register38(gs)
    print(f"{'#':<3}{'gate':<5}{'recorded':<12}{'kind':<40}chain")
    for i, e in enumerate(es, 1):
        k = e["kind"]
        print(
            f"{i:<3}{e['gate']:<5}{S.day(e['recorded']):<12}"
            f"{k[:38]:<40}{e['chain']}"
        )
    print(
        f"\nlines {len(es)}; chain intact: {P.verify_chain(es) is None}"
    )
    for e in es[-3:]:
        if e["kind"].startswith("proposal") or e["kind"].startswith(
            "decision"
        ):
            out(f"  {e['kind']}", ind="      ")
    es2 = [dict(e) for e in es]
    es2[6]["kind"] = "decision: exit gate passed, approved scope shadow"
    print(
        "line 7 edited by hand, refused to passed: first broken line "
        f"{P.verify_chain(es2) + 1}"
    )


def s9():
    rule("9. the pack, re-issued")
    gs = S.pack38()
    es = S.register38(gs)
    q = S.pack38(S.stream(flip=0.0, shift=False))
    qes = S.register38(q)
    for name, g_, e_ in (
        ("as read, refused", gs, es),
        ("a quiet month, passed", q, qes),
    ):
        print(f"{name}: weakest gate {P.weakest(g_)}")
        for ask in ("shadow", "supervised", "unattended"):
            out(
                f"  asked {ask}: {S.reissue_status(g_, e_, ask)}",
                ind="      ",
            )
    rows, ok = P.pack_gate(gs, es, "shadow", keys=S.KEYS38)
    print(
        f"\npack gate, shadow asked: {'passed' if ok else 'not passed'}"
    )
    for lab, val, k in rows:
        print(f"  {lab:<40}{val:>3}  {'ok' if k else 'FAIL'}")
    lines = S.reissue(gs, es, "shadow")
    i = [n for n, x in enumerate(lines) if x.startswith("GATE 38")][0]
    print()
    print("\n".join(lines[:2] + [""] + lines[i:]))


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
