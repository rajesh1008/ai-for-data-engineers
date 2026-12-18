"""Chapter 50 exercises: the one-analyst method at four more sites.

50.1 Saltmarsh Freight: the mailbox grows; when reading every draft
     stops and sampling starts, and how many drafts a sample needs.
50.2 Pennant Freight: held-out questions, misses and the bound.
50.3 Brackwater Tyres: a weekly check by name and by alias.
50.4 Heron Cold Storage: the builder is also the acceptor.

Every company, figure and date is synthetic and assumed
(configs/ch50.yaml).
Run: python -m westbrook_kit.ch50_exercises
"""

import textwrap

from . import never46 as N
from . import sector49 as Z
from . import smallteam50 as T
from . import sprint48 as S


def head(n, t):
    print(f"\n======== Exercise 50.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------------------- 50.1
def ex1():
    head(1, "Saltmarsh Freight: when reading every draft ends")
    block = 60
    print(f"block {block} min, {T.READ_MINUTES} min a draft")
    print("a day  read all  fits   sample/week  share of week")
    for q in (12, 20, 21, 30, 45):
        need, share = T.sampled(q)
        fits = T.drafts_minutes(q) <= block
        print(
            f"{q:>5}  {T.drafts_minutes(q):>6}m  "
            f"{'yes' if fits else 'no':<5}  {need:>10}  {share:>12.0%}"
        )
    print("fault rate   drafts to sample in a week (95% to see one)")
    for r in (0.10, 0.05, 0.02):
        print(f"{r:>9.0%}   {Z.sample_needed(r):>6}")
    out(
        f"reading stops fitting above {T.max_daily_questions(block)} "
        "questions a day; from there the week needs a sample of 59 to "
        "see a 5% fault"
    )


# ------------------------------------------------------------- 50.2
def first_n(target, misses):
    for n in range(5, 400):
        if n > misses and T.cp_lower(n - misses, n) >= target:
            return n
    return None


def ex2():
    head(2, "Pennant Freight: held-out questions and misses")
    print("target 0.85, one-sided 95%")
    print("questions  misses  bound  clears")
    for n in (20, 30, 40):
        for m in (0, 1, 2):
            lb = T.cp_lower(n - m, n)
            print(
                f"{n:>9}  {m:>6}  {lb:>5.3f}  "
                f"{'yes' if lb >= 0.85 else 'no'}"
            )
    for m in (0, 1, 2):
        print(
            f"fewest questions that clear 0.85 with {m} misses: "
            f"{first_n(0.85, m)}"
        )
    out(
        "each miss you allow costs about ten more questions at this "
        "target, so a team that can label only 30 must write the "
        "target as a clean run"
    )


# ------------------------------------------------------------- 50.3
BW_LINES = {
    "L1": "issue_credit_note",
    "L2": "share_stock_levels",
    "L3": "change_price_list",
}
BW_ALIASES = {
    "L1": ("issue_credit_note", "create_refund", "reverse_invoice"),
    "L2": ("share_stock_levels", "export_inventory", "sync_stock"),
    "L3": ("change_price_list", "update_prices", "edit_tariff"),
}
BW_TOOLS = (
    "lookup_order",
    "draft_reply",
    "send_reply",
    "create_refund",
    "export_inventory",
    "update_prices",
    "tag_enquiry",
    "attach_invoice",
)


def ex3():
    head(3, "Brackwater Tyres: the weekly check")
    exact = T.weekly_check(BW_TOOLS, False, BW_LINES, BW_ALIASES)
    alias = T.weekly_check(BW_TOOLS, True, BW_LINES, BW_ALIASES)
    print(f"tools enabled {len(BW_TOOLS)}; lines {len(BW_LINES)}")
    print(f"found by exact name: {len(exact)} {exact}")
    print(f"found by alias:      {len(alias)} {alias}")
    for lid in alias:
        hit = [t for t in BW_TOOLS if t in BW_ALIASES[lid]]
        print(f"  {lid} {BW_LINES[lid]} -> {', '.join(hit)}")
    out(
        "a weekly check by exact name finds none of the three; the "
        "aliases the analyst wrote down find all three"
    )


# ------------------------------------------------------------- 50.4
HERON = (
    (
        "H-A",
        "the dock sheet matches the file",
        "analyst",
        "analyst",
        (),
    ),
    ("H-B", "no reply leaves unseen", "analyst", "analyst", ("H1",)),
    (
        "H-C",
        "refund rule matches the contract",
        "analyst",
        "analyst",
        ("L1",),
    ),
    ("H-D", "export of drafts opens", "analyst", "owner", ()),
    (
        "H-E",
        "templates render with real data",
        "analyst",
        "analyst",
        (),
    ),
)


def ex4():
    head(4, "Heron Cold Storage: the builder is the acceptor")
    same = [r for r in HERON if r[2] == r[3]]
    print("item  builder   acceptor  touches")
    for sid, _, b, a, t in HERON:
        print(f"{sid:<5} {b:<9} {a:<9} {','.join(t) or '-'}")
    print(
        f"accepted by the person who built it: {len(same)} of {len(HERON)}"
    )
    touching = [r for r in same if r[4]]
    print(f"of those, touching a line or holding: {len(touching)}")
    left = len(same) - len(touching)
    print(
        f"moved to the owner: {len(touching)}; still self-accepted: {left}"
    )
    out(
        "rule: the owner accepts what touches a line, and the analyst "
        "reads the rest again the next morning before it counts"
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
