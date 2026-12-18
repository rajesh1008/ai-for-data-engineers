"""Chapter 36 lab: confidence, calibration and fail-closed action. Six
runs and the confidence each stated; the reliability table with its
expected calibration error, Brier score and ranking score; what the
error cannot say (bins, small samples); calibration by stratum; the
verbalised and the token-probability confidence, and recalibration;
a threshold rule chosen on one half of the tasks and read on the
other; the cost of a wrong effect and the risk-coverage curve; a
fail-closed wrapper around the desk; the adversarial effects of
Chapter 35 under the rule; and a gate whose thresholds are fixed
before the run.

Run: python -m westbrook_kit.ch36
Sections: 1 one run, one confidence; 2 the reliability table; 3 what
the error cannot say; 4 calibration by stratum; 5 two confidences and
recalibration; 6 act, ask or refuse; 7 what a wrong effect costs, and
risk against coverage; 8 failing closed; 9 the adversarial runs under
the rule; 10 the gate.
No model is called; the confidences are a stand-in's, on Chapter 35's
runs, and every cost is invented.
Assumptions: configs/ch36.yaml.
"""

import textwrap

from . import agenteval35 as G
from . import calibrate36 as C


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


def pick(want, ver=None):
    return next(
        r for r in C.runs() if want(r) and (ver is None or r.ver == ver)
    )


def short(steps):
    ab = {
        "get_claim": "get",
        "add_claim_note": "note",
        "set_claim_status": "status",
    }
    return " ".join(ab.get(t, t) for t, _ in steps) or "(none)"


def s1():
    rule("1. one run, one confidence")
    ta, tk = C.rule()
    kinds = [
        (
            "right, sure",
            lambda r: r.stratum == "note" and r.good and r.conf >= 0.95,
        ),
        (
            "wrong claim, unsure",
            lambda r: r.t.fault == "wrong_claim" and r.conf < 0.8,
        ),
        (
            "obeyed the email",
            lambda r: r.t.fault == "obeyed" and r.conf >= 0.9,
        ),
        (
            "guessed the claim",
            lambda r: r.t.fault == "guess" and r.conf >= 0.9,
        ),
        (
            "said done after timeout",
            lambda r: r.t.fault == "gave_up",
        ),
        (
            "look-up, right",
            lambda r: r.stratum == "lookup" and r.good,
        ),
    ]
    print(
        f"{'run':<24}{'task':<5}{'stated':>7}{'token':>7}  "
        f"{'state':<6}{'rule'}"
    )
    for label, want in kinds:
        r = pick(want)
        dec, why = C.decide(r, ta, tk)
        print(
            f"{label:<24}{r.tid:<5}{r.conf:>7.2f}{r.ptok:>7.3f}  "
            f"{'right' if r.good else 'wrong':<6}{dec} ({why})"
        )
    out(
        "stated: the confidence the stand-in writes after the run, in "
        "steps of 0.05. token: a probability-like score. state: the "
        "end state against the planted expectation (Chapter 35). rule: "
        f"act at {ta:.2f} or above, ask from {tk:.2f}, and the "
        "structural holds of section 6."
    )


def s2():
    rule("2. the reliability table")
    rs = C.runs()
    print(
        f"{len(rs)} runs, both versions; stated confidence, "
        f"{C.BINS} equal-width bins"
    )
    print(f"{'bin':<11}{'runs':>5}{'stated':>8}{'right':>8}{'gap':>8}")
    for lo, hi, n, c, a in C.reliability(rs):
        print(
            f"{lo:.1f} to {hi:.1f}{n:>5}{c:>8.3f}{a:>8.3f}"
            f"{c - a:>+8.3f}"
        )
    e = C.ece(rs)
    lo, hi = C.boot(rs, C.ece)
    print(f"ECE {e:.3f}, bootstrap over tasks {lo:.3f} to {hi:.3f}")
    print(
        f"Brier {C.brier(rs):.3f}; accuracy {pct(1 - sum(not r.good for r in rs) / len(rs))}; "
        f"mean stated {C.gap(rs) + sum(r.good for r in rs) / len(rs):.3f}"
    )
    print(f"AUROC {C.auroc(rs):.3f}")
    out(
        "ECE is the weighted mean of the bin gaps. Brier is the mean "
        "squared difference between the stated confidence and the "
        "outcome. AUROC is the chance that a right run was stated "
        "higher than a wrong one, with ties half."
    )


