"""Chapter 55 lab: billing figures with freshness and lineage. The
lab builds Westbrook's second-quarter 2029 billing for its five
contracted customers, records every pipeline run as an
OpenLineage-shaped event, reads lineage from the explicit edges, checks
freshness at close, contracts and owners, counts the exceptions open
and the figure that depended on a keyed document, assembles the figure
page, reperforms an auditor's walkthrough on a sample, checks three
versions of the board pack and extends the register.

Run: python -m westbrook_kit.ch55
Sections: 1 the quarter and the figure; 2 lineage from run events; 3
freshness at close; 4 contracts and owners; 5 exceptions and the keyed
figure; 6 the figure page; 7 the walkthrough; 8 the board pack; 9 the
register. Nothing is called; no model, network or vendor. Assumptions:
configs/ch55.yaml.
"""

import textwrap

from . import board55 as B
from . import gates37 as P


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the quarter and the figure (verified: computed from the")
    print("   fixture; rates and the credit rule assumed)")
    ot = B.on_time()
    cr = B.credits()
    print(
        "customer        deliveries  on time   gross ($)    credit ($)"
    )
    for c in cr:
        ok, n = ot[c]
        v = cr[c]
        print(
            f"{c:<15} {n:>10} {float(v['rate']):>7.2%} "
            f"{v['gross']:>11,} {float(v['share']):>4.1%} "
            f"{v['credit']:>9,}"
        )
    f = B.figure()
    print(f"gross billed     ${f['gross']:>13,}")
    print(f"service credits  ${f['credits']:>13,}")
    print(f"net billed       ${f['net']:>13,}")
    below = sum(1 for v in cr.values() if v["share"] > 0)
    out(
        f"{below} of 5 customers below the {float(B.LEVEL):.0%} level; "
        f"credit {float(B.CREDIT_PER_POINT):.1%} of gross per point or "
        f"part, capped at {float(B.CREDIT_CAP):.0%}"
    )
    for c in cr:
        if cr[c]["share"] == 0:
            k, amt = B.margin(c)
            w = "delivery" if k == 1 else "deliveries"
            out(f"{c}: {k} more late {w} would cost ${amt:,}")


def s2():
    rule("2. lineage from run events (verified: read from the events)")
    evs = B.events(rerun=True)
    ex, nv = B.edges(evs), B.edges(evs, explicit=False)
    out(
        f"{len(B.JOBS)} jobs, {len(evs)} run events; explicit edges "
        f"(Lineage Job Facet) {len(ex)}; inputs-times-outputs {len(nv)}"
    )
    print(f"edges the naive reading invents: {len(nv - ex)}")
    for s, d in sorted(nv - ex):
        print(f"  {s} -> {d}")
    print(f"edges the naive reading misses: {len(ex - nv)}")
    for s, d in sorted(ex - nv):
        print(f"  {s} -> {d}")
    up = sorted(B.upstream())
    out(f"upstream of finance.q2_net_billed: {len(up)} nodes")
    src = [u for u in up if "." not in u]
    out(f"  sources outside the lakehouse: {'; '.join(src)}")


def _fresh_table(at, rerun):
    for f in B.freshness(at, rerun):
        print(
            f"  {f['dataset']:<24} {f['last'] or '-':<17} "
            f"{'fresh' if f['fresh'] else 'STALE'}"
        )


def _order(at, rerun):
    evs = [
        e
        for e in B.events(rerun=rerun)
        if e["eventTime"] <= at.isoformat()
    ]
    t = B.last_complete("build_q2_net_billed", evs)
    bad = B.out_of_order(at, rerun)
    print(
        f"  figure job last COMPLETE {t}; built in order: "
        f"{'yes' if not bad else 'no'}"
    )


def s3():
    rule("3. freshness at close (verified: from the events; times")
    print("   assumed)")
    print(f"cut-off {B.CUTOFF:%Y-%m-%d %H:%M:%S}, Chicago")
    print(f"at {B.READY_BY:%Y-%m-%d %H:%M} (first assembly):")
    _fresh_table(B.READY_BY, False)
    _order(B.READY_BY, False)
    p = B.page()
    print(f"page served: {'yes' if p['served'] else 'no'}")
    for b in p["blocks"]:
        print(f"  {b}")
    print(f"at {B.REASSEMBLED:%Y-%m-%d %H:%M} (after the re-run):")
    _fresh_table(B.REASSEMBLED, True)
    _order(B.REASSEMBLED, True)
    p = B.page(B.REASSEMBLED, rerun=True)
    print(f"page served: {'yes' if p['served'] else 'no'}")


def s4():
    rule("4. contracts and owners (verified: Ownership facets against")
    print("   the leavers list; ids and roles assumed)")
    for o in B.owners_check():
        print(
            f"  {o['contract']} {o['dataset']:<24} {o['owner']} "
            f"{o['status']}"
        )
    for k, v in B.LEFT.items():
        out(f"left: {k} ({B.ROLE[k]}), last working day {v}")


def s5():
    rule("5. exceptions open and the keyed figure (verified)")
    ex = B.exceptions()
    f = B.figure()
    out(
        f"proofs of delivery in the exception queue at close: "
        f"{ex['pod_open']}, billed ${ex['pod_amount']:,} on the TMS "
        "delivery event"
    )
    share = float(ex["keyed_amount"] / f["gross"])
    out(
        f"lines priced from the keyed amendment: {ex['keyed_lines']}, "
        f"${ex['keyed_amount']:,} ({share:.1%} of gross)"
    )
    out(
        f"second-person check, keyed against signed: "
        f"{'agrees' if ex['keyed_check'] else 'DIFFERS'} "
        f"(${B.KEYED_AMENDMENT} keyed, ${B.SIGNED_AMENDMENT} signed)"
    )


def s6():
    rule("6. the figure page (verified: assembled at 08:00)")
    p = B.page(B.REASSEMBLED, rerun=True)
    f = p["figure"]
    ex = p["exceptions"]
    rows = (
        ("figure", f"Q2 2029 net billed ${f['net']:,}"),
        (
            "lineage",
            f"{len(p['lineage'])} upstream nodes, {len(B.JOBS)} jobs",
        ),
        (
            "contracts",
            f"{len(p['owners'])} in force, "
            f"{sum(o['status'] != 'active' for o in p['owners'])} "
            "reassigned",
        ),
        (
            "freshness",
            f"{sum(x['fresh'] for x in p['freshness'])} of "
            f"{len(p['freshness'])} fresh at assembly",
        ),
        ("exceptions", f"{ex['pod_open']} PODs open, named owner"),
        ("keyed", f"${ex['keyed_amount']:,} from one keyed amendment"),
        ("status", "served" if p["served"] else "withheld"),
    )
    for k, v in rows:
        print(f"  {k:<11} {v}")
    print(f"digest {P.digest({k: v for k, v in rows})}")


def s7():
    rule("7. the walkthrough (verified: reperformed from documents)")
    w = B.walk()
    agree = sum(x["agrees"] for x in w)
    amended = sum(x["amended"] for x in w)
    out(
        f"{len(w)} lines sampled by SHA-256 order; {agree} reperformed "
        f"amounts agree; {amended} priced from the amendment; "
        f"{w[0]['hops']} hops each"
    )
    by = {}
    for x in w:
        by[x["customer"]] = by.get(x["customer"], 0) + 1
    out("by customer: " + ", ".join(f"{k} {v}" for k, v in by.items()))
    for x in w[:5]:
        print(
            f"  {x['sid']} {x['customer']:<15} {x['billed']:>8} "
            f"{x['reperformed']:>8} {'agrees' if x['agrees'] else 'DIFF'}"
        )
    print(f"  ... {len(w) - 5} more")


def s8():
    rule("8. the board pack (verified: checked line by line)")
    for v in (1, 2, 3):
        bad = B.check_pack(B.pack(v))
        n = len(bad)
        print(
            f"version {v}: {len(B.pack(v))} lines, {n} "
            f"failure{'' if n == 1 else 's'}"
        )
        for b in bad:
            out(f"  {b}", ind="      ")


def s9():
    rule("9. the register (verified: hash chain)")
    es = B.register55()
    for i, e in enumerate(es[72:], start=73):
        out(f"{i:>4} {e['recorded']} {e['kind']}", ind="       ")
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain "
        f"{'intact' if v is None else f'broken at {v}'}; head "
        f"{es[-1]['chain']}"
    )
    print(f"earlier head (line 72) {es[71]['chain']}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
