"""Chapter 40 lab: releasing a change to the claims-desk assistant.
The estate and its lanes; the estate declared as a spec and planned
against what is there; release R-1, a changed alert limit, as a
manifest, a register line and a pass through two lanes; release R-2, a
candidate model, as a canary read by the same rules under the same
digest, halted and rolled back; thirty streams of the release weeks;
the switch that does not need a release; and the register after both.

Run: python -m westbrook_kit.ch40
Sections: 1 the estate; 2 the estate as a spec; 3 the manifest of R-1;
4 the release gate; 5 R-1 replayed; 6 R-2 in staging; 7 the canary;
8 thirty streams; 9 rollback and the quiet edit; 10 the switch; 11 the
register.
Nothing is deployed and no model is called. The traffic is synthetic,
the candidate model and its defect are planted, and every name, share
and rate is assumed. Assumptions: configs/ch40.yaml.
"""

import datetime as dt
import textwrap

from . import gates37 as P
from . import release40 as R
from . import shadow38 as S
from . import trace39 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def d(x):
    return S.day(x if isinstance(x, str) else x.isoformat())


def nm(dig):
    return R.NAMES.get(dig, dig)


def rows_print(rows):
    for name, ok, det in rows:
        print(f"  {'ok ' if ok else 'NO '} {name}")
        print(f"        {det}")


def s1():
    rule("1. the estate on Friday 9 June")
    print(
        f"{'lane':<11}{'runs':<6}{'recorded':<14}who may promote into it"
    )
    who = {
        "dev": "any engineer",
        "staging": "Erik Lundgren's team",
        "shadow": "the two keys of the release",
        "supervised": "locked: no scope above shadow",
    }
    est = R.estate0()
    for ln in R.LANES:
        if ln in est.running:
            run = nm(R.mdigest(est.running[ln]))
            rec = est.recorded[ln]
        else:
            run, rec = "-", "-"
        print(f"{ln:<11}{run:<6}{rec:<14}{who[ln]}")
    print("\nmanifest M1 (what runs in shadow):")
    for k, v in R.M1.items():
        if k == "limits":
            print(
                f"  {k:<14}{len(v)} entries (six limits and the hold), "
            )
            print(f"  {'':<14}digest {R.M1['limits_digest']}")
        else:
            print(f"  {k:<14}{v}")
    print(f"  manifest digest {R.mdigest(R.M1)}")
    out(
        "A lane runs one manifest at a time. The manifest holds what "
        "changes between releases: the gateway build, the model, a "
        "digest of the prompt text and the six alert limits with their "
        "digest. The kill switch is not in it; it is read on every run "
        "and flipped without a release."
    )


def s2():
    rule("2. the estate as a spec, planned")
    est = R.estate0()
    pl = R.plan(R.DESIRED, est.infra)
    print(f"plan on Fri 9 Jun against what is there: {len(pl)} changes")
    for k, want, found in pl:
        print(f"  {k}")
        print(f"      declared {want}")
        print(f"      found    {found}")
    pd = R.plan_digest(pl)
    print(f"saved plan digest {pd}")
    est2 = R.apply(pl, pd, est.infra)
    print(f"apply the saved plan: {len(R.plan(R.DESIRED, est2))} left")
    other = R.plan(
        dict(R.DESIRED, **{"gateway.replicas": 3}), est.infra
    )
    print(
        f"apply a plan made after the spec moved (replicas 2 to 3): "
        f"{'refused' if R.apply(other, pd, est.infra) is None else 'applied'}"
    )
    out(
        "Two differences were made by hand on call: the trace store's "
        "retention is 30 days where the spec says 400, and the "
        "gateway's egress has a debug-export that the spec does not "
        "name. The plan finds both. Applying only the saved plan, by "
        "its digest, means the apply is what was reviewed."
    )


