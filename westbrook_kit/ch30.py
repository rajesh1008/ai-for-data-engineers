"""Chapter 30 lab: freshness before the figure. Four nightly feeds into
the Westbrook warehouse and one derived table, ninety-one days of
invented history with twelve planted incidents, a contract and monitors
per feed, a replay that sets the thresholds, a gate beside the Chapter
29 result checks, and a count of figures served during a breach.

Run: python -m westbrook_kit.ch30
Sections: 1 the feeds and what is planted; 2 five kinds of freshness
for one stall; 3 the contract and which monitor sees what; 4 the replay
that sets the thresholds; 5 what a stall does to a figure; 6 a derived
table inherits staleness; 7 the gate and the count that must read zero;
8 alerts: ticks, episodes and pages; 9 one answer in full.
No model is called; every row and every incident is invented.
Assumptions: configs/ch30.yaml.
"""

import datetime as dt
import textwrap
from dataclasses import replace
from functools import lru_cache

from . import fresh30 as F
from . import sqlgov as Q

HEAD = {"watermark": "wmark"}


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(
        textwrap.fill(
            s, 72, subsequent_indent="    ", break_on_hyphens=False
        )
    )


@lru_cache(maxsize=None)
def world(null_window=F.NULL_WINDOW):
    """History without and with the holiday calendar, and its
    incidents."""
    h, inc = F.make_history(null_window=null_window)
    hc, incc = F.make_history(
        calendar=F.HOLIDAY, null_window=null_window
    )
    return h, inc, hc, incc


@lru_cache(maxsize=None)
def contracts():
    h, inc, _, _ = world()
    return F.chosen_contracts(h, inc)


@lru_cache(maxsize=None)
def board_cal(monitors=F.MONITORS):
    _, _, hc, _ = world()
    cs = {
        f: replace(c, monitors=monitors) for f, c in contracts().items()
    }
    return F.Board(hc, cs)


@lru_cache(maxsize=None)
def data():
    return Q.make_data()


def mins(x):
    return "-" if x is None else f"{x:.0f}"


def s1():
    rule("1. the feeds and what is planted")
    h, inc, _, _ = world()
    out(
        f"Four nightly feeds into the warehouse for {F.DAYS} days from "
        f"{F.D0}, one batch a day each. A batch carries the events "
        "of the day before; its watermark is the newest event time it "
        "holds."
    )
    print(
        f"{'feed':<8}{'due':>6}{'rows (Tue)':>12}{'noise':>7}"
        f"{'slow arrivals':>15}  owner"
    )
    for f, c in F.FEEDS.items():
        slow = sum(
            1
            for b in h[f]
            if (b.arrival - b.due).total_seconds() / 60 > 30
            and not b.kind
        )
        print(
            f"{f:<8}{c['due'][0]:>3}:{c['due'][1]:02d}{c['base']:>12,}"
            f"{c['noise']:>7.2f}{slow:>15}  {c['owner']}"
        )
    out(
        "Slow arrivals are batches more than 30 minutes after the due "
        "time that are not planted incidents."
    )
    print(
        f"\n{'feed':<8}{'kind':<11}{'first day':<12}{'days':>5}"
        f"{'breach from':>18}{'hours':>7}"
    )
    for x in inc:
        print(
            f"{x.feed:<8}{x.kind:<11}{x.first!s:<12}{x.days:>5}"
            f"{F.stamp(x.start):>18}{F.hours(x.start, x.end):>7.1f}"
        )
    tot = {}
    for x in inc:
        tot[x.feed] = tot.get(x.feed, 0) + F.hours(x.start, x.end)
    out(
        "Hours in breach: "
        + ", ".join(f"{f} {v:.0f}" for f, v in tot.items())
        + f", of {F.DAYS * 24} hours in the history."
    )


