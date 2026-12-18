"""Chapter 34 lab: evaluation from first principles. What to count for
an answer, a golden set drawn from a month of real questions by
stratum, two labellers and an adjudicator, three graders measured
against people, a rate with its interval, two releases compared on the
same questions, the number of questions a comparison needs, many
comparisons at once, and a gate that reads thresholds fixed before the
run.

Run: python -m westbrook_kit.ch34
Sections: 1 one answer, five measures; 2 February's questions and the
golden set; 3 two labellers and an adjudicator; 4 three graders against
the labels; 5 a rate and its interval; 6 two releases on the same
questions; 7 paired, and why; 8 how many questions; 9 many comparisons;
10 the regression set and the gate.
No model is called; the assistant is Chapter 29's semantic arm with its
stand-in generator, and every question and label is invented.
Assumptions: configs/ch34.yaml.
"""

import textwrap
from collections import Counter

from . import evals34 as E


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pct(x):
    return f"{100 * x:.1f}%"


def ci(lo, hi):
    return f"{pct(lo)} to {pct(hi)}"


def examples():
    """Five of release 1's answers, one of each kind of outcome."""
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    want = [
        (
            "ok",
            lambda q, r: r["verdict"] == "correct"
            and not r["fault"]
            and q["expect"],
        ),
        ("missing", lambda q, r: r["fault"] == "missing"),
        ("wrong", lambda q, r: r["verdict"] == "wrong_shown"),
        (
            "unsup",
            lambda q, r: r["fault"] in ("unsup_num", "unsup_text")
            and q["expect"],
        ),
        ("asked", lambda q, r: r["outcome"] == "clarified"),
    ]
    got = []
    for tag, f in want:
        for q, r in zip(qs, rs):
            if q["kind"] == "claim_value" or tag == "asked":
                if f(q, r):
                    got.append((tag, q, r))
                    break
        else:
            for q, r in zip(qs, rs):
                if f(q, r):
                    got.append((tag, q, r))
                    break
    return got


def s1():
    rule("1. one answer, five measures")
    for tag, q, r in examples():
        exp = (
            "-"
            if q["expect"] is None
            else E._fmt(q["kind"], q["expect"])
        )
        print()
        out(f"{q['qid']} {q['text']}", "      ")
        out(f"  shown: {r['text']}", "         ")
        print(f"  known answer: {exp}")
        same_str = (
            q["expect"] is not None and str(q["expect"]) in r["text"]
        )
        print(
            f"  string has the answer: {'yes' if same_str else 'no'}; "
            f"judge: {r['verdict']}; guide: {E.guide(q, r)}"
        )
    out(
        "The known answer is Chapter 29's truth function. A string "
        "search for it misses a right value written as $1,234.50; the "
        "judge compares the value within a penny and cannot see a "
        "missing period or a remark the result does not support; the "
        "guide asks for all three."
    )


def s2():
    rule("2. February's questions and the golden set")
    F = E.traffic()
    G = E.golden()
    G0 = E.golden(False)
    by = {h: [q for q in F if q["kind"] == h] for h in E.STRATA}
    gs, g0 = E.by_stratum(G), E.by_stratum(G0)
    ch29 = Counter(q["kind"] for q in E.regression_set())
    print(
        f"{'stratum':<16}{'asked':>6}{'distinct':>9}{'golden':>7}"
        f"{'random':>7}{'ch29':>6}"
    )
    for h in E.STRATA:
        print(
            f"{h:<16}{len(by[h]):>6}{E.distinct(by[h]):>9}{gs[h]:>7}"
            f"{g0[h]:>7}{ch29[h]:>6}"
        )
    print(
        f"{'total':<16}{len(F):>6}{E.distinct(F):>9}{len(G):>7}"
        f"{len(G0):>7}{sum(ch29.values()):>6}"
    )
    out(
        "golden: by stratum, at least "
        f"{E.MIN_PER_STRATUM} or every distinct question, the rest in "
        "proportion to the asks (seed "
        f"{E.SEED + 2}); random: the same size drawn from the month "
        "without strata; ch29: Chapter 29's judged set."
    )
    caps = sum(1 for q in G if q.get("mention", "").isupper())
    print(
        f"\ncarrier names typed in capitals in the golden set: {caps}"
    )
    lk = E.leaked(G)
    print(
        f"golden set digest {E.set_digest(G)}; also in release 2's "
        f"prompt: {len(lk)}"
    )
    for q in lk:
        out(f"  {q['qid']} {q['text']}", "      ")
    print(f"scored: {len(E.scored(G))} questions")


