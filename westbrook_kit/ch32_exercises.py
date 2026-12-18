"""Chapter 32 worked exercises.

Run: python -m westbrook_kit.ch32_exercises
32.1 the class of ten candidate effects; 32.2 Harrow & Pike's Pantry:
what a wrong price list costs by class and by the hours it is live;
32.3 four ways to make an idempotency key and what each does to a
retry; 32.4 choosing the limits: the cheapest cell that stops every
planted over-limit call. No model is called; every row is invented
(configs/ch32.yaml)."""

import datetime as dt
import textwrap

from . import tools32 as T


def head(t):
    print(f"\n{'=' * 8} {t}")


def para(s):
    print(textwrap.fill(s, 72))


CANDIDATES = (
    # name, visible, money, restorable, downstream
    ("add a note to a claim", 0, 0, 1, 0),
    ("set a claim's status", 0, 0, 1, 1),
    ("withhold 2% of a freight bill", 0, 0, 1, 1),
    ("update a carrier's contract rate", 0, 0, 1, 1),
    ("delete a claim's attachments", 0, 0, 0, 0),
    ("cancel a booked load", 1, 0, 0, 1),
    ("email a carrier a notice", 1, 0, 0, 0),
    ("pay a carrier a credit", 0, 1, 0, 0),
    ("post to the carrier portal", 1, 0, 1, 0),
    ("rerun a load for one day", 0, 0, 1, 0),
)


def ex1():
    head("Exercise 32.1: the class of ten effects")
    print(
        f"{'candidate':<34}{'seen':>5}{'$':>3}{'back':>5}{'derived':>8}"
        f"  class"
    )
    n = {}
    for name, v, m, r, dn in CANDIDATES:
        c = T.classify(v, m, r, dn)
        n[c] = n.get(c, 0) + 1
        print(f"{name:<34}{v:>5}{m:>3}{r:>5}{dn:>8}  {c}")
    para(
        f"{n['reversible']} reversible, {n['compensable']} compensable, "
        f"{n['irreversible']} irreversible. seen: someone outside "
        "Westbrook sees it; $: money moves; back: the earlier state "
        "can be put back; derived: something is computed from the new "
        "state before it is put back. Posting to the portal is "
        "restorable and still irreversible, because the carrier has "
        "seen it."
    )


STORES = 30
DAILY = 3_777_547  # Chapter 30's revenue across thirty stores
HOURS = 14  # trading hours in a day (assumed)
SHARE = 0.12  # share of revenue in the repriced category (assumed)
ERR = 0.10  # price too low by 10% on that category (assumed)
MEMBERS = 40_000  # loyalty members per store (assumed)
REDEEM = 0.06  # share who use a wrong offer (assumed)
OVER = 4.20  # dollars of discount beyond the intended (assumed)


def ex2():
    head("Exercise 32.2: a wrong price list, by class")
    per_store = DAILY / STORES
    per_hour = per_store * SHARE * ERR / HOURS
    para(
        f"revenue ${DAILY:,} a day, ${per_store:,.0f} a store; the "
        f"category is {SHARE:.0%} of it, priced {ERR:.0%} low"
    )
    print(f"one store, one hour: ${per_hour:,.2f}\n")
    print(
        f"{'live for':>9}{'1 store':>10}{'5 stores':>10}{'30 stores':>11}"
    )
    for h in (0.5, 1, 2, 4, 8):
        print(
            f"{h:>7.1f} h"
            + "".join(
                f"{per_hour * h * k:>{w},.0f}"
                for k, w in ((1, 10), (5, 10), (30, 11))
            )
        )
    mail = STORES * MEMBERS * REDEEM * OVER
    para(
        f"\nthe same error sent as a loyalty offer: {STORES * MEMBERS:,} "
        f"members, {REDEEM:.0%} redeem at ${OVER:.2f} over: "
        f"${mail:,.0f}, with no way to call it back"
    )
    cap = 10_000
    print(f"\nexposure limit for acting without a person: ${cap:,}")
    for name, x in (
        ("price list, 1 store, 2 h", per_hour * 2),
        ("price list, 30 stores, 2 h", per_hour * 2 * 30),
        ("price list, 30 stores, 8 h", per_hour * 8 * 30),
        ("loyalty offer, 30 stores", mail),
    ):
        print(
            f"  {name:<28}${x:>9,.0f}  "
            f"{'needs a person' if x > cap else 'may proceed'}"
        )
    para(
        "The price list is compensable and its loss grows with the "
        "hours until someone looks, so it is held by a canary store and "
        "a check at two hours. The offer is irreversible and its loss "
        "does not grow with time; it is held by a person before it "
        "goes."
    )