def s2():
    rule("2. five kinds of freshness, for one stall")
    h, inc, _, _ = world()
    sc = F.scorecard_batches(h)
    rows = []
    for label, t in (
        ("a clean morning", dt.datetime(2027, 10, 18, 9, 0)),
        ("day 3 of the stall", dt.datetime(2027, 10, 21, 9, 0)),
    ):
        b = [x for x in h["loads"] if x.arrival <= t][-1]
        s = [x for x in sc if x.arrival <= t][-1]
        exp = b.rows / b.ratio if b.ratio else float("nan")
        rows.append(
            (
                label,
                [
                    ("job status", b.status),
                    (
                        "arrival vs due (min)",
                        f"{(b.arrival - b.due).total_seconds() / 60:+.0f}",
                    ),
                    ("rows vs expected", f"{b.rows:,} vs {exp:,.0f}"),
                    (
                        "event-time lag (h)",
                        f"{F.hours(b.wm, t):.0f}",
                    ),
                    (
                        "lag to the source (h)",
                        f"{F.hours(b.wm, b.source_max):.0f}",
                    ),
                    (
                        "scorecard build / its lag (h)",
                        f"{s.status} / {F.hours(s.wm, t):.0f}",
                    ),
                ],
            )
        )
    print("loads, as seen at 09:00 on two mornings")
    print(f"{'':<30}{rows[0][0]:>20}{rows[1][0]:>20}")
    for i in range(6):
        print(
            f"{rows[0][1][i][0]:<30}{rows[0][1][i][1]:>20}"
            f"{rows[1][1][i][1]:>20}"
        )
    out(
        "On day 3 the job succeeded, arrived on time and brought the "
        "usual number of rows. Only the lags that read event time "
        "show it, and the scorecard built from loads reports a "
        "successful build."
    )


def monitor_board(hist, m):
    cs = {f: replace(c, monitors=(m,)) for f, c in contracts().items()}
    return F.Board(hist, cs)


def s3():
    rule("3. the contract, and which monitor sees what")
    h, inc, _, _ = world()
    cs = contracts()
    print(
        f"{'feed':<8}{'owner':<16}{'due':>6}{'grace':>7}"
        f"{'late err':>9}{'lag warn':>9}{'lag err':>8}{'band':>6}"
    )
    for f, c in cs.items():
        print(
            f"{f:<8}{c.owner:<16}{c.due[0]:>3}:{c.due[1]:02d}"
            f"{c.grace:>6}m{c.late_error:>8}m{c.wm_warn:>8.0f}h"
            f"{c.wm_error:>7.0f}h{c.band:>6.2f}"
        )
    out(
        "Chosen on the first 61 days (section 4). Volume warns beyond "
        "the band and errors beyond twice it; null rate errors above "
        "three times the median of the last 14 batches and above 2%."
    )
    boards = {m: monitor_board(h, m) for m in F.MONITORS}
    print(
        f"\n{'incident (minutes to flag)':<26}"
        + "".join(f"{HEAD.get(m, m):>9}" for m in F.MONITORS)
    )
    for x in inc:
        cells = []
        for m in F.MONITORS:
            b = boards[m]
            first = None
            for t, (lvl, _) in zip(b.t, b.state[x.feed]):
                if x.start <= t < x.end and lvl:
                    first = t
                    break
            cells.append(
                "-"
                if first is None
                else f"{(first - x.start).total_seconds() / 60:.0f}"
            )
        tag = f"{x.feed} {x.kind} {x.first.strftime('%d %b')}"
        print(f"{tag:<26}" + "".join(f"{c:>9}" for c in cells))
    seen = {m: 0 for m in F.MONITORS}
    for x in inc:
        for m in F.MONITORS:
            b = boards[m]
            if any(
                lvl
                for t, (lvl, _) in zip(b.t, b.state[x.feed])
                if x.start <= t < x.end
            ):
                seen[m] += 1
    print(
        f"{'incidents seen (of 12)':<26}"
        + "".join(f"{seen[m]:>9}" for m in F.MONITORS)
    )
    out(
        "wmark is the watermark monitor. A dash is an incident the "
        "monitor alone never flags. Delays "
        "run from the planted breach start to the first half hour "
        "that carries a flag, so a grace of 45 minutes reads 60."
    )


