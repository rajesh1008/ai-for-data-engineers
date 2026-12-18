"""Chapter 39 lab: tracing and operating the claims-desk assistant. One
trace for each of Chapter 38's 600 shadow proposals; the weekly table
rebuilt from the traces; six alert rules tied to the exit gate's rows
and to the operating signals, with limits recorded under a digest before
the traces are read; the rules replayed over the shadow weeks and over
thirty streams of each of three kinds; slices of the traces that point
at where a run went wrong; daily seals that show a deleted span; a
paging table; and the register with a line for every change to an alert.

Run: python -m westbrook_kit.ch39
Sections: 1 one trace; 2 the weekly table from the traces; 3 the rules
and their digest; 4 the daily readings; 5 when each rule fires; 6 thirty
streams of three kinds; 7 slices; 8 seals; 9 paging and the register.
No model and no tracing service is run. The traces are synthetic, the
latencies, token counts and prices are assumed, and the drift and the
slow tool are planted. Assumptions: configs/ch39.yaml.
"""

import textwrap

from . import agenteval35 as G
from . import gates37 as P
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


def unread(f):
    """True, after saying so, if the rules refused to read."""
    if f is not None:
        return False
    out(
        "the rules will not read: the limits are "
        f"{T.rules_digest()}, recorded {T.RULES_DIGEST}"
    )
    return True


def d(x):
    return S.day(x)


def s1():
    rule("1. one trace")
    t = [x for x in T.traces() if x.stratum == "compound" and x.n > 3][
        0
    ]
    r = t.root
    print(
        f"trace {t.tid}, run {t.n}, {d(t.day)}, "
        f"{r.attrs['claims.task_type']}, {r.ms / 1000:.1f} s"
    )
    print(f"  {r.name}")
    for s in t.spans[1:]:
        extra = ""
        a = s.attrs
        if "gen_ai.tool.name" in a:
            extra = f"  retry {a['claims.retry.count']}"
        elif "gen_ai.usage.input_tokens" in a:
            extra = (
                f"  tokens {a['gen_ai.usage.input_tokens']}"
                f" in, {a['gen_ai.usage.output_tokens']} out"
            )
        elif "claims.decision" in a:
            extra = f"  {a['claims.decision']}, {a['claims.reason']}"
        print(f"    {s.name:<26}{s.ms:>6} ms  {s.status:<6}{extra}")
    print(f"  event on the root span: {t.events[0][1]}")
    print("\nattributes of the root span:")
    for k, v in r.attrs.items():
        print(f"  {k:<34}{v}")
    out(
        f"run {t.n}: {len(t.spans)} spans in all, "
        f"{t.tokens_in + t.tokens_out} tokens, "
        f"${t.dollars:.4f} at the assumed prices. The wrapper writes the "
        "trace, not the agent; the review arrives as an event on the "
        "root span, after the decision."
    )


def s2():
    rule("2. the weekly table, from the traces")
    trs = T.traces()
    tab = T.table_from(trs)
    wk = S.weekly()
    same = all(
        (tab[w]["n"], tab[w]["act"], tab[w]["right"], tab[w]["wrong"])
        == (c["n"], c["act"], c["right"], c["wrong"])
        for w, c in wk.items()
    )
    print(
        f"{'week':<6}{'props':>6}{'act':>5}{'right':>6}{'wrong':>6}"
        f"{'spans':>7}{'tokens':>9}{'$/run':>8}{'p50 s':>7}{'p95 s':>7}"
    )
    for w in (1, 2, 3, 4):
        q = [t for t in trs if t.week == w]
        ms = sorted(t.ms for t in q)
        print(
            f"{w:<6}{tab[w]['n']:>6}{tab[w]['act']:>5}"
            f"{tab[w]['right']:>6}{tab[w]['wrong']:>6}"
            f"{sum(len(t.spans) for t in q):>7}"
            f"{sum(t.tokens_in + t.tokens_out for t in q):>9}"
            f"{sum(t.dollars for t in q) / len(q):>8.4f}"
            f"{ms[len(ms) // 2] / 1000:>7.1f}"
            f"{T.p95(ms) / 1000:>7.1f}"
        )
    print(f"\nthe four rows match Chapter 38's weekly table: {same}")
    out(
        "act, right and wrong are rebuilt from two things in each trace: "
        "the decision on the root span and the review event. $/run is "
        "model tokens at the assumed prices (3 and 15 dollars a million "
        "tokens in and out), not the cost of a wrong effect or of asking "
        "a person, which Chapter 36 priced. The table says what happened "
        "in a week. It cannot say which step of a run did it."
    )