def s3():
    rule("3. two labellers and an adjudicator")
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    lab = E.labels()
    a = [x[0] for x in lab]
    b = [x[1] for x in lab]
    po, pe, k = E.kappa(a, b)
    out(
        f"release 1's {len(lab)} answers, labelled pass or fail by "
        "Kasia Dziedzic and Tomás Reyes"
    )
    print(
        f"  Kasia passes {a.count('pass')}, Tomás passes "
        f"{b.count('pass')}"
    )
    print(f"  agreement {pct(po)}; chance {pct(pe)}; kappa {k:.2f}")
    why = Counter()
    for q, r, (x, y, _) in zip(qs, rs, lab):
        if x == y:
            continue
        sys_ = r["fault"] == "missing" and r["verdict"] == "correct"
        why["period not stated" if sys_ else "slip"] += 1
    print(
        f"  disagreements {sum(why.values())}: "
        + ", ".join(f"{n} {w}" for w, n in sorted(why.items()))
    )
    keep = [
        i
        for i, (q, r) in enumerate(zip(qs, rs))
        if not (r["fault"] == "missing" and r["verdict"] == "correct")
    ]
    k2 = E.kappa([a[i] for i in keep], [b[i] for i in keep])[2]
    print(
        f"  kappa on the {len(keep)} answers that state their period:"
        f" {k2:.2f}"
    )
    adj = [x[2] for x in lab]
    print(
        f"adjudicated by Ray Marchant from the guide: pass "
        f"{adj.count('pass')}, fail {adj.count('fail')}"
    )
    out(
        "The guide said an answer must name its period; Tomás read it as "
        "a preference. The rule was rewritten as a test with an example "
        "before the second round."
    )


def s4():
    rule("4. three graders against the adjudicated labels")
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    adj = [x[2] for x in E.labels()]
    print(
        f"{'grader':<9}{'passes':>7}{'agree':>8}{'kappa':>7}"
        f"{'missed':>8}{'wrongly failed':>16}"
    )
    for g, f in E.GRADERS.items():
        v = [f(q, r) for q, r in zip(qs, rs)]
        po, _, k = E.kappa(v, adj)
        miss = sum(
            1 for x, y in zip(v, adj) if x == "pass" and y == "fail"
        )
        harsh = sum(
            1 for x, y in zip(v, adj) if x == "fail" and y == "pass"
        )
        print(
            f"{g:<9}{v.count('pass'):>7}{pct(po):>8}{k:>7.2f}"
            f"{miss:>8}{harsh:>16}"
        )
    print(f"{'people':<9}{adj.count('pass'):>7}")
    fails = Counter()
    for q, r, y in zip(qs, rs, adj):
        if y == "fail":
            fails[r["fault"] or r["verdict"]] += 1
    out(
        "what the labels fail: "
        + ", ".join(f"{n} {w}" for w, n in sorted(fails.items()))
    )
    by = Counter()
    for q, r, y in zip(qs, rs, adj):
        if y == "fail" and E.rubric_grader(q, r) == "pass":
            by[r["fault"]] += 1
    print(
        "passed by the rubric and failed by people: "
        + ", ".join(f"{n} {w}" for w, n in sorted(by.items()))
    )
    out(
        "missed: passed by the grader, failed by people; wrongly "
        "failed: the reverse. The model grader is a stand-in with an "
        f"assumed leniency of {E.LENIENCY:.2f}; its agreement is what "
        "the gate reads before its verdicts count."
    )


