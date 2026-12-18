"""Chapter 41 exercises, worked.

Run: python -m westbrook_kit.ch41_exercises
41.1 who must allow each of five edits to M4 and whether the register
has a line; 41.2 which row of the gate refuses each of six edits;
41.3 how long a migration has, from the provider's notice; 41.4
Harrow & Pike: a per-person quota for the Pantry assistant's portal;
41.5 how long the old key must stay valid.
No model is called and nothing is deployed; every Westbrook figure is
read from surface41, release40 and trace39, and every Harrow & Pike
figure is an assumption listed in configs/ch41.yaml.
"""

import datetime as dt
import textwrap

from . import ch41 as L
from . import gates37 as P
from . import release40 as R
from . import surface41 as V


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 41.1: who must allow each edit to M4")
    es = V.register41()
    m3, m4 = R.M3["model"], V.M4["model"]
    edits = (
        (
            "claims_notes onto the allowlist",
            "catalogue",
            V.digest_of("catalogue", V.M4),
            V.digest_of("catalogue", V.M4A),
        ),
        (
            "embedding route to the old model",
            "routes",
            V.digest_of("routes", V.M4),
            V.digest_of(
                "routes",
                V.manifest41(
                    routes=dict(
                        V.ROUTES_M2, **{"claims-embed": V.EMBED_OLD}
                    )
                ),
            ),
        ),
        (
            "workbench wb-0.9.0 to wb-0.9.1",
            "surface",
            V.digest_of("surface", V.M4),
            P.digest(dict(V.SURFACE, workbench="wb-0.9.1")),
        ),
        (
            "p95_ms_max 14000 to 15000",
            "limits.p95_ms_max",
            14000,
            15000,
        ),
        ("model a to model b", "model", m4, m3),
        ("model b back to model a", "model", m3, m4),
    )
    print(f"{'edit':<34}{'allowed by':<17}line in the register")
    for name, f, a, b in edits:
        who = V.AUTHORITY41[f]
        print(f"{name:<34}{who:<17}{R.ruled(es, f, a, b, who)}")
    out(
        "Each allowance of M4 covers the digest it names and no later "
        "edit to the same field. The move to model b has its line, "
        "number 15; the way back to model a, and every other edit "
        "here, is a proposal first."
    )


def edit_manifests():
    cat = V.catalogue_field(V.ALLOW)
    blank = V.manifest41()
    c = dict(blank["catalogue"])
    c["claims"] = [c["claims"][0], ""] + c["claims"][2:]
    blank = dict(blank, catalogue=c, catalogue_digest=P.digest(c))
    rates = V.manifest41(V.ALLOW + ("rates",))
    return (
        ("claims_notes onto the allowlist", V.M4A),
        ("rates onto the allowlist (labelled)", rates),
        (
            "loads off the allowlist",
            V.manifest41(tuple(n for n in V.ALLOW if n != "loads")),
        ),
        (
            "claims-model route by an alias",
            V.manifest41(
                routes=dict(
                    V.ROUTES_M2,
                    **{"claims-model": "claims-model-latest"},
                )
            ),
        ),
        (
            "embedding route to the old model",
            V.manifest41(
                routes=dict(
                    V.ROUTES_M2, **{"claims-embed": V.EMBED_OLD}
                )
            ),
        ),
        ("owner of claims removed", blank),
    )


def ex2():
    rule("Exercise 41.2: which row refuses each edit to M4")
    est = L.after_plan(V.estate41())
    print("rows 4 to 9 of the gate:")
    for i, n in enumerate(V.ROW_NAMES[3:9], 4):
        print(f"  {i}  {n}")
    print(f"\n{'edit':<38}{'rows that refuse'}")
    for name, m in edit_manifests():
        rows = V.rows41(est, R.M2, m, L.es_for(m), V.RECORDED_ON)
        bad = [str(i + 1) for i, r in enumerate(rows) if not r[1]]
        print(f"{name:<38}{', '.join(bad) or 'none'}")
    rows = V.rows41(est, R.M2, V.M4, L.es_for(V.M4), "2028-11-02")
    bad = [str(i + 1) for i, r in enumerate(rows) if not r[1]]
    print(f"{'M4 itself, on 2 Nov':<38}{', '.join(bad)}")
    out(
        "Each edit is refused by the row written for it and by no "
        "other, except the one that is two faults, and the calendar "
        "refuses M4 itself on 2 November."
    )


