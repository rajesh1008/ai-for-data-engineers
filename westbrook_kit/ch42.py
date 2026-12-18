"""Chapter 42 lab: what the claims-desk assistant costs. The meter of
the tokens; a prompt cache with a minimum length and a lifetime; the
bytes a query shape is billed for and a per-second warehouse billed for
the same cadence; the cost of a validated field under seven
strategies; a claim all in, against the handler it helps; the bill for
a migration; where the time goes; and a cost card, a six-row gate and
the register's lines 25 to 29.

Run: python -m westbrook_kit.ch42
Sections: 1 the meter; 2 the cache; 3 the scans; 4 the validated
field; 5 a claim, all in; 6 a migration; 7 where the time goes; 8 the
cost card, the gate and the register.
Nothing is billed and no model or warehouse is called. The traffic is
synthetic; every price, multiplier, scale, minute and limit is
assumed. Assumptions: configs/ch42.yaml.
"""

import statistics
import textwrap

from . import cost42 as C
from . import deterministic as D
from . import gates37 as P
from . import release40 as R
from . import surface41 as V
from . import trace39 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


EW = (0, 1, 2.5, 5, 10)


def s1():
    rule("1. the meter: what a run costs in tokens")
    trs = C.traffic()
    led = C.ledger(trs)
    tot = sum(C.run_usd(t) for t in trs)
    print(f"runs {len(trs)}; days 20; model {R.M2['model']}")
    print(
        f"price card: ${T.PRICE_IN:.2f} in, ${T.PRICE_OUT:.2f} out "
        "per million tokens"
    )
    print(
        f"{'stratum':<10}{'runs':>5}{'in':>8}{'out':>6}{'$ a run':>10}"
    )
    for k, v in led.items():
        print(
            f"{k:<10}{v['runs']:>5}{v['tin']:>8.0f}{v['tout']:>6.0f}"
            f"{v['usd']:>10.4f}"
        )
    ti = statistics.mean(t.tokens_in for t in trs)
    to = statistics.mean(t.tokens_out for t in trs)
    out(
        f"the gateway's meter: {sum(t.tokens_in for t in trs):,} tokens "
        f"in and {sum(t.tokens_out for t in trs):,} out in 20 days"
    )
    ts, ds = C.split(trs)
    out(
        f"mean run: {ti:,.0f} tokens in, {to:,.0f} out, "
        f"${tot / len(trs):.4f}; twenty days ${tot:.2f}, "
        f"${tot / 20:.2f} a working day"
    )
    out(f"output is {ts:.1%} of the tokens and {ds:.1%} of the dollars")
    calls = [len(C.chat_spans(t)) for t in trs]
    print(
        f"model calls a run: mean {statistics.mean(calls):.2f}, "
        f"most {max(calls)}; 2,300 calls in all"
    )


def s2():
    rule("2. the cache: a minimum length and a lifetime")
    trs = C.traffic()
    base = C.cache_study(trs)
    print(
        f"{'prefix':<22}{'min':>6}{'ttl':>6}{'elig':>6}{'hits':>6}"
        f"{'writes':>7}{'$ 20 days':>10}"
    )
    for add, label in (
        (0, "today, 280 tokens"),
        (C.V8_ADD, "v8, 1,180"),
    ):
        for ttl in (None, 5, 60):
            for mn in (512, 1024, 2048):
                if add == 0 and mn != 1024:
                    continue
                r = C.cache_study(trs, add, ttl, mn)
                print(
                    f"{label:<22}{mn:>6}{str(ttl or 'none'):>6}"
                    f"{r['eligible']:>6}{r['hits']:>6}{r['writes']:>7}"
                    f"{r['usd']:>10.2f}"
                )
    v8 = C.cache_study(trs, C.V8_ADD)
    v60 = C.cache_study(trs, C.V8_ADD, 60, 1024)
    out(
        f"today: ${base['usd']:.2f}. v8 uncached: ${v8['usd']:.2f} "
        f"({v8['usd'] / base['usd'] - 1:+.0%}); v8 with a 60-minute "
        f"entry: ${v60['usd']:.2f} ({v60['usd'] / base['usd'] - 1:+.0%})"
    )
    print(
        "reads that repay one write: "
        f"{C.reads_to_repay(5):.2f} (5 min), "
        f"{C.reads_to_repay(60):.2f} (60 min)"
    )