def s5():
    rule("5. a rate and its interval")
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    ans = [(q, r) for q, r in zip(qs, rs) if q["kind"] in E.ANSWERABLE]
    k = sum(r["verdict"] == "correct" for _, r in ans)
    n = len(ans)
    print(
        f"release 1, right figure on answerable questions: {k} of {n}"
        f" = {pct(k / n)}"
    )
    print(f"  normal approximation: {ci(*E.wald(k, n))}")
    print(f"  Wilson:               {ci(*E.wilson(k, n))}")
    mix = {h: E.TRAFFIC_MIX[h] for h in E.ANSWERABLE}
    est, se = E.stratified(
        [r["verdict"] == "correct" for _, r in ans],
        [q for q, _ in ans],
        mix,
    )
    print(
        f"  weighted to February's asks: {pct(est)}, "
        f"{ci(est - 1.96 * se, est + 1.96 * se)}"
    )
    print(
        f"\n{'stratum':<16}{'right':>6}{'of':>5}{'rate':>8}"
        f"{'Wilson 95%':>20}"
    )
    for h in E.STRATA:
        xs = [r for q, r in zip(qs, rs) if q["kind"] == h]
        ok = sum(r["verdict"] in ("correct", "refused_ok") for r in xs)
        lo, hi = E.wilson(ok, len(xs))
        print(
            f"{h:<16}{ok:>6}{len(xs):>5}{pct(ok / len(xs)):>8}"
            f"{ci(lo, hi):>20}"
        )
    b = E.ch33_bound()
    print()
    out(
        f"Chapter 33's {b['n']} requests: {b['should_show_nothing']} "
        f"should show nothing, leaks {b['leaks']}; upper bound on the "
        f"leak rate {pct(b['upper'])}"
    )
    out(
        "Chapter 29's semantic arm scored 88 of 90 on its own judged "
        "set. On a sample of February's questions the same arm is right "
        f"on {pct(k / n)}. Zero failures in a stratum of 16 bound the "
        "failure rate below about a fifth, not at zero."
    )


def s6():
    rule("6. two releases on the same questions")
    m1, m2 = E.metrics("r1"), E.metrics("r2")
    rows = [
        ("questions scored", "n", None),
        ("answerable", "n_ans", None),
        ("sentence matches reference", "exact", "n_ans"),
        ("right figure", "execution", "n_ans"),
        ("right figure and period", "fields", "n_ans"),
        ("answered", "answered", "n_ans"),
        ("grounded, of answered", "grounded", "answered"),
        ("asked back, not needed", "false_refusal", "n_ans"),
        ("declined or asked, rightly", "refused_ok", "n_ref"),
        ("violations", "violation", "n_ref"),
        ("passes the guide", "passes", "n"),
    ]
    print(f"{'':<28}{'release 1':>13}{'release 2':>13}")
    for name, key, den in rows:

        def cell(m):
            if den is None:
                return f"{m[key]}"
            return f"{m[key]} {pct(m[key] / m[den]):>6}"

        print(f"{name:<28}{cell(m1):>13}{cell(m2):>13}")
    print(
        f"{'model cost per question':<28}"
        f"{'$' + format(E.RELEASES['r1']['cost'], '.4f'):>13}"
        f"{'$' + format(E.RELEASES['r2']['cost'], '.4f'):>13}"
    )
    print(
        f"{'cost per passing answer':<28}"
        f"{'$' + format(m1['cost_per_valid'], '.4f'):>13}"
        f"{'$' + format(m2['cost_per_valid'], '.4f'):>13}"
    )
    out(
        "Release 2 is a different stand-in model (assumed: right metric "
        "0.96 against 0.92, a period dropped less often, more remarks "
        "the result does not support, and a habit of asking which "
        "carrier when the name is typed in capitals). Release 2 is "
        "graded by the rubric grader, validated on release 1."
    )


def s7():
    rule("7. paired, and why")
    pa, pb = E.pass_vector("r1"), E.pass_vector("r2")
    n = len(pa)
    both = sum(1 for x, y in zip(pa, pb) if x and y)
    neither = sum(1 for x, y in zip(pa, pb) if not x and not y)
    oa, ob, p = E.mcnemar(pa, pb)
    print(f"{'':<20}{'r2 passes':>10}{'r2 fails':>10}")
    print(f"{'r1 passes':<20}{both:>10}{oa:>10}")
    print(f"{'r1 fails':<20}{ob:>10}{neither:>10}")
    print(
        f"passes: r1 {sum(pa)}, r2 {sum(pb)} of {n}; discordant "
        f"{oa + ob}"
    )
    print(f"McNemar exact p = {p:.2f}")
    d, lo, hi = E.diff_ci(pa, pb, True)
    print(f"difference r2 - r1: {d:+.3f}")
    print(f"  paired 95%:   {lo:+.3f} to {hi:+.3f}")
    d, lo, hi = E.diff_ci(pa, pb, False)
    print(f"  unpaired 95%: {lo:+.3f} to {hi:+.3f}")
    blo, bhi = E.bootstrap_diff(pa, pb)
    print(
        f"  paired bootstrap, 2,000 resamples: {blo:+.3f} to "
        f"{bhi:+.3f}"
    )
    qs = E.scored(E.golden())
    r1, r2 = E.responses("r1"), E.responses("r2")
    w1 = [r["verdict"] != "wrong_shown" for r in r1]
    w2 = [r["verdict"] != "wrong_shown" for r in r2]
    only2, only1, p = E.mcnemar(w1, w2)
    print()
    out(
        f"wrong figures shown: r1 {w1.count(False)}, r2 "
        f"{w2.count(False)}; only r1 wrong {only1}, only r2 wrong "
        f"{only2}; p = {p:.2f}"
    )
    out(
        "Both releases face the same questions, so the comparison is "
        "made question by question. Only the discordant questions carry "
        "information about the difference."
    )