def s4():
    rule("4. the replay that sets the thresholds")
    h, inc, hc, incc = world()
    out(
        "Thresholds are chosen on the first 61 days (to 31 October) "
        "and judged on the last 30. A false episode is a run of flagged "
        "half hours that overlaps no planted breach; a missed incident "
        "is one no flagged half hour overlaps."
    )
    print("\narrival: grace after the due time (late and missing)")
    print(f"{'grace':>7}{'false':>7}{'missed':>8}{'delay (min)':>13}")
    for g, fa, mi, de in F.sweep_grace(h, inc):
        print(f"{g:>6}m{fa:>7}{mi:>8}{mins(de):>13}")
    print("\nwatermark: hours of event-time lag before a warning")
    print(f"{'hours':>7}{'false':>7}{'missed':>8}{'delay (min)':>13}")
    for w, fa, mi, de in F.sweep_wm(h, inc):
        print(f"{w:>7.0f}{fa:>7}{mi:>8}{mins(de):>13}")
    print("\nvolume: false episodes by band, first 61 days")
    print(f"{'band':>7}" + "".join(f"{f:>9}" for f in F.FEEDS))
    sw = {f: F.sweep_band(h, inc, f) for f in F.FEEDS}
    for i, g in enumerate(F.BANDS):
        print(
            f"{g:>7.2f}" + "".join(f"{sw[f][i][1]:>9}" for f in F.FEEDS)
        )
    cs = contracts()
    out(
        f"Chosen: grace {cs['loads'].grace} minutes, lag warning "
        f"{cs['loads'].wm_warn:.0f} hours, bands "
        + ", ".join(f"{f} {c.band:.2f}" for f, c in cs.items())
        + "."
    )
    print(
        f"\n{'judged on':<30}{'false':>7}{'missed':>8}"
        f"{'delay (min)':>13}{'covered':>9}"
    )
    rows = [
        ("first 61 days (chosen on)", h, inc, 0, 61),
        ("last 30 days, no calendar", h, inc, 61, 91),
        ("last 30 days, with calendar", hc, incc, 61, 91),
    ]
    for label, hh, ii, lo, hi in rows:
        b = F.Board(hh, cs)
        s = F.score(b, ii, day_lo=lo, day_hi=hi)
        print(
            f"{label:<30}{s['false']:>7}{s['missed']:>8}"
            f"{mins(s['delay']):>13}"
            f"{s['covered']:>4}/{s['total']:<4}"
        )
    for label, hh, ii in (
        ("no calendar", h, inc),
        ("calendar", hc, incc),
    ):
        for f, a, z, why in F.false_episodes(
            F.Board(hh, cs), ii, 61, 91
        ):
            print(
                f"  false ({label}): {f:<7}{F.stamp(a)} {','.join(why)}"
            )
    out(
        "Thanksgiving, 25 November, trips the volume monitor on every "
        "feed; a calendar of expected volume removes those four. The "
        "fifth is a notes batch 64 minutes after its due time on 24 "
        "November, slower than any batch in the 61 days the grace was "
        "chosen on. Covered is half hours of breach that carry a flag, "
        "out of all half hours of breach."
    )


