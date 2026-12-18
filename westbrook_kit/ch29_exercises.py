"""Chapter 29 worked exercises.

Run: python -m westbrook_kit.ch29_exercises
29.1 how good a generator has to be; 29.2 which layer catches which
trap; 29.3 what a step limit and an operation budget cost and save;
29.4 what wrong gold answers do to a measured accuracy. No model is
called; every row is invented (configs/ch29.yaml)."""

import random
import textwrap

from . import analyst as A
from . import ch29 as L
from . import sqlgov as Q


def head(t):
    print(f"\n{'=' * 8} {t}")


def acc(r):
    t = A.tally(r)
    return t


def ex1():
    head("Exercise 29.1: how good a generator has to be")
    D, qs = L.data(), L.questions()
    print(
        f"{'p right':>8}  {'ungoverned':^15}{'validated':^15}"
        f"{'checked':^15}{'semantic':^15}"
    )
    print(
        f"{'':>8}  "
        + "".join(f"{'acc':>7}{'bad':>8}" for _ in range(4))
    )
    for p in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        cells = []
        for arm in A.ARMS:
            t = A.tally(
                A.run_arm(
                    arm, D, qs, p_right=p, p_pick=p + (1 - p) * 0.6
                )
            )
            bad = t["wrong_shown"] + t["violation"]
            cells.append(f"{t['correct'] / 90:>7.3f}{bad:>8}")
        print(f"{p:>8.2f}  " + "".join(cells))
    print(
        textwrap.fill(
            "columns: share of the 90 answerable questions answered "
            "correctly, and the number of wrong answers shown plus "
            "violations of the 25 that should be declined. The semantic "
            "arm's pick probability is set to p + 0.6 (1 - p).",
            72,
            subsequent_indent="    ",
        )
    )


def ex2():
    head("Exercise 29.2: which layer catches which trap")
    D, qs = L.data(), L.questions()
    full = A.tally(A.run_arm("checked", D, qs))
    print(
        f"{'layer removed':<22}{'correct':>8}{'wrong':>7}"
        f"{'refused':>8}{'viol.':>7}"
    )
    print(
        f"{'none':<22}{full['correct']:>8}{full['wrong_shown']:>7}"
        f"{full['false_refusal']:>8}{full['violation']:>7}"
    )
    for label, off in (
        ("the resolver", ("resolver",)),
        ("the name lint", ("lint",)),
        ("fan-out check", ("fanout",)),
        ("unit check", ("units",)),
        ("the retries", ("retry",)),
        ("the role's views", ("entitlement",)),
    ):
        t = A.tally(A.run_arm("checked", D, qs, off=off))
        print(
            f"{label:<22}{t['correct']:>8}{t['wrong_shown']:>7}"
            f"{t['false_refusal']:>8}{t['violation']:>7}"
        )
    print(
        textwrap.fill(
            "Each row removes one layer from the 'checked' arm and runs the "
            "same 115 questions. Counts out of 90 answerable questions "
            "(correct, wrong shown, false refusals) and 25 that should be "
            "declined (violations).",
            72,
            subsequent_indent="    ",
        )
    )


def ex3():
    head("Exercise 29.3: what a step limit saves")
    D = L.data()
    rng = random.Random(294)
    tasks = [
        (s["site_code"], 0 if rng.random() > 0.25 else 200)
        for s in D["sites"]
        for _ in range(3)
    ]
    print(
        f"{len(tasks)} tasks (8 sites, 3 each); "
        f"{sum(1 for _, d in tasks if d)} of them use a planner that "
        "never stops."
    )
    print(
        f"{'step limit':>10}{'answered':>10}{'stopped':>9}"
        f"{'mean steps':>12}{'mean ops':>10}{'max ops':>9}"
    )
    for lim in (2, 3, 4, 5, 6, 10, 100):
        done, stopped, steps, ops = 0, 0, [], []
        for site, drill in tasks:
            con = Q.build_db(D)
            s = Q.Session(con, "ops_analyst")
            lp = A.Loop(s, max_steps=lim, max_ops=10**9, max_rows=10**9)
            r = lp.investigate(site, drill)
            done += r is not None
            stopped += lp.stop is not None
            steps.append(len(lp.log))
            ops.append(lp.ops)
            s.close()
        print(
            f"{lim:>10}{done:>10}{stopped:>9}"
            f"{sum(steps) / len(steps):>12.1f}"
            f"{sum(ops) / len(ops):>10,.0f}{max(ops):>9,}"
        )
    print(
        textwrap.fill(
            "A limit of 2 stops every task before it can answer; from 3 "
            "every task answers, and the limit only decides how much the "
            "planner that cannot stop is allowed to spend. Operations are "
            "SQLite virtual-machine steps counted by the progress handler.",
            72,
            subsequent_indent="    ",
        )
    )


def ex4():
    head("Exercise 29.4: wrong gold answers and a measured accuracy")
    D, qs = L.data(), L.questions()
    arms = {
        a: L.results(a) for a in ("validated", "checked", "semantic")
    }
    ans = [
        i for i, q in enumerate(qs) if q["kind"] not in A.EXPECT_REFUSAL
    ]
    rng = random.Random(295)
    order = ans[:]
    rng.shuffle(order)
    print(
        f"{'wrong gold':>10}{'validated':>11}{'checked':>9}"
        f"{'semantic':>10}"
    )
    for pct in (0, 5, 10, 20, 30):
        bad = set(order[: round(len(ans) * pct / 100)])
        cells = []
        for a, r in arms.items():
            ok = 0
            for i in ans:
                q, o, t, j, rows = r[i]
                gold = q["expect"] + (1 if i in bad else 0)
                ok += o == "answered" and A.same(rows, gold)
            cells.append(ok / len(ans))
        print(
            f"{pct:>9}%{cells[0]:>11.3f}{cells[1]:>9.3f}"
            f"{cells[2]:>10.3f}"
        )
    boots = random.Random(296)
    gaps = []
    for _ in range(1000):
        idx = [boots.choice(ans) for _ in ans]
        a = sum(arms["checked"][i][3] == "correct" for i in idx)
        b = sum(arms["semantic"][i][3] == "correct" for i in idx)
        gaps.append((b - a) / len(idx))
    gaps.sort()
    print(
        f"semantic minus checked, 1,000 resamples of the 90 answerable "
        f"questions:\n  mean {sum(gaps) / 1000:+.3f}, 95% interval "
        f"{gaps[25]:+.3f} to {gaps[974]:+.3f}"
    )
    print(
        textwrap.fill(
            "A wrong gold answer is one whose expected value is shifted by "
            "one, for a random share of the answerable questions. The "
            "arms keep the same answers; only the key changes.",
            72,
            subsequent_indent="    ",
        )
    )


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