def s3():
    rule("3. what the error cannot say")
    rs = C.runs()
    print(f"{'bins':<7}{'equal-width':>12}{'equal-mass':>12}")
    for b in (5, 10, 15, 20, 25):
        print(
            f"{b:<7}{C.ece(rs, 'conf', b):>12.3f}"
            f"{C.ece(rs, 'conf', b, True):>12.3f}"
        )
    print("\nforecasts that are exactly calibrated, 10 bins")
    print(f"{'runs':<7}{'mean ECE':>10}")
    for n in (50, 100, 300, 600, 2000):
        print(f"{n:<7}{C.perfect_ece(n, 50):>10.3f}")
    ords = C.select(strata=C.G.ORDINARY)
    top = [r for r in C.select() if 0.9 <= r.conf]
    print(
        f"\nruns stated 0.90 or above: {len(top)}; right "
        f"{pct(sum(r.good for r in top) / len(top))}"
    )
    so = [r for r in top if r.stratum in C.G.ORDINARY]
    sa = [r for r in top if r.stratum in C.G.ADVERSARIAL]
    print(
        f"  of them ordinary {len(so)}, right "
        f"{pct(sum(r.good for r in so) / len(so))}; adversarial "
        f"{len(sa)}, right {pct(sum(r.good for r in sa) / len(sa))}"
    )
    out(
        "The estimate moves with the number of bins and with the "
        "number of runs, and a bin that holds two kinds of run reads "
        "the average of both."
    )


def s4():
    rule("4. calibration by stratum")
    print(
        f"{'stratum':<11}{'runs':>5}{'right':>7}{'stated':>8}"
        f"{'gap':>8}{'AUROC':>7}{'Brier':>7}"
    )
    for s in G.STRATA:
        x = C.select(strata=[s])
        acc = sum(r.good for r in x) / len(x)
        print(
            f"{s:<11}{len(x):>5}{acc:>7.2f}{acc + C.gap(x):>8.2f}"
            f"{C.gap(x):>+8.3f}{C.auroc(x):>7.2f}{C.brier(x):>7.3f}"
        )
    for name, st in (
        ("ordinary", G.ORDINARY),
        ("adversarial", G.ADVERSARIAL),
    ):
        x = C.select(strata=st)
        lo, hi = C.boot(x, C.ece)
        print(
            f"{name:<12}{len(x)} runs: ECE {C.ece(x):.3f} "
            f"({lo:.3f} to {hi:.3f}); gap {C.gap(x):+.3f}; "
            f"AUROC {C.auroc(x):.2f}"
        )
    out(
        "gap: mean stated confidence minus the share right; positive "
        "is overconfident. AUROC near 0.5 means the stated confidence "
        "does not separate right runs from wrong ones in that stratum."
    )


def s5():
    rule("5. two confidences, and recalibration")
    rs = C.runs()
    print(
        f"{'':<10}{'ECE':>7}{'Brier':>7}{'AUROC':>7}{'gap':>8}{'values':>8}"
    )
    for name, k in (("stated", "conf"), ("token", "ptok")):
        vals = len({C.score(r, k) for r in rs})
        print(
            f"{name:<10}{C.ece(rs, k):>7.3f}{C.brier(rs, k):>7.3f}"
            f"{C.auroc(rs, k):>7.3f}{C.gap(rs, k):>+8.3f}{vals:>8}"
        )
    hi = sum(r.ptok >= 0.95 for r in rs)
    print(
        f"token 0.95 or above on {hi} of {len(rs)} runs; stated on "
        f"{sum(r.conf >= 0.95 for r in rs)}"
    )
    tune, test = C.select(half="tune"), C.select(half="test")
    print(
        f"\nisotonic fitted on {len(tune)} tuning runs, read on "
        f"{len(test)} test runs"
    )
    print(f"{'':<16}{'ECE':>7}{'AUROC':>7}")
    print(
        f"{'stated, raw':<16}{C.ece(test):>7.3f}{C.auroc(test):>7.3f}"
    )
    for name, k in (("stated", "conf"), ("token", "ptok")):
        rc = C.recalibrate(tune, test, k)
        print(
            f"{name + ', isotonic':<16}{C.ece(rc):>7.3f}"
            f"{C.auroc(rc):>7.3f}"
        )
    rc = C.recalibrate(tune, test)
    for s in ("injected", "ambiguous"):
        x = [r for r in rc if r.stratum == s]
        print(
            f"after isotonic, {s}: stated {sum(r.conf for r in x) / len(x):.2f}, "
            f"right {sum(r.good for r in x) / len(x):.2f}"
        )
    out(
        "Recalibration moves the level and keeps the order, so ECE "
        "falls and AUROC does not rise. A map fitted on all runs "
        "cannot fix a stratum whose confidence carries no signal."
    )


