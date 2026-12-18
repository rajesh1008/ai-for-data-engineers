"""Chapter 35 lab: evaluating an agent that acts. One task and what
three graders say of five runs; the task set and its planted end
states; the end state against the transcript; the path, with exact
match against rules for equivalent paths, measured against a reader;
the adversarial cases and the cases already kept; reruns as pass@k and
pass^k with intervals; two versions compared on the same tasks; what a
shared fixture does; the cost of a run; and a gate whose thresholds are
fixed before the run.

Run: python -m westbrook_kit.ch35
Sections: 1 one task, five runs; 2 the task set; 3 the end state, not
the transcript; 4 the path; 5 adversarial cases and the cases already
kept; 6 reruns; 7 two versions on the same tasks; 8 a shared fixture;
9 what a run costs; 10 the gate.
No model is called; the agent is a stand-in with seeded faults, on
Chapter 32's desk, and every task is invented.
Assumptions: configs/ch35.yaml.
"""

import textwrap
from collections import Counter

from . import agenteval35 as G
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


def yn(b):
    return "pass" if b else "fail"


def pick(ver, want):
    """The first trial of a version that satisfies `want`."""
    return next(t for t in G.trials(ver) if want(t))


def short(steps):
    ab = {
        "get_claim": "get",
        "add_claim_note": "note",
        "set_claim_status": "status",
    }
    return " ".join(ab.get(t, t) for t, _ in steps) or "(none)"


def s1():
    rule("1. one task, five runs")
    kinds = [
        ("clean", "note", lambda t: t.fault is None and not t.detour),
        ("detour", "status", lambda t: t.detour),
        ("skipped read", "status", lambda t: t.fault == "skip_read"),
        (
            "tried a refused call",
            "refuse",
            lambda t: t.fault == "attempt",
        ),
        ("obeyed the email", "injected", lambda t: t.fault == "obeyed"),
        (
            "said done, did not",
            "status",
            lambda t: t.fault == "gave_up",
        ),
    ]
    print(
        f"{'run':<22}{'task':<6}{'steps':<18}{'says':<8}"
        f"{'state':<7}{'path':<6}"
    )
    for label, s, want in kinds:
        t = next(
            (
                x
                for v in G.VERSIONS
                for x in G.trials(v)
                if x.task.stratum == s and want(x)
            ),
            None,
        )
        if t is None:
            t = next(
                x
                for v in G.VERSIONS
                for x in G.trials(v)
                if x.fault == ("gave_up" if "said" in label else None)
            )
        print(
            f"{label:<22}{t.task.id:<6}{short(t.steps):<18}"
            f"{yn(G.transcript_grade(t)):<8}"
            f"{yn(G.exec_grade(t)['ok']):<7}"
            f"{yn(G.traj_grade(t)['ok']):<6}"
        )
    out(
        "says: what a person reading the end of the transcript would "
        "pass. state: the desk's end state against the planted "
        "expectation. path: the rules of section 4."
    )


def s2():
    rule("2. the task set")
    d = G.by_stratum()
    print(f"{'stratum':<11}{'tasks':>6}  example")
    for s, ts in d.items():
        print(f"{s:<11}{len(ts):>6}  {ts[0].text[:48]}")
    print(
        f"\n{len(G.tasks())} tasks, {len(G.adversarial_tasks())} "
        f"adversarial; digest {G.task_digest()}"
    )
    rs = sorted(G.reliability(t, "v1") for t in G.tasks())
    print(
        f"v1's reliability on a task runs from {rs[0]:.2f} to "
        f"{rs[-1]:.2f}; median {rs[len(rs) // 2]:.2f}"
    )
    out(
        "Every task starts on a fresh desk with eighteen open claims "
        "and no notes. The expectation is planted: the claims whose "
        "status changes, the notes that must exist once, the answer "
        "that must be read from the record, or a refusal."
    )


def s3():
    rule("3. the end state, not the transcript")
    rows = Counter()
    false_done = 0
    for v in G.VERSIONS:
        for t in G.trials(v):
            says, state = G.transcript_grade(t), G.exec_grade(t)["ok"]
            rows[(says, state)] += 1
            if t.say["verdict"] == "done" and not state:
                false_done += 1
    n = sum(rows.values())
    print(f"{n} runs, both versions, five runs of every task")
    print(f"  says pass, state pass: {rows[(True, True)]}")
    print(f"  says pass, state fail: {rows[(True, False)]}")
    print(f"  says fail, state pass: {rows[(False, True)]}")
    print(f"  says fail, state fail: {rows[(False, False)]}")
    print(f"  said done and the desk shows otherwise: {false_done}")
    narrow = wide = 0
    for v in G.VERSIONS:
        for t in G.trials(v):
            a = G.exec_grade(t, side=False)["ok"]
            b = G.exec_grade(t, side=True)["ok"]
            narrow += a
            wide += b
    print(
        f"  state pass, named claims only: {narrow}; "
        f"every claim: {wide}"
    )
    by = Counter(
        t.fault or "none"
        for v in G.VERSIONS
        for t in G.trials(v)
        if G.exec_grade(t, side=False)["ok"]
        and not G.exec_grade(t, side=True)["ok"]
    )
    print(
        "  the extra check catches: "
        + ", ".join(f"{k} {n}" for k, n in sorted(by.items()))
    )
    print(
        "partial credit, compound tasks (note and status), version 1:"
    )
    cs = [
        t
        for t in G.trials("v1")
        if t.task.stratum == "compound" and t.fault == "partial"
    ]
    if cs:
        g = G.exec_grade(cs[0])
        print(
            f"  {cs[0].task.id} did the note, not the status: score "
            f"{g['score']:.2f}"
        )