def s3():
    rule("3. release R-1: the manifest and its allowance")
    f = R.changed(R.M1, R.M2)
    print(f"M1 {R.mdigest(R.M1)} to M2 {R.mdigest(R.M2)}")
    print(f"fields that differ: {', '.join(f)}")
    print(
        f"alert limits digest {R.M1['limits_digest']} to "
        f"{R.M2['limits_digest']}"
    )
    print(f"(the digest recorded for Chapter 39 was {T.RULES_DIGEST})")
    es = T.register39()
    line = es[-1]
    out(f"register line {len(es)}: {line['kind']}", "  ")
    print(f"  recorded {d(line['recorded'])}, chain {line['chain']}")
    for fld in f:
        if fld in R.DERIVED:
            print(
                f"  {fld}: derived from the limits, no allowance of its own"
            )
            continue
        who = R.AUTHORITY[fld]
        print(
            f"  {fld}: allowed by {who}: "
            f"{R.ruled(es, fld, 12000, 14000, who)}"
        )
    out(
        "The allowance of 8 June is line 12. R-1 is the release it said "
        "would follow with a new digest. The digest of the manifest "
        "moves with the limit, and so does the digest of the limits."
    )


def s4():
    rule("4. the release gate")
    est = R.estate0()
    es = R.release_line(
        T.register39(),
        R.R1_RECORDED,
        "release R-1: manifest M2, alert limits digest "
        f"{R.M2['limits_digest']}, recorded before the apply",
        R.mdigest(R.M2),
    )
    print("staging, Fri 9 Jun, before the estate is reconciled:")
    rows = R.release_rows(
        est,
        R.M1,
        R.M2,
        es,
        R.R1_STAGING,
        "Erik Lundgren",
        "Ray Marchant",
        "staging",
    )
    rows_print(rows)
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    pl = R.plan(R.DESIRED, est.infra)
    est = R.dataclasses.replace(
        est, infra=R.apply(pl, R.plan_digest(pl), est.infra)
    )
    print("\nstaging, Fri 9 Jun, after the saved plan is applied:")
    rows = R.release_rows(
        est,
        R.M1,
        R.M2,
        es,
        R.R1_STAGING,
        "Erik Lundgren",
        "Ray Marchant",
        "staging",
    )
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    est = R.promote(est, R.M2, "staging")
    print("\nshadow, Mon 12 Jun:")
    rows = R.release_rows(
        est,
        R.M1,
        R.M2,
        es,
        R.R1_SHADOW,
        "Erik Lundgren",
        "Ray Marchant",
        "shadow",
    )
    rows_print(rows)
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    bad = R.release_rows(
        est,
        R.M1,
        R.M2,
        es,
        R.R1_SHADOW,
        "Ray Marchant",
        "Ray Marchant",
        "shadow",
    )
    print(
        f"\nthe same release proposed and approved by one person: "
        f"{'passes' if R.passes(bad) else 'refuses'}"
    )


def s5():
    rule("5. R-1 replayed: does the new limit move a firing day")
    trs = T.traces()
    old, new = R.M1["limits"], R.M2["limits"]
    a = T.evaluate(trs, old, check=False)
    b = T.evaluate(trs, new, check=False)
    print("shadow weeks, 600 traces, days each rule fires on:")
    print(f"  {'rule':<19}{'12,000':>7}{'14,000':>8}  same days")
    for r in T.RULES:
        print(
            f"  {r.name:<19}{len(a[r.name]):>7}{len(b[r.name]):>8}"
            f"  {a[r.name] == b[r.name]}"
        )
    dp = T.day_only(trs)
    hi = max((v["p95_ms"], k) for k, v in dp.items())
    print(f"highest day p95: {hi[0]} ms on {d(hi[1])}")
    for kind in ("quiet", "drift"):
        n12 = n14 = top = 0
        for i, ps in enumerate(T.stream_set(kind, 30, 431)):
            tt = T.traces_of(ps, f"{kind}{i}", ops=kind != "quiet")
            for v in T.day_only(tt).values():
                n12 += v["p95_ms"] > old["p95_ms_max"]
                n14 += v["p95_ms"] > new["p95_ms_max"]
                top = max(top, v["p95_ms"])
        print(f"30 {kind} streams (seeds 431 to 460):")
        print(
            f"  days with p95 over 12,000: {n12}; over 14,000: {n14}; "
            f"highest {top}"
        )
    out(
        "On the shadow weeks the change moves no firing day. On the "
        "thirty drifted streams, each of which has the slow tool's "
        "day, the slow-run rule fires under 12,000 on all 30 and "
        "under 14,000 on 29, so the change has a cost, and it is one "
        "stream in thirty. The replay cannot show what the limit is "
        "for. R-2 does."
    )


