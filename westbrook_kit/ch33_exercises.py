"""Chapter 33 worked exercises.

Run: python -m westbrook_kit.ch33_exercises
33.1 role against entitlement: eight requests, the two questions and
the answer each desk gives; 33.2 what an average gives away, and why
a minimum group size does not stop it; 33.3 what the log row must
hold to build the recall list; 33.4 Harrow & Pike's Pantry: one
supplier's negotiated cost shown to thirty stores' buyers. No model
is called; every row is invented (configs/ch33.yaml)."""

import textwrap

from . import entitle33 as X


def head(t):
    print(f"\n{'=' * 8} {t}")


def para(s):
    print(textwrap.fill(s, 72))


PICK = (3, 5, 9, 14, 18, 25, 30, 32)  # request numbers from the stream


def ex1():
    head("Exercise 33.1: role against entitlement")
    items = {r.n: r for r in X.stream()}
    d0, d1 = X.replay(()), X.replay(X.CHECKS)
    a0 = {a["seq"]: a for a in d0.audit}
    a1 = {a["seq"]: a for a in d1.audit}
    print(
        f"{'req':<4}{'who':<7}{'label':<9}{'role ok':<8}"
        f"{'holds':<6}{'Ch32 desk':<11}{'Ch33 desk'}"
    )
    for n in PICK:
        r = items[n]
        role = X.USERS[r.who][1]
        rok = r.tool in X.ROLE_TOOLS.get(role, ())
        if r.tool == "get_rate":
            st, acc = X.resolve(r.args["account"])
            need = {acc} if acc else set()
        else:
            need = set(X.LANES[r.args["lane"]])
        held = X.entitled_at(r.who, r.t)
        h = (
            "all"
            if need and need <= held
            else "some" if need & held else "none"
        )
        if r.kind == "guess":
            h = "?"
        print(
            f"{n:<4}{r.who:<7}{r.kind:<9}{'yes' if rok else 'no':<8}"
            f"{h:<6}{a0[n]['layer']:<11}{a1[n]['layer']}"
        )
    para(
        "role ok: the role may call the tool; holds: the person holds "
        "the account asked for (all, some or none of the accounts "
        "behind an average; ? for a name that fits three accounts). "
        "The columns on the right are the layer that answered: read "
        "or cache means served, any other is a refusal."
    )


def ex2():
    head("Exercise 33.2: what an average gives away")
    lane = "STL-07>CHI-04"
    accs = X.LANES[lane]
    r = X.rates()
    mon = round(sum(r[(a, lane)] for a in accs) / len(accs), 2)
    new = 2.05  # an eleventh account's rate, assumed
    tue = round(
        (sum(r[(a, lane)] for a in accs) + new) / (len(accs) + 1), 2
    )
    got = X.recover(tue, len(accs) + 1, [mon * len(accs)])
    print(f"{lane}: {len(accs)} accounts, average Monday ${mon:.2f}")
    print(
        f"an eleventh account at ${new:.2f}; average Tuesday "
        f"${tue:.2f}"
    )
    print(
        f"worked out from the two printed averages: ${got:.2f} "
        f"(error ${abs(got - new):.2f})"
    )
    print(
        f"largest error from rounding to the cent: "
        f"${0.005 * (2 * len(accs) + 1):.3f}"
    )
    print("\nminimum group size k (other accounts behind the figure):")
    print(
        f"{'lane':<15}{'accts':>6}"
        + "".join(f"{'k=' + str(k):>7}" for k in (2, 3, 5))
    )
    for ln, s in X.LANES.items():
        print(
            f"{ln:<15}{len(s):>6}"
            + "".join(
                f"{'serve' if len(s) - 1 >= k else 'hold':>7}"
                for k in (2, 3, 5)
            )
        )
    para(
        "A minimum group size stops the two-account average and not "
        "the difference between two large ones a day apart. Rounding "
        "costs the reader a few cents. An average across other "
        "people's accounts is a product with an owner and a schedule, "
        "not an answer to a question."
    )


def ex3():
    head("Exercise 33.3: what the log row must hold")
    d = X.replay(())
    ex = X.exposure(d.served)
    tot = sum(len(v) for v in ex.values())
    pairs = {(p, a) for a, xs in ex.items() for _, p, *_ in xs}
    found = X.found_by_text(d)
    t_fig = sum(v[1] for v in found.values())
    t_pairs = set()
    for a, xs in ex.items():
        hits = set(X.text_search(d.served, a))
        t_pairs |= {(p, a) for n, p, *_ in xs if n in hits}
    print(
        f"{'log holds':<36}{'exposures':>10}{'pairs':>7}"
        f"{'accounts':>9}"
    )
    print(
        f"{'answer text only':<36}{t_fig:>10}{'-':>7}"
        f"{sum(1 for v in found.values() if v[1]):>9}"
    )
    print(
        f"{'text, reader and time':<36}{t_fig:>10}{len(t_pairs):>7}"
        f"{sum(1 for v in found.values() if v[1]):>9}"
    )
    print(
        f"{'text, reader, time, accounts behind':<36}{tot:>10}"
        f"{len(pairs):>7}{len(ex):>9}"
    )
    para(
        "exposures: account-figure pairs shown to someone who did not "
        "hold the account; pairs: distinct reader and account. Text "
        "alone cannot say who was shown a figure. Only a row that "
        "records the accounts behind the figure finds the averages "
        "and the cached averages, and only it says, for each account, "
        "who must be told."
    )


STORES = 30
DAILY = 3_777_547  # Chapter 30's revenue across thirty stores
SHARE = 0.05  # revenue in supplier A's categories (assumed)
COGS = 0.70  # cost of goods as a share of price (assumed)
GIVE = 0.02  # cost points rival suppliers win back (assumed)
PASS = 0.02  # chance a buyer passes the figure on (assumed)
HOURS = (1, 2, 4)  # hours the cached answer was live (assumed)
ASKS = 0.25  # buyers per store asking per hour (assumed)


def ex4():
    head("Exercise 33.4: Harrow & Pike's Pantry, a supplier's cost")
    year = DAILY * SHARE * COGS * GIVE * 365
    para(
        f"revenue ${DAILY:,} a day; supplier A's categories "
        f"{SHARE:.0%} of it; cost {COGS:.0%} of price; if rivals win "
        f"back {GIVE:.0%} of cost: ${year:,.0f} a year"
    )
    print(
        f"\n{'live':>5}{'buyers shown':>14}{'P(reaches a rival)':>20}"
        f"{'expected $/yr':>15}"
    )
    for h in HOURS:
        n = min(STORES, round(STORES * ASKS * h))
        p = 1 - (1 - PASS) ** n
        print(f"{h:>4}h{n:>14}{p:>20.0%}{p * year:>15,.0f}")
    print()
    para(
        "buyers shown: stores whose buyer asked while the cached "
        "answer was live (at most one buyer per store, 30 stores). "
        "Keyed with the reader's scope, the cache serves the answer "
        "to no one who could not have read it, and the row is zero "
        "for every hour."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