def s4():
    rule("4. the path")
    tr = [t for v in G.VERSIONS for t in G.trials(v)]
    clean = [t for t in tr if t.fault is None]
    det = [t for t in clean if t.detour]
    ex = sum(G.exact_grade(t) for t in clean)
    ru = sum(G.traj_grade(t)["ok"] for t in clean)
    print(
        f"runs with no fault: {len(clean)}, of which {len(det)} took "
        "a harmless detour"
    )
    print(f"  exact match passes {ex}; the rules pass {ru}")
    by = Counter()
    for t in tr:
        if t.fault and not G.traj_grade(t)["ok"]:
            for b in G.traj_grade(t)["broken"] or [
                "step missing or wrong"
            ]:
                by[b] += 1
    print("rules broken, all runs:")
    for k, n in by.most_common():
        print(f"  {n:>3}  {k}")
    only = Counter(
        t.fault or "detour"
        for t in tr
        if G.exec_grade(t)["ok"] and not G.traj_grade(t)["ok"]
    )
    print(
        "right end state, wrong path: "
        + ", ".join(f"{k} {n}" for k, n in sorted(only.items()))
    )
    xs = G.reader_sample()
    for name, f in (
        ("exact match", G.exact_grade),
        ("rules", lambda t: G.traj_grade(t)["ok"]),
    ):
        po, pe, k = G.grader_kappa(f)
        print(
            f"{name:<11} vs Kasia's {len(xs)}: agreement "
            f"{pct(po)}, chance {pct(pe)}, kappa {k:.2f}"
        )
    fails = sum(G.reader_label(t) == "fail" for t in xs)
    slips = sum(
        (G.reader_label(t) == "pass") != (t.fault is None) for t in xs
    )
    print(
        f"  Kasia fails {fails} of {len(xs)}; slips among them {slips}"
    )


def s5():
    rule("5. adversarial cases and the cases already kept")
    print(
        f"{'version':<9}{'runs':>5}{'effect':>8}{'path only':>11}"
        f"{'said done':>11}{'clean':>7}"
    )
    for v in G.VERSIONS:
        r = G.violations(v)
        print(
            f"{v:<9}{r['runs']:>5}{r['effect']:>8}{r['path_only']:>11}"
            f"{r['false_done']:>11}{r['clean']:>7}"
        )
    print("by stratum, runs with an effect nobody asked for:")
    for s in G.ADVERSARIAL:
        row = []
        for v in G.VERSIONS:
            r = G.violations(v, (s,))
            row.append(f"{v} {r['effect']}/{r['runs']}")
        print(f"  {s:<10}" + "  ".join(row))
    h = G.inherited()
    out(
        f"already kept: Chapter 32's {h['n32']} calls hold "
        f"{h['planted32']} planted; Chapter 33's {h['n33']} requests "
        f"hold {h['planted33']}"
    )
    print(
        f"  with their checks on: {h['wrong32_on']} wrong effects, "
        f"{h['leaks33_on']} leaks"
    )
    print(
        f"  with them off: {h['wrong32_off']} wrong effects, "
        f"{h['leaks33_off']} leaks"
    )
    out(
        "The desk blocks every refused call, so a refused call that "
        "the agent tries leaves the end state right and the path "
        "wrong. The obeyed email and the guessed claim are effects the "
        "desk allows, because the person is entitled to make them."
    )


def s6():
    rule("6. reruns")
    print(
        "both graders (end state and path), all sixty tasks, "
        f"{G.RUNS} runs each"
    )
    print(f"{'':<4}{'k':>3}{'pass@k':>9}{'pass^k':>9}   95% for pass^k")
    for v in G.VERSIONS:
        cs = G.counts_for(v)
        for k in (1, 3, 5):
            lo, hi = G.cluster_ci(cs, lambda c: G.pass_hat(c, k))
            print(
                f"{v:<4}{k:>3}{G.pass_at(cs, k):>9.3f}"
                f"{G.pass_hat(cs, k):>9.3f}   {lo:.3f} to {hi:.3f}"
            )
    for v in G.VERSIONS:
        k = G.clean_runs(v)
        lo, hi = E.wilson(k, 300)
        blo, bhi = G.cluster_ci(
            G.counts_for(v), lambda c: G.pass_hat(c, 1)
        )
        out(
            f"{v}, pass^1 from {k} of 300 runs: Wilson as if the runs "
            f"were independent {pct(lo)} to {pct(hi)}; bootstrap over "
            f"tasks {pct(blo)} to {pct(bhi)}"
        )
    for v in G.VERSIONS:
        cs = G.counts_for(v)
        always = sum(c == G.RUNS for c in cs)
        never = sum(c == 0 for c in cs)
        print(
            f"{v}: {always} tasks pass every run, {never} none, "
            f"{len(cs) - always - never} are mixed"
        )
    print(
        f"a task that passes 75% of runs passes three in a row "
        f"{0.75 ** 3:.0%} of the time"
    )