def s3():
    rule("3. the scans: bytes billed and seconds billed")
    w = C.widths()
    out(
        "fixture rows: "
        + ", ".join(f"{k} {v['rows']:,}" for k, v in w.items())
        + f"; scale x{C.SCALE:,}"
    )
    print(f"{'query shape':<42}{'MiB':>8}{'$ per 1000':>12}")
    for s in C.SHAPES:
        b = C.bytes_billed(s, w)
        print(
            f"{s[0]:<42}{b / 2**20:>8.1f}"
            f"{C.scan_usd(b) * 1000:>12.3f}"
        )
    out(
        f"a fortnight is {C.window_share():.1%} of the loads; "
        f"the least billed is {C.MIN_BILLED / 2**20:.1f} MiB a table"
    )
    for name, mix in (
        ("found in the log", C.FOUND),
        ("fixed", C.FIXED),
    ):
        b = C.mix_bytes(mix, w)
        print(
            f"{name:<17} {b / 2**30:>6.2f} GiB a day, "
            f"${C.scan_usd(b):.4f} a day"
        )
    trs = C.traffic()
    times = sorted(
        R.start_minute(t) + (s.start_ms - t.root.start_ms) / 60000
        for t in trs
        if t.day == trs[0].day
        for s in t.tools
        if s.attrs["gen_ai.tool.name"] == "get_claim"
    )
    usd, wakes, secs = C.warehouse_usd(times)
    burst = [times[0] + i * 0.1 for i in range(len(times))]
    u2, w2, s2_ = C.warehouse_usd(burst)
    out(
        f"per-second warehouse, {len(times)} lookups at the run times: "
        f"{wakes} resumes, {secs:,.0f} s billed, ${usd:.2f}"
    )
    out(
        f"the same {len(burst)} lookups in one burst: {w2} resume, "
        f"{s2_:,.0f} s billed, ${u2:.2f}"
    )


def s4():
    rule("4. the validated field: one month of receipts")
    st = C.strategies()
    n = st["person only"]["fields"]
    print(
        f"{'strategy':<33}{'$':>7}{'a field':>9}{'correct':>9}"
        f"{'wrong':>6}{'all-in':>8}"
    )
    for k, r in st.items():
        b = C.field_bill(r)
        print(
            f"{k:<33}{b['usd']:>7.2f}{b['per_field']:>9.5f}"
            f"{b['per_correct']:>9.5f}{b['wrong']:>6}"
            f"{b['all_in']:>8.4f}"
        )
    out(
        f"fields {n:,}; a wrong accepted field is assumed to cost "
        f"${C.ERROR_USD:.2f}; the all-in column adds it"
    )
    cas, p1 = st["rules, model, validators"], st["rules, then a person"]
    be = (C.field_bill(p1)["usd"] - C.field_bill(cas)["usd"]) / (
        cas["wrong"] - p1["wrong"]
    )
    out(
        "rules then a person and rules, model and validators cost the "
        f"same all in when a wrong field costs ${be:.2f}; above that, "
        "the person is cheaper"
    )
    print(
        f"{'a wrong field costs':<28}"
        + "".join(f"{e:>8.2f}" for e in EW)
    )
    for k in (
        "rules, then a person",
        "model, then validators",
        "rules, model, validators",
    ):
        row = [C.field_bill(st[k], err=e)["all_in"] for e in EW]
        print(f"{k:<28}" + "".join(f"{x:>8.4f}" for x in row))
    print("\nthe model calls of rules, model, validators, by card:")
    r = st["rules, model, validators"]
    for tier in ("top tier", "middle tier", "small tier"):
        for batch in (False, True):
            b = C.field_bill(r, tier, batch)
            print(
                f"  {tier:<12}{'batch' if batch else 'live ':<7}"
                f"model ${b['model']:>6.2f}  total ${b['usd']:>6.2f}"
            )
    mid = C.field_bill(r)
    sml = C.field_bill(r, "small tier")
    out(
        f"the model is ${mid['model']:.2f} of ${mid['usd']:.2f}; the "
        f"people who check the {r['held']} held fields are "
        f"${mid['person']:.2f}. Moving to the small tier saves "
        f"${mid['model'] - sml['model']:.2f} and can afford "
        f"{(mid['model'] - sml['model']) / C.ERROR_USD:.1f} more wrong "
        "fields in 5,000 before it costs more."
    )