def s5():
    rule("5. what a stall does to a figure")
    D = data()
    full = F.figures(Q.build_db(D), D)
    out(
        "The Chapter 29 warehouse, September, as it would stand if "
        "the loads feed had stalled with its newest event on a given "
        "day. Only loads are cut; claims are complete. Figures are "
        "claim_count summed over 60 carriers, claim_value summed, and "
        "late_loads at KCY-02."
    )
    print(
        f"{'newest load':<13}{'claims':>7}{'value':>11}{'late':>6}"
        f"{'carriers off':>14}{'flags':>7}"
    )
    print(
        f"{'(complete)':<13}{sum(full[0].values()):>7}"
        f"{sum(full[1].values()):>11,.2f}{full[2]:>6}{0:>14}{'-':>7}"
    )
    for day in ("2027-09-27", "2027-09-20", "2027-09-10"):
        con = F.stale_db(D, day)
        cnt, val, late = F.figures(con, D)
        off = sum(1 for k in cnt if cnt[k] != full[0][k])
        s = Q.Session(con, "ops_analyst")
        sql = Q.compile_metric(
            "claim_count", carrier="CAR-015", **Q.window("September")
        )
        cols, rows, _, _ = Q.run(sql, s)
        fl = Q.result_checks(sql, s, cols, rows)
        s.close()
        print(
            f"{day:<13}{sum(cnt.values()):>7}{sum(val.values()):>11,.2f}"
            f"{late:>6}{off:>14}{len(fl):>7}"
        )
    out(
        "The last column is the number of flags the Chapter 29 result "
        "checks raise on one of these answers (CAR-015). A stale table "
        "gives a right count of the rows it has; fan-out, units and "
        "empty-sum checks have nothing to find."
    )


def s6():
    rule("6. a derived table inherits staleness")
    h, inc, _, _ = world()
    out(
        "The scorecard is rebuilt at 06:00 from loads and claims. A "
        "build always succeeds; its watermark is the older of the two "
        "tables' watermarks when it ran. It is promised current by "
        "10:00."
    )
    print(
        f"{'upstream incident':<26}{'breach (h)':>11}"
        f"{'scorecard stale (h)':>21}"
    )
    for x in inc:
        if x.feed not in ("loads", "claims") or x.kind not in (
            "late",
            "stall",
            "missing",
        ):
            continue
        sub = F.scorecard_batches(h)
        n = 0
        for t in F.ticks():
            if not (
                x.start.date()
                <= t.date()
                <= (x.end + dt.timedelta(days=1)).date()
            ):
                continue
            built = [b for b in sub if b.arrival <= t]
            if built and t.hour >= F.PROMISE_H:
                n += built[-1].wm < F.midnight(t.date())
        print(
            f"{x.feed + ' ' + x.kind + ' ' + x.first.strftime('%d %b'):<26}"
            f"{F.hours(x.start, x.end):>11.1f}{n / 2:>21.1f}"
        )
    sc = F.scorecard_batches(h)
    stale = F.scorecard_stale_ticks(sc)
    cs = dict(contracts())
    cs["scorecard"] = F.scorecard_contract()
    mon = {}
    for m in ("status", "arrival", "watermark"):
        c2 = dict(cs)
        c2["scorecard"] = replace(cs["scorecard"], monitors=(m,))
        b = F.Board(h, c2, extra={"scorecard": sc})
        mon[m] = sum(1 for l, _ in b.state["scorecard"] if l)
    out(
        f"Over {F.DAYS} days the scorecard had {len(sc)} builds and "
        f"{sum(b.status == 'success' for b in sc)} succeeded. It was "
        f"behind its promise for {stale / 2:.1f} hours. Half hours "
        f"flagged by its own status monitor: {mon['status']}; by its "
        f"arrival monitor: {mon['arrival']}; by a watermark monitor "
        f"that reads the inherited watermark: {mon['watermark']}."
    )


def s7():
    rule("7. the gate, and the count that must read zero")
    h, inc, hc, incc = world()
    asks = F.make_asks()
    out(
        f"{len(asks)} asks, eight a day between 08:00 and 18:00, over "
        "the five kinds of question of Chapter 29 and the note "
        "lookup. An ask is in breach when any table it reads is in a "
        "planted breach at that moment."
    )
    print(
        f"{'arm':<10}{'asks':>6}{'in breach':>10}{'served':>8}"
        f"{'labelled':>9}{'blocked':>8}{'false blocks':>13}"
    )
    res = {}
    for arm in F.ARMS:
        b = board_cal() if arm == "contract" else F.arm_board(hc, arm)
        r = F.run_asks(hc, incc, asks, arm, board=b)
        res[arm] = r
        print(
            f"{arm:<10}{r['asks']:>6}{r['in_breach']:>10}"
            f"{r['served']:>8}{r['labelled']:>9}{r['blocked']:>8}"
            f"{r['false_block']:>13}"
        )
    b = board_cal()
    for lo, hi, lab in ((0, 61, "train"), (61, 91, "test")):
        r = F.run_asks(
            hc, incc, asks, "contract", board=b, lo=lo, hi=hi
        )
        print(
            f"{'contract':<10}{r['asks']:>6}{r['in_breach']:>10}"
            f"{r['served']:>8}{r['labelled']:>9}{r['blocked']:>8}"
            f"{r['false_block']:>13} {lab}"
        )
    out(
        "Served is a figure shown with no label while a table was "
        "in breach. The status and arrival arms are what a job "
        "dashboard shows; the contract arm adds event-time lag, "
        "volume and null rate, labels at a warning and blocks at an "
        "error."
    )