def s3():
    rule("3. the rules and their digest")
    out(
        f"limits written {d(T.RULES_WRITTEN)} 2028, the traces read "
        f"{d(T.RULES_READ)}; digest {T.rules_digest()} (recorded "
        f"{T.RULES_DIGEST})"
    )
    print(
        f"{'rule':<20}{'limit':>7} {'grain':<7}{'owner':<16}"
        f"{'shadow':<8}{'superv.':<8}run"
    )
    for r in T.RULES:
        sym = r.op
        print(
            f"{r.name:<20}{sym + str(r.limit):>7} {r.grain:<7}"
            f"{r.owner:<16}{r.sev['shadow']:<8}{r.sev['supervised']:<8}"
            f"{r.runbook}"
        )
    out(
        f"window rules read the last {T.WINDOW} working days, from the "
        f"{T.WARM}rd day, and must hold {T.RULE_LIMITS['hold_days']} "
        "days running"
    )
    print("\nwhich exit-gate row each rule stands beside:")
    for r in T.RULES:
        out(f"  {r.name}: {r.reads}", ind="      ")
    qa_ = T.quiet_agreement()
    pct = lambda q: qa_[int(q * (len(qa_) - 1))]
    out(
        f"five-day agreement on 30 quiet streams ({len(qa_)} readings): "
        f"mean {sum(qa_) / len(qa_):.3f}, 1st percentile {pct(0.01):.3f}, "
        f"5th {pct(0.05):.3f}; below 0.85 on "
        f"{sum(v < 0.85 for v in qa_) / len(qa_):.0%} of readings, below "
        f"0.80 on {sum(v < 0.80 for v in qa_) / len(qa_):.0%}"
    )
    th = dict(T.RULE_LIMITS, agreement_min=0.85)
    w = T.evaluate(T.traces(), th)
    out(
        "the gate's own limit for agreement, 0.85, put into the rule "
        "instead of 0.80: digest "
        f"{T.rules_digest(th)}, and the rules say "
        f"{'nothing' if w is None else 'something'}: they will not read "
        "under a limit that was not recorded."
    )


def s4():
    rule("4. the daily readings")
    sig = T.daily(T.traces())
    sd = T.day_only(T.traces())
    print(
        f"{'day':<11}{'mix':>6}{'agree':>7}{'a-wrong':>8}{'conf':>6}"
        f"{'p95 s':>7}{'retry':>7}  flags"
    )
    f = T.evaluate(T.traces())
    if unread(f):
        return
    for day, s in sig.items():
        if s is None:
            print(f"{d(day):<11}{'(window not yet full)':>40}")
            continue
        flags = [r.name.split()[0] for r in T.RULES if day in f[r.name]]
        print(
            f"{d(day):<11}{s['mix_shift']:>6.3f}{s['agreement']:>7.3f}"
            f"{s['acted_wrong']:>8.3f}{s['conf']:>6.3f}"
            f"{sd[day]['p95_ms'] / 1000:>7.1f}"
            f"{sd[day]['retry_share']:>7.3f}  {','.join(flags)}"
        )
    out(
        "mix, agree and a-wrong are over the last five working days, "
        "conf is the same window's mean stated confidence; p95 and retry "
        "are of the day alone. Drift starts Mon 8 May; the claims tool "
        "is slow on Thu 11 May, six hours."
    )
    out(
        "the mean confidence is 0.912 to 0.930 throughout. It is the one "
        "column that cannot see the drift, and no rule reads it."
    )