def s5():
    rule("5. a claim, all in, against the handler it helps")
    trs = C.traffic()
    rate = D.PERSON["usd_per_hour"]
    rows = [C.claim_usd(t) for t in trs]
    man = C.manual_usd()
    print(
        f"manual: {C.MANUAL_MIN:.0f} min at ${rate:.2f} an hour = "
        f"${man:.2f} a claim"
    )
    print(f"{'ledger':<28}{'$ a claim':>10}{'share':>8}")
    tot = statistics.mean(r["total"] for r in rows)
    for k in ("tokens", "review", "rework"):
        v = statistics.mean(r[k] for r in rows)
        print(f"{k:<28}{v:>10.4f}{v / tot:>8.1%}")
    print(f"{'assisted, all in':<28}{tot:>10.4f}{1:>8.1%}")
    wrong = sum(not t.good for t in trs)
    out(
        f"assisted costs {tot / man:.0%} of manual; {wrong} of "
        f"{len(trs)} proposals ({wrong / len(trs):.1%}) were wrong"
    )
    be = C.break_even_wrong_share(trs)
    out(
        f"the assistant costs as much as the handler alone when "
        f"{be:.1%} of its proposals are wrong; the stream has "
        f"{wrong / len(trs):.1%}"
    )
    for d in ("act", "ask"):
        sel = [t for t in trs if t.decision == d]
        print(
            f"decision {d}: {len(sel)} runs, "
            f"${statistics.mean(C.claim_usd(t)['total'] for t in sel):.4f}"
            " a claim"
        )
    print("\na working day of 30 runs, in dollars:")
    cache = C.cache_study(trs)
    w = C.widths()
    nlook = C.lookups_a_day(trs)
    day = {
        "tokens": cache["usd"] / 20,
        "scans, per TiB": C.scan_usd(C.mix_bytes(C.FIXED, w, trs)),
        "people, assisted": 30 * tot,
        "people, manual": 30 * man,
    }
    for k, v in day.items():
        print(f"  {k:<20}{v:>10.4f}")
    out(
        f"tokens are {day['tokens'] / (day['tokens'] + day['people, assisted']):.2%}"
        " of the assisted day"
    )
    print(
        f"  (lookups a day {nlook}; review cap "
        f"{V.REVIEW_CAP} a handler)"
    )


def s6():
    rule("6. a migration: what it costs and who pays")
    trs = C.traffic()
    e = C.re_embed()
    eb = C.re_embed(batch=True)
    out(
        "re-embedding: 48,000 chunks x 190 tokens = "
        f"{e['tokens'] / 1e6:.2f}M tokens, {e['hours']:.2f} hours at "
        "2M an hour"
    )
    print(
        f"  live ${e['usd']:.2f}; batch ${eb['usd']:.2f} "
        "(half price, results within a day)"
    )
    mb = C.replay_usd(trs)
    ma = C.replay_usd(trs, "claims-model-a@2028-02")
    print(
        f"replay of the twenty days: model a ${ma:.2f}, "
        f"model b ${mb:.2f} ({mb / ma - 1:+.0%})"
    )
    handler = rate = D.PERSON["usd_per_hour"]
    rev = 600 * 3.0 / 60 * rate
    out(
        "a handler reviews the replay: if every run were re-read for "
        f"3 min, 600 runs = ${rev:,.2f}"
    )
    on = "2028-06-26"
    print(
        "model                   days left 26 Jun  fails the gate from"
    )
    for m in ("claims-model-a@2028-02", V.EMBED_OLD):
        print(
            f"{m:<24}{V.days_left(m, on):>9}        "
            f"{V.stale_after(m)}"
        )
    out(
        f"a replay on model a is ${ma:.2f} and its review ${rev:,.2f}: "
        f"{rev / ma:.0f} times the tokens. The embedding bill is "
        f"${e['usd']:.2f}"
    )
    print("line item                 owner")
    for k, v in (
        ("embedding tokens", "Carmen Figueroa (catalogue)"),
        ("replay tokens", "Erik Lundgren (platform)"),
        ("replay review time", "Kasia Dziedzic (claims desk)"),
    ):
        print(f"{k:<26}{v}")