def s8():
    rule("8. alerts: ticks, episodes and pages")
    h, inc, hc, incc = world()
    cs = dict(contracts())
    cs["scorecard"] = F.scorecard_contract()
    sc = F.scorecard_batches(hc)
    b = F.Board(hc, cs, extra={"scorecard": sc})
    ticks = {f: sum(1 for l, _ in b.state[f] if l) for f in b.state}
    eps = {f: b.runs(f) for f in b.state}
    pages = {f: sum(1 for r in eps[f] if r[2] == 2) for f in eps}
    tick = {f: len(eps[f]) - pages[f] for f in eps}
    print(
        f"{'table':<11}{'flagged':>9}{'episodes':>9}{'pages':>7}"
        f"{'tickets':>8}"
    )
    for f in b.state:
        print(
            f"{f:<11}{ticks[f]:>9}{len(eps[f]):>9}{pages[f]:>7}"
            f"{tick[f]:>8}"
        )
    allep = [(f, r) for f in eps for r in eps[f]]
    up = [(f, r) for f, r in allep if f != "scorecard"]
    merged = 0
    for f, r in allep:
        if f != "scorecard":
            continue
        if any(
            r[0] <= u[1] + dt.timedelta(days=1) and r[1] >= u[0]
            for g, u in up
            if g in ("loads", "claims")
        ):
            merged += 1
    print(
        f"{'total':<11}{sum(ticks.values()):>9}{len(allep):>9}"
        f"{sum(pages.values()):>7}{sum(tick.values()):>8}"
    )
    out(
        f"An alert on every flagged half hour would be "
        f"{sum(ticks.values())} notifications for {len(incc)} planted "
        f"incidents. As episodes, {len(allep)}; {merged} of the "
        f"{len(eps['scorecard'])} scorecard episodes begin within a "
        "day of an episode on loads or claims and are grouped with it, "
        "which leaves "
        f"{len(allep) - merged} to read. Pages are episodes that reach "
        "an error; the rest are tickets."
    )


def s9():
    rule("9. one answer in full")
    D = data()
    b = board_cal()
    sql = Q.compile_metric(
        "claim_count", carrier="CAR-001", **Q.window("September")
    )
    out(
        "Question: how many claims did Westfield Trucking have in September?"
    )
    out(f"SQL: {sql}")
    for label, t in (
        ("clean morning", dt.datetime(2027, 10, 18, 9, 0)),
        ("stall, first morning", dt.datetime(2027, 10, 19, 9, 8)),
        ("stall, third morning", dt.datetime(2027, 10, 21, 9, 0)),
    ):
        s = Q.Session(Q.build_db(D), "ops_analyst")
        a = F.answer(sql, s, b, t)
        s.close()
        print(f"\n[{label}, {F.stamp(t)}] action: {a['action']}")
        g = a["gate"]
        out(f"  tables read: {', '.join(g['tables'])}")
        if g["breaches"]:
            out(f"  {F.label_text(g)}")
        if a["rows"] is not None:
            out(
                f"  figure: {a['rows'][0][0]}; result flags: {len(a['flags'])}"
            )
        else:
            out("  figure: none shown")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