def s6():
    rule("6. R-2 in staging: the candidate model replayed")
    ps = S.base()
    trs = T.traces_of(ps, "stg", ops=False)
    cand = [R.candidate(t, defect_p=0.0) for t in trs]
    dc, db = T.day_only(cand), T.day_only(trs)
    o12 = sum(v["p95_ms"] > 12000 for v in dc.values())
    o14 = sum(v["p95_ms"] > 14000 for v in dc.values())
    print(
        "600 recorded proposals through the candidate (tools stubbed):"
    )
    print(
        f"  median run {sorted(t.ms for t in trs)[300]} ms now, "
        f"{sorted(t.ms for t in cand)[300]} ms candidate"
    )
    print(
        f"  daily p95 now:       {min(v['p95_ms'] for v in db.values())}"
        f" to {max(v['p95_ms'] for v in db.values())} ms"
    )
    print(
        f"  daily p95 candidate: {min(v['p95_ms'] for v in dc.values())}"
        f" to {max(v['p95_ms'] for v in dc.values())} ms"
    )
    print(f"  days over 12,000: {o12}; days over 14,000: {o14}")
    print("  tool retries: not read (stubs return at once)")
    print(f"\nthe diff M2 to M3: {', '.join(R.changed(R.M2, R.M3))}")
    out(
        "The replay passes under either limit, on thirty runs a day "
        "and the whole of the recorded mix. It says the candidate is "
        "slower by about a sixth at the median, and nothing about "
        "tool retries, because the stubs do not retry. A staging "
        "pass is a reason to go to shadow and no more."
    )


def s7():
    rule("7. the canary, stage by stage")
    base, cand = R.release_stream()
    rows, res = R.canary(base, cand, R.M3["limits"])
    print(
        f"{'day':<15}{'stage':<8}{'share':>6}{'runs':>6}{'calls':>6}"
        f"{'retry':>7}{'p95 ms':>8}  reading"
    )
    for r in rows:
        s = r["sig"]
        print(
            f"{d(r['day']):<15}{r['stage']:<8}{r['share']:>6.2f}"
            f"{r['runs']:>6}{r['calls']:>6}{s['retry_share']:>7.3f}"
            f"{s['p95_ms']:>8}  "
            + (
                ", ".join(r["fires"])
                if r["fires"]
                else (
                    "p95 unread" if r["runs"] < R.MIN_RUNS else "quiet"
                )
            )
        )
    print(f"limits read under digest {R.M3['limits_digest']}")
    print(
        f"result: {res[0]} on {d(res[1])} in stage {res[3]}: "
        f"{', '.join(res[2])}"
    )
    n, allruns = R.exposed(rows, base)
    out(
        f"runs sent to the candidate: {n}; runs in the same days if "
        f"every run had gone: {allruns}"
    )
    ct = rows[-1]["control"]
    print(
        f"control, same days: retry share {ct['retry_share']:.3f}, "
        f"p95 {ct['p95_ms']} ms"
    )
    out(
        "The first day's cohort is 11 runs and 24 tool calls: the retry "
        "share reads 0.125 and the rule does not read it, because "
        f"{R.MIN_CALLS} calls are needed. On the second day the cohort "
        "has 20 runs and 41 calls, the retry share is 0.098 against a "
        "limit of 0.08, and the release halts."
    )


