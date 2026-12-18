"""Chapter 39 exercises, worked.

Run: python -m westbrook_kit.ch39_exercises
39.1 one window of the daily readings by hand; 39.2 which edits to the
alert limits change their digest; 39.3 the days a rule must hold, over
thirty quiet and thirty drifted streams; 39.4 the check allowed to fail
open, and the page it brings; 39.5 Harrow & Pike: pages from assumed
daily counts of retried tool calls.
No model is called; every Westbrook figure is read from the traces of
trace39, and every Harrow & Pike figure is an assumption listed in
configs/ch39.yaml.
"""

import textwrap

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


def ex1():
    rule("Exercise 39.1: one window, by hand")
    trs = T.traces()
    days = list(T.by_day(trs))
    end = S.dt.date(2028, 5, 12)
    i = days.index(end)
    w = [t for k in days[i - 4 : i + 1] for t in T.by_day(trs)[k]]
    acted = [t for t in w if t.decision == "act"]
    wrong = [t for t in acted if not t.good]
    print(
        f"window {S.day(days[i - 4])} to {S.day(end)}: {len(w)} traces"
    )
    print(f"  acted {len(acted)}, of which wrong {len(wrong)}")
    print(
        f"  acted and wrong {len(wrong)} / {len(acted)} "
        f"= {len(wrong) / len(acted):.3f} (limit 0.05)"
    )
    rd = T.daily(trs)[end]["acted_wrong"]
    print(f"  the daily reading for the day: {rd:.3f}")
    out(
        "The rule needs two days running above the limit, so one "
        "reading above 0.05 is not yet an alert: Fri 12 May is the "
        "second day over, not the first. Count back to find the first."
    )
    over = [
        S.day(k)
        for k in days
        if T.daily(trs)[k] and T.daily(trs)[k]["acted_wrong"] > 0.05
    ]
    out("  days over 0.05: " + ", ".join(over), ind="      ")


EDITS_39_2 = (
    ("A", "agreement_min", 0.80, 0.79),
    ("B", "check_down_writes", 0, 0.0),
    ("C", "hold_days", 2, 2.0),
    ("D", "mix_shift", 0.15, 0.1500001),
    ("E", "hold_days", 2, 3),
    ("F", "p95_ms_max", 12000, 12000.5),
)


def ex2():
    rule("Exercise 39.2: which edits change the digest")
    th = T.RULE_LIMITS
    print(f"recorded {T.RULES_DIGEST}")
    for tag, k, old, new in EDITS_39_2:
        dg = T.rules_digest(dict(th, **{k: new}))
        same = dg == T.RULES_DIGEST
        print(
            f"  {tag}  {k[:18]:<19}{old} -> {new:<10}{dg}  "
            f"{'same' if same else 'moved'}"
        )
    rev = dict(reversed(list(th.items())))
    print(
        f"  G  keys in reverse order{'':<15}{T.rules_digest(rev)}  "
        f"{'same' if T.rules_digest(rev) == T.RULES_DIGEST else 'moved'}"
    )
    out(
        "A whole number typed with a point is the same limit; a hold of "
        "three days, a limit moved in the seventh decimal place and a "
        "p95 of 12000.5 are different limits, and the rules would not "
        "read under any of them."
    )


def ex3():
    rule("Exercise 39.3: the days a rule must hold")
    print(
        f"{'hold':>4}{'quiet fire':>11}{'drift hit':>10}"
        f"{'delay':>7}{'early':>7}"
    )
    for h in (1, 2, 3):
        lim = dict(T.RULE_LIMITS, hold_days=h)
        q = T.rule_study("quiet", limits=lim, check=False)
        dr = T.rule_study("drift", limits=lim, check=False)
        names = ("mix shift", "agreement falls", "acted and wrong")
        qf = sum(q[n]["streams"] for n in names)
        hit = dr["acted and wrong"]
        dl = T.median_delay(hit["first"])
        print(
            f"{h:>4}{qf:>11}{hit['hit']:>10}{dl:>7g}"
            f"{sum(dr[n]['early'] for n in names):>7}"
        )
    out(
        "quiet fire: streams (of 30 each) on which any of the three "
        "window rules fires, summed over the three; drift hit and delay "
        "are for acted and wrong on 30 drifted streams, streams 391 to "
        "420. The sweep reads under limits that were not recorded, so "
        "it is an experiment on the rules, not a reading by them."
    )


def ex4():
    rule("Exercise 39.4: the check allowed to fail open")
    for fo in (False, True):
        ps = T.reopen(S.base(), fail_open=fo)
        trs = T.traces_of(ps, "open")
        f = T.evaluate(trs)
        if f is None:
            out(
                "the rules will not read: the limits are "
                f"{T.rules_digest()}, recorded {T.RULES_DIGEST}"
            )
            return
        acts = sum(
            1
            for t in trs
            if t.decision == "act"
            and not t.root.attrs["claims.check.up"]
        )
        n = len(f["write, check down"])
        label = "open" if fo else "ask"
        print(
            f"check down -> {label:<5} acted, check down {acts:>3}"
            f"   days the rule fires {n:>2}"
        )
    out(
        "Chapter 36 chose to ask when the check is down. Allowed to act "
        "instead, the same proposals put writes through with the check "
        "down, and the one rule that pages in shadow fires. The stream "
        "and the traces are the same; only that decision changed."
    )


H_P = dict(
    calls=400,
    retried=(10, 12, 9, 8, 11, 52, 61, 10, 9, 12, 8, 9, 34, 10, 11),
    limit=0.08,
)


def ex5():
    rule("Exercise 39.5: Harrow & Pike, pages from assumed counts")
    c, lim = H_P["calls"], H_P["limit"]
    over = [i + 1 for i, r in enumerate(H_P["retried"]) if r / c > lim]
    print(f"{c} tool calls a day; retry share limit {lim}")
    for i, r in enumerate(H_P["retried"], 1):
        flag = "  over" if r / c > lim else ""
        print(f"  day {i:>2}  retried {r:>3}  share {r / c:.3f}{flag}")
    runs = 1 + sum(1 for a, b in zip(over, over[1:]) if b != a + 1)
    print(f"\ndays over the limit: {over}")
    out(
        f"{len(over)} pages in 15 working days if every day over the "
        f"limit pages, for {runs} stretches of trouble. Whether the "
        "second page of a stretch tells the person anything the first "
        "did not is for the rule's owner to say."
    )


def main():
    for f in (ex1, ex2, ex3, ex4, ex5):
        f()


if __name__ == "__main__":
    main()
