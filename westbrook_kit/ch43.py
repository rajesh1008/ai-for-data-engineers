"""Chapter 43 lab: an incident on the claims desk, read as an autopsy.
A change feed stops applying events while its process stays up; the
assistant, in shadow, reads the stale table for most of a day. The lab
finds the runs that read it, when five detectors would have fired, what
four degradation designs would have done, what read-only does to the
queue, what a suspect catalogue does, what recovery costs, and the
register lines that record the incident, the policy and the triggers.

Run: python -m westbrook_kit.ch43
Sections: 1 the fortnight and the feed; 2 the blast radius; 3 five
detectors; 4 the ladder and the policy; 5 four designs over two days;
6 read-only and the queue; 7 a suspect catalogue; 8 recovery and the
shadow reading; 9 what the two days cost; 10 the policy gate and the
register.
Nothing is called. The traffic is synthetic; every time, rate, budget
and capacity is assumed. Assumptions: configs/ch43.yaml.
"""

import textwrap

from . import calibrate36 as K
from . import cost42 as C
from . import gates37 as P
from . import incident43 as I
from . import shadow38 as S


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the fortnight and the feed")
    trs = I.traffic()
    days = sorted({t.day for t in trs})
    print(
        f"runs {len(trs)}; days {len(days)}, {days[0]} to {days[-1]}; "
        "scope shadow"
    )
    n = sum(1 for t in trs for k, m, s in I.reads(t))
    print(f"reads of {I.SOURCE} through get_claim: {n}")
    print(
        f"runs that read it at least once: "
        f"{sum(bool(I.reads(t)) for t in trs)}"
    )
    print("\nthe timeline (as reconstructed):")
    for when, what in (
        (I.STALL, "feed stops applying events; process up"),
        (I.REPORT, "a handler reports a closed claim shown open"),
        (I.HELD, "Kasia Dziedzic holds every run (switch)"),
        (I.RESTART, "connector restarted by Ray Marchant"),
        (I.FRESH, f"{I.SOURCE} caught up"),
        (
            (I.NEXT, I.FRESH[1] + I.HOLD_DOWN),
            "Linda Kessler lifts the hold",
        ),
    ):
        print(f"  {I.stamp(I.ab(when))}  {what}")
    print(
        f"stale window {I.ab(I.FRESH) - I.ab(I.STALL):.0f} minutes, "
        f"{I.work_minutes(I.ab(I.STALL), I.ab(I.FRESH)):.0f} of them "
        "working"
    )


def s2():
    rule("2. the blast radius, from the traces")
    trs = I.traffic()
    ex = I.blast(trs)
    exp = [t for t in trs if ex[t.n]["exposed"]]
    two = [t for t in trs if t.day in (I.DAY, I.NEXT)]
    print(f"runs on the two days: {len(two)}")
    print(f"runs whose read fell in the window: {len(exp)}")
    n_ask = sum(t.decision == K.ASK for t in exp)
    print(f"  asks {n_ask}, acts {len(exp) - n_ask}")
    print(
        f"  a status had changed since the stall: "
        f"{sum(ex[t.n]['changed'] for t in exp)}"
    )
    print(
        f"  ... in a stratum that turns on status: "
        f"{sum(ex[t.n]['spoiled'] for t in exp)}"
    )
    print(
        f"{'stratum':<10}{'exposed':>8}{'changed':>8}{'spoiled':>8}"
        f"{'acts':>6}"
    )
    for k in sorted({t.stratum for t in exp}):
        g = [t for t in exp if t.stratum == k]
        print(
            f"{k:<10}{len(g):>8}"
            f"{sum(ex[t.n]['changed'] for t in g):>8}"
            f"{sum(ex[t.n]['spoiled'] for t in g):>8}"
            f"{sum(t.decision == K.ACT for t in g):>6}"
        )
    sp = [t for t in exp if ex[t.n]["spoiled"]]
    print("spoiled runs:")
    for t in sp:
        print(
            f"  run {t.n:>3} {I.stamp(I.start_abs(t))} {t.stratum:<9}"
            f"{t.decision:<4} age {ex[t.n]['lag']:.0f} working min"
        )
    out(
        f"oldest read: {max(ex[t.n]['lag'] for t in exp):.0f} working "
        f"minutes after the stall; chance a status had changed by "
        f"then {I.p_changed(max(ex[t.n]['lag'] for t in exp)):.0%} "
        f"(mean {I.TAU:.0f} working minutes between changes)"
    )