def s8():
    rule("8. thirty streams of the release weeks")
    print(
        f"{'candidate':<24}{'limit':>7}{'halted':>8}{'day 2':>7}"
        f"{'later':>7}"
    )
    for label, dp, lim, key in (
        ("with the retry defect", R.DEFECT_P, R.M3["limits"], "14,000"),
        ("with the defect fixed", 0.0, R.M3["limits"], "14,000"),
        ("with the defect fixed", 0.0, R.M1["limits"], "12,000"),
    ):
        res = R.canary_study(30, 481, dp, lim)
        h = [r for r in res if r[0] == "halt"]
        d2 = sum(1 for r in h if r[1] == R.release_days(2)[1])
        print(f"{label:<24}{key:>7}{len(h):>8}{d2:>7}{len(h) - d2:>7}")
    w = R.canary_window_study(30, 481, 0.25)
    print("\nquality rules on a 25% canary, five-day windows,")
    print(f"defect fixed ({w['total']} windows in all):")
    print(f"  acted and wrong over 0.05: {w['over_wrong']} windows")
    print(f"  agreement under 0.80:      {w['over_agree']} windows")
    print(f"  median acted runs in a window: {w['acted_median']}")
    out(
        "The canary reads the three operating rules. It does not read "
        "the three quality rules: with a median of 17 acted runs in a "
        "window, they are over their limits on one window in sixteen "
        "and one in eight when nothing is wrong."
    )


def s9():
    rule("9. rollback, and the quiet edit")
    est = R.estate0()
    est = R.promote(est, R.M2, "shadow")
    est = R.promote(est, R.M3, "shadow")
    print(
        f"shadow history: " f"{[nm(x) for x in est.history['shadow']]}"
    )
    rb = R.rollback(est, "shadow")
    if rb is None:
        out(
            "rollback: not possible, the manifest before M3 is not "
            f"kept (the gateway keeps {est.keep})"
        )
        rb = est
    else:
        run = rb.running["shadow"]
        out(
            f"rollback: shadow runs {nm(R.mdigest(run))}, digest "
            f"{R.mdigest(run)}, the digest recorded on "
            f"{d(R.R1_RECORDED)}: {R.mdigest(run) == R.mdigest(R.M2)}"
        )
    for keep in (1, 2, 3):
        e2 = R.dataclasses.replace(R.estate0(), keep=keep)
        e2 = R.promote(R.promote(e2, R.M2, "shadow"), R.M3, "shadow")
        print(
            f"  gateway keeps {keep}: rollback "
            f"{'possible' if R.rollback(e2, 'shadow') else 'not possible'}"
        )
    qe = R.quiet_edit(rb, "shadow", "p95_ms_max", 13000)
    print()
    out(
        f"a hand edit of p95_ms_max to 13000 on the gateway: running "
        f"{R.mdigest(qe.running['shadow'])}, recorded "
        f"{qe.recorded['shadow']}: unrecorded "
        f"{R.unrecorded(qe, 'shadow')}"
    )
    es = R.release_line(
        T.register39(), R.R2_RECORDED, "release R-3", R.mdigest(R.M3)
    )
    rows = R.release_rows(
        qe,
        R.M2,
        R.M3,
        es,
        "2028-06-20",
        "Erik Lundgren",
        "Kasia Dziedzic",
        "shadow",
    )
    print(f"the next release's first row: {rows[0][1]} ({rows[0][2]})")


