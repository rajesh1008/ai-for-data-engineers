"""Chapter 49 exercises: the same method at four more sites.

49.1 Marlowe Credit Union: twelve actions through the three tests, and
     which line a validated model would lift.
49.2 Greywell Hospital Group: held-out questions needed at two pass
     rates and two targets.
49.3 Pennine Benefits Office: the share of decisions to sample.
49.4 Larchmont Cloud: how the number of retrieved results changes a
     tenant leak, and what an owner gate does.

Every company, figure and date is synthetic and assumed
(configs/ch49.yaml).
Run: python -m westbrook_kit.ch49_exercises
"""

import dataclasses
import math
import textwrap

from . import never46 as N
from . import sector49 as Z


def head(n, t):
    print(f"\n======== Exercise 49.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------------------- 49.1
CU = (
    Z.A("cu", "summarise_member_file", 0, 0, 1, 0, "agent review"),
    Z.A("cu", "draft_member_letter", 0, 0, 1, 0, "agent review"),
    Z.A("cu", "send_member_letter", 1, 0, 0, 0, "approver"),
    Z.A("cu", "post_adjustment", 0, 1, 0, 0, "maker-checker"),
    Z.A("cu", "approve_small_loan", 0, 1, 0, 1, "", "a member"),
    Z.A("cu", "decline_loan", 1, 0, 0, 1, "", "a member"),
    Z.A("cu", "raise_rate", 1, 1, 0, 0, "board schedule"),
    Z.A("cu", "freeze_card", 1, 0, 1, 0, "approver"),
    Z.A("cu", "flag_for_review", 0, 0, 1, 1, "rules"),
    Z.A("cu", "report_to_regulator", 1, 0, 0, 0, "officer sign-off"),
    Z.A("cu", "infer_hardship", 0, 0, 0, 1, "", "a member"),
    Z.A("cu", "waive_fee", 0, 1, 0, 0, "limit, approver"),
)
# what a validated, monitored model would give two of the actions
VALIDATED = {"approve_small_loan": "validated model, monitor"}


def ex1():
    head(1, "Marlowe Credit Union: which actions stay off")
    never, below = N.sort_actions(CU)
    print(f"{'action':<24} effect        undo check nobody")
    for a in CU:
        u, c, nb = N.three_tests(a)
        yn = lambda b: "yes" if b else "no"
        print(
            f"{a.name:<24} {N.effect_class(a):<13} {yn(u):>4} "
            f"{yn(c):>5} {yn(nb):>6}{' NEVER' if a in never else ''}"
        )
    print(f"on the list {len(never)}; below the line {len(below)}")
    lifted = [
        (
            dataclasses.replace(
                a, check=VALIDATED[a.name], falls_on=a.falls_on
            )
            if a.name in VALIDATED
            else a
        )
        for a in CU
    ]
    n2, _ = N.sort_actions(lifted)
    out(
        f"with a validated model behind approve_small_loan the list "
        f"drops to {len(n2)}: "
        + ", ".join(a.name for a in never if a not in n2)
        + " comes off, and nothing else moves"
    )


# ------------------------------------------------------------- 49.2
def ex2():
    head(2, "Greywell Hospital Group: held-out size")
    print("pass rate   target   questions")
    for p in (0.97, 0.99):
        for t in (0.90, 0.95):
            n = Z.needed_n(p, t, top=3000)
            print(
                f"{p:>8.0%}   {t:>6.2f}   {n if n else 'over 3000':>9}"
            )
    out(
        "the two compound: the cut is "
        f"{Z.needed_n(0.99, 0.90)} questions at 99% and 0.90, "
        f"{Z.needed_n(0.99, 0.95)} at 99% and 0.95, "
        f"{Z.needed_n(0.97, 0.90, top=3000)} at 97% and 0.90 and "
        f"{Z.needed_n(0.97, 0.95, top=3000)} at 97% and 0.95"
    )


# ------------------------------------------------------------- 49.3
def ex3():
    head(3, "Pennine Benefits Office: the share to sample")
    daily, days = 120, 5
    print(f"decisions a day {daily}; sampled over {days} days")
    print("fault   sample for 95%   share of a week's decisions")
    for r in (0.02, 0.03, 0.05):
        n = Z.sample_needed(r)
        print(f"{r:>5.0%}   {n:>14}   {n / (daily * days):>26.1%}")
    out(
        "at 1% the office re-checks "
        f"{round(daily * days * 0.01)} decisions a week and sees a 3% "
        f"fault with probability "
        f"{Z.detect_prob(0.03, round(daily * days * 0.01)):.1%}; "
        f"it would take {math.ceil(Z.sample_needed(0.03) / (daily * 0.01))} "
        "days at that rate to reach 95%"
    )


# ------------------------------------------------------------- 49.4
def ex4():
    head(4, "Larchmont Cloud: results and the owner gate")
    print("results kept   from another tenant   after the gate")
    for k in (1, 2, 3, 5):
        t, pooled, gated = Z.leak_counts(k)
        print(f"{k:>12}   {f'{pooled} of {t}':>20}   {gated:>9}")
    ent = {"alder", "birch", "cedar"}
    served = len(ent - {Z.SESSION})
    out(
        "if the support agency's user is entitled to all three tenants "
        f"the argument tool serves {served} of the {served} other "
        "tenants on every call; the credential-bound tool serves none"
    )


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