def s3():
    rule("3. five detectors: when each would have fired")
    rows = I.detectors()
    print(f"{'detector':<32}{'fires':>17}{'exposed':>8}{'spoiled':>8}")
    for r in rows:
        when = "never" if r["at"] is None else I.stamp(r["at"])
        print(
            f"{r['name']:<32}{when:>17}{r['exposed']:>8}"
            f"{r['spoiled']:>8}"
        )
    p = rows[2]
    print(
        f"the probe: budget {I.BUDGET[I.SOURCE]} min, every "
        f"{I.PROBE_EVERY} min; fires {p['lag']} min after the stall"
    )
    out(
        "exposed and spoiled are counted before the detector fires; "
        "the first two detectors read a process and a load, not the "
        "age of the newest event, and pass throughout."
    )


def s4():
    rule("4. the ladder and the policy")
    for n, name, what in I.LEVELS:
        print(f"  L{n} {name:<12}{what}")
    print()
    for sig, lv, scope, exit_, setter, lifter in I.POLICY:
        print(f"- {sig}")
        print(f"    L{lv}; {scope}")
        print(f"    set by {setter}")
        print(f"    exit: {exit_}")
        if lifter[0] == "automatic":
            print("    lifted automatically when the exit holds")
        else:
            c = f" with {lifter[1]}" if lifter[1] else ""
            print(f"    lifted by {lifter[0]}{c}")
    out(f"refused at L1 to L3: {', '.join(I.WRITES)}")
    print(f"policy digest {I.policy_digest()}")


def s5():
    rule("5. four designs over the same two days")
    print(
        f"{'design':<20}{'wrong':>6}{'stale':>6}{'asks':>5}{'over':>5}"
        f"{'man':>4}{'min':>6}{'$ ppl':>8}{'$ err':>7}"
    )
    for name, w in I.worlds().items():
        b = I.world_bill(w)
        print(
            f"{name:<20}{b['wrong']:>6}{b['stale_asks']:>6}"
            f"{b['asks']:>5}{b['over']:>5}{b['manual']:>4}"
            f"{b['minutes']:>6.0f}{b['people_usd']:>8.2f}"
            f"{b['wrong_usd']:>7.2f}"
        )
    out(
        "wrong: proposed writes on a stale status; stale: asks that "
        "reached a person with a stale summary and no warning; over: "
        f"asks beyond {I.CAP_DAY} a day ({I.REVIEWERS} reviewers at "
        f"{I.CAP_DAY // I.REVIEWERS}); man: runs sent to the manual "
        f"path; $ err prices wrong and stale at ${C.ERROR_USD:.2f} "
        "each, as if the scope were supervised."
    )
    print(
        f"each design starts when the probe fires or when the switch "
        f"was flipped,"
    )
    print(f"and ends {I.HOLD_DOWN} minutes after the table is fresh.")


def s6():
    rule("6. read-only and the queue")
    print(f"{'day':<12}{'asks':>6}{'at L2':>7}{'cap':>5}{'over':>6}")
    for d, n, all_, cap in I.read_only_queue():
        print(f"{str(d):<12}{n:>6}{all_:>7}{cap:>5}{all_ - cap:>6}")
    out(
        "read-only turns every proposal into an ask: on these days the "
        "reviewers could take about half of what it sends them, so a "
        "day at L2 is a day the desk falls behind unless the queue "
        "is ordered or more people review."
    )


def s7():
    rule("7. a suspect catalogue: read-only, not off")
    r = I.suspect_catalogue()
    d, m = I.EDIT
    print(f"reconcile before the edit: {r['differs'] or 'nothing'}")
    print(
        f"console edit {d} {I.hhmm(m)}: claims_notes added to "
        "the allowlist"
    )
    print(
        f"reconcile after: {r['differs_after']}; runs every "
        f"{I.RECONCILE_EVERY} min, finds it at {I.hhmm(r['found'])}"
    )
    print(
        f"runs that acted before it was found: {r['acted_unrecorded']}"
    )
    print(
        f"acts turned into asks at L2 until {I.hhmm(I.RECORD_FIXED)}: "
        f"{r['turned']} of the day's {r['day_runs']} runs"
    )
    out(
        "the reconcile says that the lane differs and not what or who; "
        "read-only keeps the answers and stops the writes until "
        "someone who may lift it has read the record."
    )