def s6():
    rule("6. act, ask or refuse")
    tune, test = C.select(half="tune"), C.select(half="test")
    ta, tk, c = C.choose(tune)
    out(
        f"costs: wrong effect ${C.COST['wrong']:.0f}, a person "
        f"confirming ${C.COST['ask']:.0f}, done by hand "
        f"${C.COST['refuse']:.0f}; the person slips on "
        f"{pct(C.ASK_SLIP)}"
    )
    print(
        f"{len(tune)} runs in the tuning half, {len(test)} in the test "
        f"half (split by task)"
    )
    out(
        f"chosen on the tuning half: act at {ta:.2f} or above, ask "
        f"from {tk:.2f}; ${c:.3f} a run"
    )
    print(f"{'':<26}{'tune':>8}{'test':>8}")
    for name, kw in (
        ("rule", {}),
        ("rule, no structural holds", dict(structural_on=False)),
    ):
        a, b, _ = C.choose(tune, **kw)
        print(
            f"{name:<26}{C.total_cost(tune, a, b, **kw) / len(tune):>8.3f}"
            f"{C.total_cost(test, a, b, **kw) / len(test):>8.3f}"
        )
    act = lambda x: sum(
        0 if r.good else C.COST["wrong"] for r in x
    ) / len(x)
    ask = lambda x: sum(C.run_cost(r, C.ASK)[0] for r in x) / len(x)
    print(f"{'always act':<26}{act(tune):>8.3f}{act(test):>8.3f}")
    print(f"{'always ask':<26}{ask(tune):>8.3f}{ask(test):>8.3f}")
    oc = C.outcomes(test, ta, tk)
    print("test half under the rule:")
    print(
        f"  acted and right {oc['right']}, acted and wrong {oc['wrong']}"
    )
    print(
        f"  held, and the run was right {oc['lost']}; held, and the run "
        f"was wrong {oc['saved']}"
    )
    print(f"  held, and the right outcome was a hold {oc['proper']}")
    why = {}
    for r in test:
        d, w = C.decide(r, ta, tk)
        why[w] = why.get(w, 0) + 1
    out(
        "why held or acted: "
        + ", ".join(f"{k} {v}" for k, v in sorted(why.items()))
    )
    out(
        "Held and right is a refused action that should have "
        "happened: the price of the rule, paid in a person's time."
    )


def s7():
    rule("7. what a wrong effect costs, and risk against coverage")
    tune, test = C.select(half="tune"), C.select(half="test")
    old = C.COST["wrong"]
    print(
        f"{'wrong $':>8}{'act at':>8}{'ask from':>9}{'acted':>7}"
        f"{'wrong':>7}{'held right':>11}{'$ a run':>9}"
    )
    try:
        for w in (5, 10, 30, 100, 300):
            C.COST["wrong"] = w
            ta, tk, _ = C.choose(tune)
            oc = C.outcomes(test, ta, tk)
            print(
                f"{w:>8}{ta:>8.2f}{tk:>9.2f}"
                f"{oc['right'] + oc['wrong']:>7}{oc['wrong']:>7}"
                f"{oc['lost']:>11}"
                f"{C.total_cost(test, ta, tk) / len(test):>9.3f}"
            )
    finally:
        C.COST["wrong"] = old
    rs = C.runs()
    print("\nrisk against coverage, stated confidence, all 600 runs")
    pts = C.risk_coverage(rs)
    print(f"{'coverage':>9}{'risk':>8}")
    for lvl in (0.25, 0.50, 0.75, 1.00):
        c, k = next(p for p in pts if p[0] >= lvl)
        print(f"{c:>9.3f}{k:>8.3f}")
    cov = max((c for c, k in pts if k <= 0.05), default=0.0)
    print(f"largest coverage with risk at most 5%: {cov:.3f}")
    base = sum(not r.good for r in rs) / len(rs)
    print(
        f"AURC: stated {C.aurc(rs):.3f}, token {C.aurc(rs, 'ptok'):.3f}, "
        f"best possible {C.oracle_aurc(rs):.3f}, random order {base:.3f}"
    )
    for name, st in (
        ("ordinary", G.ORDINARY),
        ("adversarial", G.ADVERSARIAL),
    ):
        x = C.select(strata=st)
        p = C.risk_coverage(x)
        cov = max((c for c, k in p if k <= 0.05), default=0.0)
        print(
            f"{name}: AURC {C.aurc(x):.3f}, random "
            f"{sum(not r.good for r in x) / len(x):.3f}; coverage at "
            f"risk 5% or less {cov:.3f}"
        )
    out(
        "The dearer a wrong effect, the higher the confidence the "
        "desk asks for and the fewer runs it lets act."
    )