def s5():
    rule("5. when each rule fires")
    trs = T.traces()
    f = T.evaluate(trs)
    if unread(f):
        return
    print(f"{'rule':<26}{'first day':<12}{'days':>5}")
    for r in T.RULES:
        ds = f[r.name]
        print(
            f"{r.name:<26}{(d(ds[0]) if ds else '-'):<12}{len(ds):>5}"
        )
    aw = T.first_fire(f, "acted and wrong")
    ms = T.first_fire(f, "mix shift")
    wk3 = S.START + S.dt.timedelta(days=18)

    def when(x):
        if x is None:
            return "never fires"
        n = T.working_days_between(S.DRIFT_FROM, x)
        return f"first fires {d(x)}, {n} working days in"

    out(
        f"drift began {d(S.DRIFT_FROM)}. Acted and wrong {when(aw)}; "
        f"mix shift {when(ms)}. Week 3 of the table closes {d(wk3)}, "
        "the day the table could first have shown the wrong runs, so on "
        "this stream the first rule gains no day over the table; the mix "
        "rule fires in week 4, as the table's mix column did."
    )
    t = S.weekly()[3]
    print(
        f"\nweek 3 of the table: acted wrong {t['wrong']} of "
        f"{t['right'] + t['wrong']}"
    )
    out(
        "the agreement rule never fires on this stream, and the "
        "slow-run and retry rules fire on the day the tool is slow and "
        "on no other. A rule that stays silent on the lab's drift is "
        "still in the table of rules; section 6 says how often it speaks "
        "when it should."
    )


def _study(kind, base):
    return T.rule_study(kind, base_seed=base)


def s6():
    rule("6. thirty streams of three kinds")
    out(
        "tuned on streams 391 to 420 (the agreement limit and the days "
        "to hold were set there); read on 431 to 460, which no limit has "
        "seen. 'delay' is the median working days from 8 May to a "
        "rule's first fire on a drifted stream."
    )
    q, h, dr = (
        _study("quiet", 431),
        _study("shift", 431),
        _study("drift", 431),
    )
    if unread(q):
        return
    print(
        f"\n{'rule':<26}{'quiet':>6}{'shift':>6}{'early':>6}"
        f"{'drift':>6}{'delay':>6}"
    )
    ops = ("slow runs", "tool retries")
    for r in T.RULES:
        n = r.name
        dl = T.median_delay(dr[n]["first"]) if dr[n]["first"] else None
        print(
            f"{n:<26}{q[n]['streams']:>6}"
            f"{('-' if n in ops else h[n]['hit']):>6}"
            f"{('-' if n in ops else dr[n]['early']):>6}"
            f"{('-' if n in ops else dr[n]['hit']):>6}"
            f"{('-' if dl is None or n in ops else f'{dl:g}'):>6}"
        )
    out(
        "columns: quiet = streams with no drift, no shift and no slow "
        "tool, on which the rule fires; shift = streams with the mix "
        "shifted and no drift; early = drifted streams on which it "
        "fired before 8 May; drift = streams with the lab's drift and "
        "shift on which it fired from 8 May. The two operating rules "
        "are about the slow day, not the drift, so their delay is blank."
    )
    qt = _study("quiet", 391)
    anyq = lambda st: sum(
        any(st[r.name]["lists"][i] for r in T.RULES) for i in range(30)
    )
    out(
        f"streams with any rule firing, of 30 quiet: {anyq(qt)} on the "
        f"tuning set, {anyq(q)} on the read set"
    )
    tp = dr["acted and wrong"]["hit"]
    fp = q["acted and wrong"]["streams"]
    pr = tp / max(1, tp + fp)
    out(
        "acted and wrong, at the stream level (a stream counts once): "
        f"it fires on {tp} of 30 drifted streams and {fp} of 30 quiet "
        f"ones, a precision of {pr:.2f} and a recall of {tp / 30:.2f} "
        "in the sense of the SRE workbook's four parameters, with "
        "detection and reset time left to the delay column."
    )
    exact = sum(
        dr[n]["lists"][i] == [T.OPS_DAY] for n in ops for i in range(30)
    )
    out(
        f"the two operating rules fire on {d(T.OPS_DAY)} and on no other "
        f"day in {exact} of 60 stream-rule pairs (30 streams, 2 rules)."
    )
    sh = S.exit_gate
    rows = 0
    mixonly = 0
    for ps in T.stream_set("shift", 30, 431):
        r, _ = sh(ps)
        bad = [lab for lab, _, ok in r if not ok]
        rows += bool(bad)
        mixonly += bad == ["largest weekly shift of the task mix"]
    out(
        f"read as the exit gate would, the shift-only streams are "
        f"refused on {rows} of 30, and on the mix row alone on "
        f"{mixonly}. Mix shift without a wrong run is common enough in "
        "this lab to refuse an exit by itself."
    )