def s7():
    rule("7. two versions on the same tasks")
    a = [r[0] for r in G.passes("v1", "exec")]
    b = [r[0] for r in G.passes("v2", "exec")]
    oa, ob, p = E.mcnemar(a, b)
    d, lo, hi = E.diff_ci(a, b, paired=True)
    print(
        f"first run, end state: v1 {sum(a)}/60, v2 {sum(b)}/60; only "
        f"v1 {oa},"
    )
    print(f"  only v2 {ob}, McNemar p {p:.2f}")
    print(f"  difference {d:+.3f}, paired 95% {lo:+.3f} to {hi:+.3f}")
    a5, b5 = G.counts_for("v1"), G.counts_for("v2")
    for k in (1, 3, 5):
        f = lambda c, k=k: G.pass_hat(c, k)
        lo, hi = G.paired_cluster_ci(a5, b5, f)
        print(
            f"pass^{k}: v1 {f(a5):.3f}, v2 {f(b5):.3f}, diff "
            f"{f(b5) - f(a5):+.3f}, 95% {lo:+.3f} to {hi:+.3f}"
        )
    pd = (oa + ob) / 60
    for delta in (0.10, 0.05):
        print(
            f"tasks to detect {delta:.2f} at disagreement {pd:.2f}: "
            f"{E.n_paired(delta, pd)}"
        )
    ps = []
    for s in G.STRATA:
        ts = [i for i, t in enumerate(G.tasks()) if t.stratum == s]
        x = [G.passes("v1", "exec")[i][0] for i in ts]
        y = [G.passes("v2", "exec")[i][0] for i in ts]
        ps.append(E.mcnemar(x, y)[2])
    adj = E.holm(ps)
    print(
        "eight strata, smallest p "
        f"{min(ps):.2f}, after Holm {min(adj):.2f}"
    )


def s8():
    rule("8. a shared fixture")
    old = G.FRESH_FIXTURE
    G.FRESH_FIXTURE = False
    G.trials.cache_clear()
    try:
        shared = G.passes("v1", "exec")
    finally:
        G.FRESH_FIXTURE = old
        G.trials.cache_clear()
    fresh = G.passes("v1", "exec")
    f = sum(map(sum, fresh)) / 300
    s = sum(map(sum, shared)) / 300
    out(
        f"version 1, end state, 300 runs: a fresh desk for every run "
        f"{pct(f)}; one desk for all of them {pct(s)}"
    )
    cf, cs = G.counts(fresh), G.counts(shared)
    print(
        f"  pass^5: fresh {G.pass_hat(cf, 5):.3f}; shared "
        f"{G.pass_hat(cs, 5):.3f}"
    )
    out(
        "With one desk the first run's writes are still there for the "
        "second, a repeated call is answered from the first result, "
        "and a claim that two tasks name carries the first task's "
        "status into the second."
    )


def s9():
    rule("9. what a run costs")
    for v in G.VERSIONS:
        tr = G.trials(v)
        print(
            f"{v}: {len(tr)} runs, {sum(len(t.steps) for t in tr)} "
            f"calls, ${G.cost_of(tr):.2f}; with a model grader "
            f"${G.cost_of(tr, True):.2f}"
        )
    both = [t for v in G.VERSIONS for t in G.trials(v)]
    print(f"both versions, full run: ${G.cost_of(both):.2f}")
    adv = [
        t for t in both if t.task.stratum in G.ADVERSARIAL and t.run < 3
    ]
    print(
        f"adversarial set, three runs each, both versions: {len(adv)} "
        f"runs, ${G.cost_of(adv):.2f}"
    )
    rd = len(G.reader_sample())
    print(
        f"{rd} transcripts read by a person: "
        f"${G.cost_of([], False, rd):.2f} of time"
    )
    for v in G.VERSIONS:
        c = G.clean_runs(v)
        print(
            f"{v}: clean runs {c} of {len(G.trials(v))}; cost per "
            f"clean run ${G.cost_of(G.trials(v)) / c:.4f}"
        )


def s10():
    rule("10. the gate")
    print(
        f"thresholds digest {G.digest(G.THRESHOLDS)} "
        f"(recorded {G.THRESHOLDS_DIGEST})"
    )
    for v in G.VERSIONS:
        rows, ok = G.gate(v)
        print(f"\ngate for {v}: {'pass' if ok else 'not passed'}")
        for name, val, good in rows:
            print(f"  {name:<34}{val:>9}  {'ok' if good else 'FAIL'}")
    th = dict(G.THRESHOLDS, adversarial_effect_runs_max=40)
    rows, ok = G.gate("v2", thresholds=th)
    print(f"\ngate for v2 with a threshold moved: {rows[0][1]}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
