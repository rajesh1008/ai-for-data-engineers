"""Chapter 40 exercises, worked.

Run: python -m westbrook_kit.ch40_exercises
40.1 who must allow each of five edits to M2; 40.2 which edits move the
digest of a manifest; 40.3 the share of a canary, over thirty streams;
40.4 how many manifests the gateway keeps, and what a rollback needs;
40.5 Harrow & Pike: rings for the Pantry assistant, in centre-days.
No model is called and nothing is deployed; every Westbrook figure is
read from release40 and trace39, and every Harrow & Pike figure is an
assumption listed in configs/ch40.yaml.
"""

import statistics
import textwrap

from . import release40 as R


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 40.1: who must allow each edit to M2")
    lim = R.M2["limits"]
    edits = (
        (
            "p95_ms_max 14000 to 15000",
            "limits.p95_ms_max",
            14000,
            15000,
        ),
        (
            "agreement_min 0.80 to 0.78",
            "limits.agreement_min",
            0.8,
            0.78,
        ),
        (
            "model b to a (the way back)",
            "model",
            R.M3["model"],
            R.M2["model"],
        ),
        ("build gw-1.4.0 to gw-1.4.1", "build", "gw-1.4.0", "gw-1.4.1"),
        ("prompt text, one word", "prompt", R.M2["prompt"], "new"),
    )
    es = R.register40()
    print(f"{'edit':<30}{'allowed by':<16}line in the register")
    for name, fld, old, new in edits:
        who = R.AUTHORITY[fld]
        print(
            f"{name:<30}{who:<16}"
            f"{'yes' if R.ruled(es, fld, old, new, who) else 'no'}"
        )
    print(
        "the move to model b, which has a line: "
        f"{R.ruled(es, 'model', R.M2['model'], R.M3['model'], 'Linda Kessler')}"
    )
    out(
        "Five edits, and none has a line of its own. The only model "
        "line, number 15, allows the move to model b and not the way "
        "back, so even a return to the old model is a proposal first."
    )


def ex2():
    rule("Exercise 40.2: which edits move the digest of a manifest")
    base = R.M2
    lim = base["limits"]
    shuffled = dict(reversed(list(lim.items())))
    cases = (
        (
            "p95_ms_max typed 14000.0",
            dict(base, limits=dict(lim, p95_ms_max=14000.0)),
        ),
        (
            "limits written in another order",
            dict(base, limits=shuffled),
        ),
        (
            "hold_days typed 2.0",
            dict(base, limits=dict(lim, hold_days=2.0)),
        ),
        (
            "p95_ms_max 14000 to 14001",
            dict(base, limits=dict(lim, p95_ms_max=14001)),
        ),
        (
            "model name with a trailing space",
            dict(base, model=base["model"] + " "),
        ),
        (
            "prompt text with one more space",
            R.manifest(
                base["build"], base["model"], lim, R.PROMPT_LABEL + " "
            ),
        ),
        ("build gw-1.4.0 to gw-1.4.1", dict(base, build="gw-1.4.1")),
        (
            "model written as an alias",
            dict(base, model="claims-model-b@latest"),
        ),
    )
    print(f"{'edit':<34}{'digest':<14}moves  pinned")
    for name, m in cases:
        dg = R.mdigest(m)
        print(
            f"{name:<34}{dg:<14}{str(dg != R.mdigest(base)):<7}"
            f"{R.pinned(m['model'])}"
        )
    print(f"(M2 itself: {R.mdigest(base)})")
    out(
        "Three of the eight edits are the same manifest under another "
        "spelling. The others move it. Two of them, the alias and the "
        "trailing space, also fail the pinned test, and the alias is "
        "the one that matters: it can be re-pointed after the digest "
        "is recorded, and the manifest would not show it."
    )


def ex3():
    rule("Exercise 40.3: how large a canary")
    print(
        f"{'share':>6}{'halted':>8}{'median day':>12}{'median runs':>13}"
    )
    for share in (0.10, 0.25, 0.50):
        days, runs, n = [], [], 0
        for i in range(30):
            b, c = R.release_stream(481 + i)
            rows, res = R.canary(
                b, c, R.M3["limits"], (("one", share, 10),)
            )
            if res[0] == "halt":
                n += 1
                days.append(len(rows))
                runs.append(rows[-1]["runs"])
        print(
            f"{share:>6.2f}{n:>8}{int(statistics.median_low(days)):>12}"
            f"{int(statistics.median_low(runs)):>13}"
        )
    out(
        "Thirty streams of 30 runs a day, the retry defect planted. "
        "A smaller canary halts later, on day 7 at a tenth of the "
        "traffic, and on one stream it had not halted in ten days. A "
        "larger one halts on day 1. The runs that reach the candidate "
        "before the halt stay near 20 at every share, because the "
        "rule waits for a cohort of about that size."
    )


def ex4():
    rule("Exercise 40.4: how many manifests the gateway keeps")
    print(f"{'kept':>5}  after R-1 and R-2, back to:")
    for keep in (1, 2, 3):
        e = R.dataclasses.replace(R.estate0(), keep=keep)
        e = R.promote(R.promote(e, R.M2, "shadow"), R.M3, "shadow")
        one = R.rollback(e, "shadow")
        two = R.rollback(one, "shadow") if one else None
        f = lambda x: (
            R.NAMES[R.mdigest(x.running["shadow"])] if x else "nothing"
        )
        print(f"{keep:>5}  one step {f(one):<8} two steps {f(two)}")
    out(
        "Two kept is enough to undo R-2, and three to undo R-1 as well. "
        "Kubernetes keeps ten by default and says that a history limit "
        "of zero removes the ability to roll back; the number here is "
        "small because the lab has two releases."
    )


def ex5():
    rule("Exercise 40.5: Harrow & Pike's rings, in centre-days")
    print("assumed: 14 centres in three rings of 1, 3 and 10 (Eagan;")
    print(
        "Maple Grove, Des Moines, Madison; the other ten). The Pantry"
    )
    print(
        "assistant's new substitution rule fails at five centres. Each"
    )
    print("ring runs two days and is read at the end of its first day.")
    print(
        f"{'affected centres in ring 1, 2, 3':<34}{'rings':>6}{'at once':>9}"
    )
    for where in ((0, 1, 4), (1, 0, 4), (0, 0, 5), (0, 3, 2)):
        cd = 0
        for k, bad in enumerate(where):
            if bad:
                cd = bad
                break
        print(f"{str(where):<34}{cd:>6}{sum(where):>9}")
    out(
        "Affected centre-days are the centres where the rule fails "
        "times the days they ran it before the halt. A ring is read "
        "after its first day, so the first ring with an affected "
        "centre is where the rollout stops, and everything in that "
        "ring that fails is counted once. The order of the rings is a "
        "judgement about where trouble is likely, and when all five "
        "sit in the last ring the rings save nothing."
    )


def main():
    for f in (ex1, ex2, ex3, ex4, ex5):
        f()


if __name__ == "__main__":
    main()