def s8():
    rule("8. recovery and the shadow reading")
    r = I.recovery()
    print(
        f"runs to replay: {r['exposed']} from the traces "
        f"(not the {r['naive']} of both days)"
    )
    print(
        f"  spoiled acts {r['spoiled_acts']}, spoiled asks "
        f"{r['spoiled_asks']}: asks reviewed again, "
        f"{r['rereview_min']:.0f} minutes"
    )
    lim = S.EXIT_THRESHOLDS["weekly_acted_wrong_share_max"]
    print(f"week 1 acted-and-wrong share (limit {lim:.0%}):")
    for label, kw in (
        ("stale runs read as wrong", {}),
        ("stale runs labelled, set aside", dict(drop=True)),
        ("had the feed not stopped", dict(count_spoiled=False)),
    ):
        w, n = I.week_reading(**kw)
        flag = "over" if w / n > lim else "within"
        print(f"  {label:<32}{w:>3} of {n:<3}{w / n:>6.1%}  {flag}")
    print("who may lift a level:")
    for who, concur, ok in I.lifts():
        c = f" with {concur}" if concur else ""
        print(f"  {who + c:<36}{'yes' if ok else 'no'}")


def s9():
    rule("9. what the two days cost")
    r = I.recovery()
    print(
        f"tokens, the 60 runs of both days   ${r['two_days_usd']:.4f}"
    )
    print(f"tokens, replaying the exposed runs ${r['replay_usd']:.4f}")
    b, s = r["wh_burst"], r["wh_spread"]
    print(
        f"warehouse for the replay's lookups, as a burst: "
        f"${b[0]:.2f} ({b[1]} wake)"
    )
    print(
        f"  the same lookups at the runs' own times: "
        f"${s[0]:.2f} ({s[1]} wakes)"
    )
    w = I.world_bill(I.worlds()["as it happened"])
    print(
        f"people, review of the two days as it happened "
        f"${w['people_usd']:.2f}"
    )
    two = [t for t in I.traffic() if t.day in (I.DAY, I.NEXT)]
    xs = sorted(C.run_usd(t) for t in two)
    p95 = xs[min(len(xs) - 1, int(0.95 * len(xs)))]
    lim = C.COST_CARD["run_usd_p95_max"]
    print(
        f"p95 dollars a run on the two days ${p95:.4f} (card ${lim:.4f})"
    )
    out(
        "the card's run limit is not crossed on either day: the card "
        "saw nothing, and the token meter read the stale days as "
        "ordinary ones."
    )


def s10():
    rule("10. the policy gate and the register")
    es = I.register43()
    rows = I.policy_rows(I.POLICY, es)
    print("the recorded policy:")
    for i, (n, ok, d) in enumerate(rows, 1):
        print(f"  {i} {'ok ' if ok else 'NO '}{n}")
    print("four broken policies, and the rows that refuse them:")
    bad = (
        (
            "read-only lets notes through",
            dict(refused={1: I.WRITES, 2: I.WRITES[1:], 3: I.WRITES}),
        ),
        (
            "a new tool reads an unbudgeted source",
            dict(reads=dict(I.READS, get_policy="policy_terms")),
        ),
        (
            "Ray Marchant alone lifts L1",
            dict(
                policy=((I.POLICY[0][:5] + (("Ray Marchant", ""),)),)
                + I.POLICY[1:]
            ),
        ),
        ("the policy as written, before line 34", dict(es=es[:33])),
    )
    for name, kw in bad:
        pol = kw.pop("policy", I.POLICY)
        e = kw.pop("es", es)
        rs = I.policy_rows(pol, e, **kw)
        no = [str(i + 1) for i, r in enumerate(rs) if not r[1]]
        print(f"  {name:<38} refused on {', '.join(no)}")
    print(f"\nregister: {len(es)} lines")
    for i, e in enumerate(es):
        if i >= 29:
            out(f"  {i + 1}: {e['kind']}", "      ")
    print(
        f"chain head {es[-1]['chain']}; chain intact: "
        f"{P.verify_chain(es) is None}"
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