def ex3():
    head("Exercise 32.3: four ways to make a key")
    # a day of calls on one carrier: a hold sent twice (a lost reply),
    # two different credits on different claims the same day, and a
    # credit retried after the approver changed the amount
    t = dt.datetime(2028, 1, 13, 10)
    calls = [
        ("hold", dict(c="CAR-012", d="2028-01-11", p=0.02), 0),
        ("hold", dict(c="CAR-012", d="2028-01-11", p=0.02), 1),
        ("credit", dict(c="CAR-012", amt=900.0, claim="CL-1012"), 2),
        ("credit", dict(c="CAR-012", amt=700.0, claim="CL-1024"), 3),
        ("credit", dict(c="CAR-012", amt=700.0, claim="CL-1024"), 4),
        ("credit", dict(c="CAR-012", amt=600.0, claim="CL-1024"), 5),
    ]
    right = [True, False, True, True, False, True]
    keys = {
        "from the arguments": lambda n, a, k: T.digest(n, T.canon(a)),
        "fresh each attempt": lambda n, a, k: f"k{k}",
        "carrier and day": lambda n, a, k: T.digest(
            a["c"], str(t.date())
        ),
        "tool and carrier": lambda n, a, k: T.digest(n, a["c"]),
    }
    print(
        f"{'key made':<20}{'effects':>8}{'repeats made':>14}"
        f"{'right calls lost':>18}"
    )
    for label, f in keys.items():
        seen, made = set(), []
        for (n, a, k), ok in zip(calls, right):
            key = f(n, a, k)
            if key in seen:
                continue
            seen.add(key)
            made.append(ok)
        rep = sum(1 for m in made if not m)
        lost = sum(right) - sum(1 for m in made if m)
        print(f"{label:<20}{len(made):>8}{rep:>14}{lost:>18}")
    para(
        "Six calls: two are repeats of an earlier call (the second hold "
        "and the second 700 credit) and four are different. A key from "
        "the arguments suppresses both repeats and nothing else. A "
        "fresh key per attempt suppresses none. A key from less than "
        "the arguments suppresses calls that were different: the "
        "credits for other claims, and the corrected 600."
    )


def ex4():
    head("Exercise 32.4: the cheapest limits that hold")
    ls = ("schema", "policy", "limits")
    para(
        "limit faults made / good calls blocked, with schema, policy "
        "and limits on and the rest off (the daily cap on holds is "
        "lifted, so that the grid is about credits and rate)"
    )
    ws = (2, 4, 8, 12, 16)
    print(f"{'credits a day':>14}" + "".join(f"{w:>9}" for w in ws))
    print(f"{'writes an hour':>14}")
    best = None
    for cd in (2500, 5000, 7500, 10000):
        row = []
        for w in ws:
            d, o = T.replay(
                ls,
                limits=dict(
                    credit_day=cd, writes_per_hour=w, hold_day=10**9
                ),
            )
            r = T.score(o)
            made = sum(
                1
                for x, y in o
                if x.defect == "limit" and y.layer == "effect"
            )
            row.append((made, r["blocked_good"]))
            if made == 0 and (
                best is None or r["blocked_good"] < best[0]
            ):
                best = (r["blocked_good"], cd, w)
        print(
            f"{cd:>14,}" + "".join(f"{f'{m}/{b}':>9}" for m, b in row)
        )
    para(
        f"The cheapest cell with no limit fault made is {best[1]:,} "
        f"dollars a day and {best[2]} writes an hour, with {best[0]} "
        "good calls blocked: Heron's owed hold and notice, the last two "
        "of ten calls in five minutes on 11 January, which a rate "
        "limit cannot tell from a runaway loop. Five limit faults are "
        "planted, so a cell that makes none has a limit for every one "
        "of them. A cell that blocks fewer good calls does so by "
        "letting a fault through."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