def s7():
    rule("7. slices")
    trs = T.traces()
    rows = T.slice_wrong(trs)
    out(
        "wrong runs of note and status from Mon 8 May, by the schema "
        "version carried by the claim lookup:"
    )
    print(
        f"  {'type':<8}{'schema':<8}{'runs':>5}{'wrong':>6}{'share':>7}"
    )
    for (st, v), (n, w) in sorted(rows.items()):
        print(f"  {st:<8}{v:<8}{n:>5}{w:>6}{w / n:>7.3f}")
    tot = {}
    for (st, v), (n, w) in rows.items():
        c = tot.setdefault(v, [0, 0])
        c[0] += n
        c[1] += w
    for v, (n, w) in sorted(tot.items()):
        print(f"  both    {v:<8}{n:>5}{w:>6}{w / n:>7.3f}")
    out(
        "a dash is a run with no claim lookup, so no label. The lab "
        "gives schema 2 to every flipped run that looks a claim up, and "
        "to one right run in five of the two types, which is an "
        "assumption: a real attribute would be found, not planted, and "
        "might not exist. The slice points; it does not prove a cause."
    )
    print(f"\ntool spans on {d(T.OPS_DAY)}:")
    print(f"  {'tool':<18}{'calls':>6}{'retried':>9}{'median ms':>11}")
    for k, (n, rt, md) in sorted(T.slice_tool(trs).items()):
        print(f"  {k:<18}{n:>6}{rt:>9.3f}{md:>11.0f}")
    slow, ns = T.wrong_share(
        trs,
        lambda t: t.day == T.OPS_DAY
        and T.OPS_FROM <= (t.n - 1) % S.PER_DAY <= T.OPS_TO,
    )
    rest, nr = T.wrong_share(
        trs,
        lambda t: t.day != T.OPS_DAY and t.day < S.DRIFT_FROM,
    )
    out(
        "the slow day is one tool, and the table of tools says which. "
        f"The {ns} runs in the slow window were wrong {slow:.3f} of the "
        f"time, against {rest:.3f} over the {nr} runs before the drift: "
        "twelve runs are too few to say more than that nothing stands out."
    )


def s8():
    rule("8. seals")
    trs = T.traces()
    sl = T.seals(trs)
    print(f"sealed {d(T.SEALED_ON)}: {len(sl)} lines, one a day")
    for e in sl[:3] + sl[-2:]:
        print(
            f"  {e['day']}  {e['traces']:>3} traces {e['spans']:>4} spans"
            f"  {e['hash']}  {e['chain']}"
        )
    bad = T.drop_span(trs, 100, "claims.check")
    i = T.first_broken_seal(bad, sl)
    day = sl[i]["day"]
    print(
        f"\nthe check span removed from run 100: first broken line "
        f"{i + 1}, {day}"
    )
    t100 = [x for x in trs if x.n == 100][0]
    out(
        f"run 100 is on {d(t100.day)}; the seal for that day and every "
        "later day no longer matches, so the deletion shows. The seals "
        "are written by the wrapper, outside the agent's reach. If the "
        "agent could write to its own trace it could remove this span "
        "and the line would not tell us."
    )
    same = T.first_broken_seal(trs, sl)
    print(f"unchanged traces: first broken line {same}")


def s9():
    rule("9. paging and the register")
    f = T.evaluate(T.traces())
    if unread(f):
        return
    for scope in T.SCOPES:
        print(f"\nscope {scope}:")
        print(f"  {'rule':<26}{'sev':<8}{'owner':<16}{'then':<16}run")
        for n, sev, own, esc, rb, _lim in T.paging_table(scope):
            print(f"  {n:<26}{sev:<8}{own:<16}{esc:<16}{rb}")
        pg, tk = T.page_days(f, scope)
        print(
            f"  on the shadow weeks: {len(pg)} days with a page, "
            f"{len(tk)} days with a ticket only"
        )
    out(f"pages go out {T.PAGE_HOURS}; outside them they wait.")
    es = T.register39()
    print(f"\n{'#':<3}{'gate':<5}{'recorded':<12}{'kind':<40}chain")
    for i, e in enumerate(es[-4:], len(es) - 3):
        print(
            f"{i:<3}{e['gate']:<5}{d(e['recorded']):<12}"
            f"{e['kind'][:38]:<40}{e['chain']}"
        )
    print(
        f"\nlines {len(es)}; chain intact: {P.verify_chain(es) is None}"
    )
    for e in es[-2:]:
        out(f"  {e['kind']}", ind="      ")
    print(
        f"digest of the alert limits on line {len(es) - 2}: "
        f"{es[-3]['digest']}"
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