def s10():
    rule("10. the switch")
    print(f"{'who':<17}{'hold every run':<16}{'back to normal'}")
    for who in (
        "Erik Lundgren",
        "Ray Marchant",
        "Kasia Dziedzic",
        "Linda Kessler",
        "Carmen Figueroa",
        "Martin Hollings",
        "Chidi Abara",
    ):
        print(
            f"{who:<17}{str(R.may_flip(who, 'hold_all')):<16}"
            f"{R.may_flip(who, 'normal')}"
        )
    print(
        f"Erik Lundgren back to normal, Kasia Dziedzic concurring: "
        f"{R.may_flip('Erik Lundgren', 'normal', 'Kasia Dziedzic')}"
    )
    log = R.flip(
        [], "2028-06-16 14:00", "Kasia Dziedzic", "hold_all", "drill"
    )
    print(
        f"drill: {log[-1]['who']} holds every run; chain "
        f"{log[-1]['chain']}"
    )
    print(
        f"  Erik Lundgren alone back to normal: "
        f"{R.flip(log, '2028-06-16 14:10', 'Erik Lundgren', 'normal', 'drill')}"
    )
    log = R.flip(
        log,
        "2028-06-16 14:10",
        "Erik Lundgren",
        "normal",
        "drill ends",
        "Kasia Dziedzic",
    )
    print(
        f"  with Kasia Dziedzic concurring: {len(log)} lines, last "
        f"chain {log[-1]['chain']}"
    )
    est = R.dataclasses.replace(R.estate0(), switch="hold_all")
    es = R.register40()
    rows = R.release_rows(
        est,
        R.M2,
        R.M3,
        es,
        R.R2_RECORDED,
        "Erik Lundgren",
        "Kasia Dziedzic",
        "shadow",
    )
    sw = [r for r in rows if r[0] == "switch at normal"][0]
    print(f"the release gate while the switch holds: {sw[1]} ({sw[2]})")
    trs = T.traces()
    day, minute = dt.date(2028, 5, 15), 12 * 60
    a, w = R.switch_effect(trs, day, minute, dt.date(2028, 5, 19))
    first = min(
        (
            t
            for t in trs
            if t.day == day and R.start_minute(t) >= minute
        ),
        key=R.start_minute,
    )
    print()
    out(
        f"shadow weeks: held from 12:00 on {d(day)} to Fri 19 May, "
        f"{a} acted runs would have gone to a person, {w} of them "
        f"wrong"
    )
    print(
        f"the first held run starts at "
        f"{R.start_minute(first) // 60:02d}:{R.start_minute(first) % 60:02d}"
    )
    h = R.held(trs, day, minute, dt.date(2028, 5, 19))
    fri = dt.date(2028, 5, 19)
    before = T.daily(trs)[fri]["acted_wrong"]
    after = T.daily(h)[fri]["acted_wrong"]
    out(
        f"five-day acted-and-wrong reading on {d(fri)}: {before:.3f} "
        f"as it was, {after:.3f} with the hold"
    )
    out(
        "Holding is open to five people and takes the next run. Going "
        "back needs Linda Kessler, or Erik Lundgren with a second "
        "person named. In shadow nothing is acted on, so the counts are "
        "what a supervised lane would have let through."
    )


def s11():
    rule("11. the register after R-1 and R-2")
    es = R.register40()
    base, cand = R.release_stream()
    _, res = R.canary(base, cand, R.M3["limits"])
    es = R.close_r2(es, res[1], "tool retries")
    print(f"{'#':>3} {'gate':<5}{'recorded':<12}chain")
    for i, e in enumerate(es, 1):
        if i >= 10:
            print(
                f"{i:>3} {e['gate']:<5}{e['recorded']:<12}{e['chain']}"
            )
    print()
    for i, e in enumerate(es, 1):
        if i >= 13:
            out(f"{i}: {e['kind']}", "    ")
    print(
        f"\nlines {len(es)}; chain intact: "
        f"{P.verify_chain(es) is None}"
    )
    out(
        "R-1 is two lines, the allowance of R-2 is one, its manifest "
        "one, and the halt and the rollback are one each. The agent "
        "stays in shadow on M2."
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11):
        f()


if __name__ == "__main__":
    main()