def ex3():
    rule("Exercise 41.3: how long a migration has")
    lead = (
        56  # days: staging, shadow and three weeks of canary (assumed)
    )
    print(
        f"{'model':<24}{'notice':>7}{'refused from':>14}"
        f"{'start by':>12}{'days to start':>15}"
    )
    for m in V.NOTICED:
        n = (iso := dt.date.fromisoformat)(V.RETIRES[m]) - iso(
            V.NOTICED[m]
        )
        gate = iso(V.stale_after(m))
        start = gate - dt.timedelta(days=lead)
        print(
            f"{m:<24}{n.days:>7}{gate.isoformat():>14}"
            f"{start.isoformat():>12}"
            f"{(start - iso(V.NOTICED[m])).days:>15}"
        )
    chunks, tok, rate = 48000, 190, 2.0e6
    print("\nre-embedding claims_notes_index:")
    print(
        f"  {chunks:,} chunks at {tok} tokens = "
        f"{chunks * tok / 1e6:.2f}M tokens"
    )
    print(f"  {chunks * tok / rate:.1f} hours at 2M tokens an hour")
    out(
        "The model has 191 days of notice and the embedding model has "
        "130. The two indices built with the old embedding model are "
        "not on the allowlist, so nothing in M4 breaks, but the "
        "migration that has to start first, 14 days after the notice, "
        "is the one nothing in M4 uses."
    )


def hp_requests(user, day):
    g = user % 20
    mean = 60 if g == 0 else 15 if g <= 5 else 4
    return int(2 * mean * V.u(user, day, "hp"))


def ex4():
    rule("Exercise 41.4: Harrow & Pike, a quota on the Pantry portal")
    users, days = 600, 20
    reqs = {
        (u_, d): hp_requests(u_, d)
        for u_ in range(users)
        for d in range(days)
    }
    total = sum(reqs.values())
    heavy = sum(r for (u_, d), r in reqs.items() if u_ % 20 == 0)
    print(
        f"{users} users, {days} days, {total:,} requests; the 5% "
        f"heaviest send {heavy / total:.0%}"
    )
    print(
        f"\n{'quota a day':>12}{'refused':>9}{'share':>8}"
        f"{'users touched':>15}"
    )
    for q in (20, 40, 60):
        ref = sum(max(0, r - q) for r in reqs.values())
        touched = len({u_ for (u_, d), r in reqs.items() if r > q})
        print(f"{q:>12}{ref:>9,}{ref / total:>8.1%}{touched:>15}")
    out(
        "At 40 a day the quota touches the 30 heaviest users and "
        "refuses 14.6% of requests; at 20 it touches 180 people. All "
        "of this is assumed: the mix of light, medium and heavy users "
        "and their means of 4, 15 and 60 requests a day."
    )


def ex5():
    rule("Exercise 41.5: how long the old key must stay valid")
    print(
        f"{'old key stays':<15}{'lag 6':>8}{'lag 12':>8}  (of 480 minutes)"
    )
    for ov in (0, 3, 6, 10, 12):
        a, _ = V.rotation_grid(ov)
        b, _ = V.rotation_grid(ov, lag_max=12)
        print(f"{ov:>3} minutes    {a:>8}{b:>8}")
    out(
        "The rule is not a number of minutes. The old key has to "
        "outlive the slowest replica, which the lab can only assume, "
        "so the figure to measure is the lag, and the overlap follows "
        "from it."
    )


def main():
    for f in (ex1, ex2, ex3, ex4, ex5):
        f()


if __name__ == "__main__":
    main()