def s7():
    rule("7. where the time goes")
    trs = C.traffic()
    cand = R.release_stream()[1]
    a, b = C.latency(trs), C.latency(cand)
    lim = R.M2["limits"]["p95_ms_max"]
    print(
        f"{'':<14}{'p50':>8}{'p95':>8}{'mean':>8}{'model':>8}{'tools':>8}"
    )
    for k, v in (("M2 control", a), ("M3 candidate", b)):
        print(
            f"{k:<14}{v['p50']:>8.0f}{v['p95']:>8.0f}{v['mean']:>8.0f}"
            f"{v['chat']:>8.0f}{v['tool']:>8.0f}"
        )
    out(
        f"model calls are {a['chat'] / a['mean']:.0%} of a run's time and "
        f"tools {a['tool'] / a['mean']:.0%}; the gate's p95 limit is "
        f"{lim:,} ms (manifest M2)"
    )
    print(
        f"runs in flight, mean across a day: {C.concurrency(trs):.4f}"
    )
    seq = statistics.mean(
        sum(s.ms for s in t.spans[1:] if s.name != "claims.decide")
        for t in trs
    )
    out(
        f"the spans of a run are sequential: their sum is "
        f"{seq:,.0f} ms against a mean of {a['mean']:,.0f} ms"
    )


def s8():
    rule("8. the cost card, the gate and the register")
    es = C.register42()
    print(f"cost card digest {C.card_digest()}")
    for k, v in C.COST_CARD.items():
        v = (
            ", ".join(x.split("@")[0][7:] for x in v)
            if k == "priced_routes"
            else v
        )
        print(f"  {k:<17}{v}  ({C.AUTHORITY42.get(k)})")
    cases = (
        ("baseline: today's prompt, fixed queries", {}),
        ("prompt v8, no cache", dict(add=C.V8_ADD)),
        ("prompt v8, 60-minute cache", dict(add=C.V8_ADD, ttl=60)),
        ("queries as found in the log", dict(mix=C.FOUND)),
        ("an unpriced route", dict(model="claims-model-c@2028-09")),
        ("model, no validators", dict(strategy="model, no validators")),
    )
    st = C.strategies()
    print()
    for name, kw in cases:
        w = C.world(strat=st, **kw)
        rows = C.gate_rows(C.COST_CARD, w, es)
        bad = [i + 1 for i, r in enumerate(rows) if not r[1]]
        print(
            f"{name:<42} {'passes' if not bad else 'refused: rows ' + str(bad)}"
        )
    w = C.world(strat=st)
    print("\nrows for the baseline:")
    for i, (n, ok, d) in enumerate(C.gate_rows(C.COST_CARD, w, es), 1):
        print(f"  {i} {'ok ' if ok else 'NO '}{n}")
        out(d, "        ")
    edited = dict(C.COST_CARD, scan_gib_day_max=8.0)
    rows = C.gate_rows(edited, w, es)
    out(
        "a hand edit of the scan limit (2 to 8 GiB): row 6 "
        f"{'ok' if rows[5][1] else 'refuses'}; digest "
        f"{C.card_digest(edited)} is not on the register"
    )
    print(f"\nregister: {len(es)} lines")
    for i, e in enumerate(es):
        if i >= 24:
            print(f"  {i + 1}: {e['kind']}")
    print(
        f"chain head {es[-1]['chain']}; chain intact: "
        f"{P.verify_chain(es) is None}"
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8):
        f()


if __name__ == "__main__":
    main()