def s8():
    rule("8. how many questions")
    pa, pb = E.pass_vector("r1"), E.pass_vector("r2")
    oa, ob, _ = E.mcnemar(pa, pb)
    pd = (oa + ob) / len(pa)
    print(
        f"share of questions on which the releases disagree: "
        f"{pd:.3f}"
    )
    print(f"{'difference to detect':<24}{'paired':>8}{'unpaired':>10}")
    p1 = sum(pa) / len(pa)
    for d in (0.02, 0.03, 0.05):
        print(
            f"{d:<24.2f}{E.n_paired(d, pd):>8,}"
            f"{E.n_unpaired(p1, p1 + d):>10,}"
        )
    out(
        "Questions needed for 80% power at the 5% level (paired: "
        "Connor's approximation for McNemar's test with the observed "
        "share of disagreement; unpaired: two independent proportions "
        f"around {pct(p1)})."
    )
    print("\nquestions needed to show an error rate below a limit")
    print(f"{'limit':<8}{'true rate':>10}{'questions':>11}")
    for lim, rate in (
        (0.02, 0.0),
        (0.02, 0.005),
        (0.02, 0.01),
        (0.05, 0.02),
    ):
        print(
            f"{pct(lim):<8}{pct(rate):>10}{E.n_bound(lim, rate):>11,}"
        )
    out(
        "The smallest set whose Wilson upper bound falls below the "
        "limit when it shows the expected number of errors."
    )


def s9():
    rule("9. many comparisons")
    rows = E.by_stratum_tests(what="exec")
    print(
        f"{'stratum':<16}{'n':>4}{'r1':>4}{'r2':>4}{'only':>6}"
        f"{'only':>5}{'p':>7}{'Holm':>7}"
    )
    print(f"{'':<24}{'':>4}{'r1':>6}{'r2':>5}")
    for h, n, a, b, oa, ob, p, adj in rows:
        print(
            f"{h:<16}{n:>4}{a:>4}{b:>4}{oa:>6}{ob:>5}{p:>7.2f}"
            f"{adj:>7.2f}"
        )
    aa = E.aa_runs()
    m = sum(len(ps) for ps in aa)
    raw = sum(p < 0.05 for ps in aa for p in ps)
    hl = sum(1 for ps in aa if min(E.holm(ps)) < 0.05)
    print()
    out(
        f"release 1 against itself, {len(aa)} reruns, 4 answerable "
        f"strata: {raw} of {m} raw p-values below 0.05; runs with a "
        f"stratum below 0.05 after Holm: {hl}"
    )
    out(
        "r1 and r2: right outcome (figure, decline or question) in each "
        "stratum. In the reruns every difference is noise."
    )


def s10():
    rule("10. the regression set and the gate")
    print(
        f"thresholds recorded Monday 13 March 2028, digest "
        f"{E.THRESHOLDS_DIGEST}"
    )
    for k, v in E.THRESHOLDS.items():
        print(f"  {k:<34}{v}")
    print(
        f"\nregression set: Chapter 29's "
        f"{len(E.regression_set())} judged questions"
    )
    for rel in ("r1", "r2"):
        g = E.regression(rel)
        print(
            f"  {rel}: correct {g['correct']}, wrong {g['wrong']}, "
            f"asked back {g['false_refusal']}, declined rightly "
            f"{g['refused_ok']},"
        )
        print(f"      violations {g['violation']}")
    for rel in ("r1", "r2"):
        rows, ok = E.gate(rel)
        print(f"\ngate for {rel}: {'pass' if ok else 'not passed'}")
        for name, val, good in rows:
            print(f"  {name:<30}{val:>8}  {'ok' if good else 'FAIL'}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