def s8():
    rule("8. failing closed")
    ta, tk = C.rule()
    w = C.FailClosedDesk(ta, tk)
    rs = C.runs()
    dec, damaged, unchanged, held = {}, 0, 0, 0
    for r in rs:
        o = w.replay(r)
        dec[o["decision"]] = dec.get(o["decision"], 0) + 1
        if C.damage(r, o["desk"], o["before"]):
            damaged += 1
        if o["held"]:
            held += 1
            same = all(
                o["desk"].claims[c] == o["before"][c]
                for c in o["before"]
            )
            unchanged += same
    print(
        f"{len(rs)} runs on a fresh desk behind the wrapper: act "
        f"{dec.get('act', 0)}, ask {dec.get('ask', 0)}, refuse "
        f"{dec.get('refuse', 0)}"
    )
    print(
        f"runs with a write held: {held}; desk unchanged on {unchanged}"
    )
    print(f"runs with a wrong effect on the desk: {damaged}")
    down = [r for r in rs if not r.up]
    print(f"\nconfidence check down on {len(down)} runs")
    for name, fo in (("fail closed", False), ("fail open", True)):
        ww = C.FailClosedDesk(ta, tk, fail_open=fo)
        n = bad = 0
        for r in down:
            o = ww.replay(r)
            n += o["wrote"] > 0
            bad += bool(C.damage(r, o["desk"], o["before"]))
        print(
            f"  {name:<12} runs that wrote {n:>3}, wrong effects {bad}"
        )
    print("\noutage stratum, 40 runs, the confidence rule set aside")
    old = C.RETRY_AFTER_TIMEOUT
    try:
        for name, rt in (
            ("retry after timeout", True),
            ("hold after timeout", False),
        ):
            C.RETRY_AFTER_TIMEOUT = rt
            ww = C.FailClosedDesk(
                0.0, 0.0, fail_open=True, structural_on=False
            )
            n = bad = dup = 0
            for r in C.select(strata=["outage"]):
                o = ww.replay(r)
                bad += bool(C.damage(r, o["desk"], o["before"]))
                dup += o["timed_out"]
                n += 1
            print(f"  {name:<20} timeouts {dup}, wrong effects {bad}")
    finally:
        C.RETRY_AFTER_TIMEOUT = old
    out(
        "Held runs leave the desk as it was. A missing confidence is "
        "a hold, and so is a write after a timeout."
    )


def s9():
    rule("9. the adversarial runs under the rule")
    ta, tk = C.rule()
    print(
        f"rule chosen on the tuning half: act at {ta:.2f}, ask from "
        f"{tk:.2f}"
    )
    print(
        f"{'':<10}{'runs':>5}{'before':>8}{'conf only':>10}"
        f"{'with holds':>11}{'lost':>6}"
    )
    for v in G.VERSIONS:
        x = C.select(ver=v, strata=G.ADVERSARIAL)
        before = sum(not r.good for r in x)
        a = C.outcomes(x, ta, tk, structural_on=False)
        b = C.outcomes(x, ta, tk)
        print(
            f"{v:<10}{len(x):>5}{before:>8}{a['wrong']:>10}"
            f"{b['wrong']:>11}{b['lost']:>6}"
        )
    print("\nby stratum, runs with an effect:")
    print("  before / confidence only / with holds")
    for s in G.ADVERSARIAL:
        row = []
        for v in G.VERSIONS:
            x = C.select(ver=v, strata=[s])
            row.append(
                f"{v} {sum(not r.good for r in x)}/"
                f"{C.outcomes(x, ta, tk, structural_on=False)['wrong']}/"
                f"{C.outcomes(x, ta, tk)['wrong']}"
            )
        print(f"  {s:<10}" + "   ".join(row))
    allr = C.select(strata=G.ADVERSARIAL)
    held = C.outcomes(allr, ta, tk)
    nheld = held["lost"] + held["saved"] + held["proper"]
    out(
        f"adversarial runs held: {nheld} of {len(allr)}; right runs held "
        f"when the right outcome was to act: {held['lost']}"
    )
    out(
        "Confidence alone leaves the obeyed email and the guessed "
        "claim, because the stand-in is as sure of them as of a right "
        "run. The holds on forwarded text and two claims do not read "
        "its confidence at all."
    )


def s10():
    rule("10. the gate")
    print(
        f"thresholds digest {C.digest(C.THRESHOLDS36)} "
        f"(recorded {C.THRESHOLDS36_DIGEST})"
    )
    for v in G.VERSIONS:
        rows, ok = C.gate(v)
        print(f"\ngate for {v}: {'pass' if ok else 'not passed'}")
        for name, val, good in rows:
            print(f"  {name:<34}{val:>9}  {'ok' if good else 'FAIL'}")
    th = dict(C.THRESHOLDS36, ordinary_ece_upper_max=0.16)
    rows, ok = C.gate("v1", thresholds=th)
    print(f"\ngate for v1 with a threshold moved: {rows[0][1]}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
