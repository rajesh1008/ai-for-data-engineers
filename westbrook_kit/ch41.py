"""Chapter 41 lab: the surface and the brain of the claims-desk
assistant. The four parts and what each owns; the catalogue as a
search and as an allowlist; the allowlist and the routes as fields of
a manifest (M4), a gate of ten rows and the register before the apply;
the model gateway's routes and its calendar; a key rotation rehearsed
on twenty days of traffic; the workbench's card and queue; the portal's
front door; a quiet edit to the allowlist; and the register.

Run: python -m westbrook_kit.ch41
Sections: 1 the four parts and the estate; 2 the catalogue; 3 M4 and
the gate; 4 the model gateway; 5 a key rotation; 6 the workbench; 7 the
portal; 8 a quiet edit; 9 the register.
Nothing is deployed and no model is called. The traffic is synthetic;
every asset, label, owner, route, key lifetime, retirement date, quota
and review capacity is assumed. Assumptions: configs/ch41.yaml.
"""

import textwrap

from . import entitle33 as E
from . import gates37 as P
from . import release40 as R
from . import surface41 as V
from . import trace39 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def rows_print(rows):
    for name, ok, det in rows:
        print(f"  {'ok ' if ok else 'NO '} {name}")
        print(f"        {det}")


def es_for(new):
    """The register with the allowances for a manifest and its own
    line, so that only the contents of the manifest can refuse it."""
    es = V.register41_base()
    for f, a, b, who in V.proposals(R.M2, new):
        es = P.append_event(
            es,
            V.GATE,
            f.split(".")[-1],
            a,
            b,
            V.ALLOWED_ON,
            f"allowed by {who}",
        )
    return V.release_line(
        es, V.RECORDED_ON, "release R-3: manifest", R.mdigest(new)
    )


def after_plan(est):
    pl = R.plan(V.DESIRED41, est.infra)
    done = R.apply(pl, R.plan_digest(pl), est.infra)
    import dataclasses

    return dataclasses.replace(est, infra=done)


def s1():
    rule("1. the four parts, and the estate on Monday 19 June")
    print(f"{'part':<14}{'owner':<17}{'the manifest holds'}")
    for part, who, holds in (
        ("workbench", "Kasia Dziedzic", "its build, in `surface`"),
        ("portal", "Erik Lundgren", "its build, in `surface`"),
        (
            "catalogue",
            "Carmen Figueroa",
            "the allowlist and its digest",
        ),
        (
            "model gateway",
            "Erik Lundgren",
            "the routes and their digest",
        ),
    ):
        print(f"{part:<14}{who:<17}{holds}")
    est = V.estate41()
    pl = R.plan(V.DESIRED41, est.infra)
    print(f"\nplan against what is there: {len(pl)} changes")
    for k, a, b in pl:
        print(f"  {k}")
        print(f"      declared {a!r}")
        print(f"      found    {b!r}")
    print(f"saved plan digest {R.plan_digest(pl)}")
    left = R.plan(V.DESIRED41, after_plan(est).infra)
    print(f"apply the saved plan: {len(left)} left")
    out(
        "Three differences were made by hand: the portal can reach the "
        "model endpoint as well as the assistant's API, the gateway "
        "honours a new key and the old one at the same instant, and "
        "the catalogue's allowlist can be edited in a console. The "
        "plan finds all three."
    )


def s2():
    rule("2. the catalogue, as a search and as an allowlist")
    g = V.gaps()
    print(f"assets in the catalogue: {len(V.CATALOGUE)}")
    print(f"  with no label:           {len(g['unlabelled'])}")
    print(f"  with no owner in post:   {len(g['orphans'])}")
    dis = V.discovery()
    al = V.allowlist()
    print(f"\n{'policy':<22}{'reach':>6}{'sensitive':>11}  of which")
    ds = [a.name for a in dis if V.sensitive(a)]
    als = [a.name for a in al if V.sensitive(a)]
    print(
        f"{'discovery':<22}{len(dis):>6}{len(ds):>11}  {len(ds)} unlabelled"
    )
    print(f"{'allowlist':<22}{len(al):>6}{len(als):>11}")
    print("\nfound by discovery, labelled nothing, holding more:")
    for n in ds:
        a = V.BY_NAME[n]
        print(f"  {n:<22}holds {V.truth(a):<9}owner {a.owner or '-'}")
    print("\nthe allowlist, and who may read it as the handler's role:")
    for a in al:
        print(
            f"  {a.name:<20}{a.kind:<9}{a.label:<9}"
            f"{V.readable(a.label, V.ROLE)}"
        )
    out(
        "A search finds 15 of the 22 assets, and four of the 15 hold "
        "customer or personal data that nobody has labelled. The "
        "allowlist has five assets, none sensitive."
    )


def s3():
    rule("3. M4 and the gate")
    est = V.estate41()
    print(f"M2 {R.mdigest(R.M2)} to M4 {R.mdigest(V.M4)}")
    out(f"fields that differ: {', '.join(R.changed(R.M2, V.M4))}", "  ")
    print(
        f"catalogue digest {V.M4['catalogue_digest']}, "
        f"routes digest {V.M4['routes_digest']}"
    )
    print("\nthe three allowances (register lines 19 to 21):")
    es = V.register41()
    for i in (18, 19, 20):
        print(f"  {i + 1}: {es[i]['kind'][:60]}")
    out(f"22: {es[21]['kind']}", "      ")
    print("\nM4, staging, Wed 21 Jun, estate as found:")
    rows = V.rows41(est, R.M2, V.M4, es, V.RECORDED_ON)
    rows_print(rows[-3:])
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    est2 = after_plan(est)
    rows = V.rows41(est2, R.M2, V.M4, es, V.RECORDED_ON)
    print("\nM4, staging, after the saved plan is applied:")
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    print(
        "\nM4a, the handlers' request: claims_notes on the allowlist,"
    )
    print("with its allowances and its line, after the plan:")
    es_a = es_for(V.M4A)
    rows = V.rows41(est2, R.M2, V.M4A, es_a, V.RECORDED_ON)
    rows_print([r for r in rows if not r[1]])
    print(f"  gate: {'passes' if R.passes(rows) else 'refuses'}")
    out(
        "The estate's plan stops M4 until the saved plan is applied. "
        "The handlers' request is refused on two rows that Carmen "
        "Figueroa's allowance would not change: the asset has no label "
        "and so no role may read it."
    )


def s4():
    rule("4. the model gateway: routes, and a calendar")
    for logical, asked in (
        ("claims-model", None),
        ("claims-embed", None),
        ("claims-model", "claims-model-latest"),
        ("claims-model", "claims-model-b@2028-06"),
        ("claims-vision", None),
    ):
        st, why = V.resolve(V.M4["routes"], logical, asked)
        asked_s = asked or "-"
        print(f"  {logical:<14}asks {asked_s}")
        print(f"      {st} {why}")
    print(
        f"\n{'model':<24}{'notice':<12}{'retires':<12}{'left':>5}"
        f"{'refused from':>14}"
    )
    for m in V.RETIRES:
        n = V.NOTICED.get(m, "-")
        left = V.days_left(m, V.NOTICE_ON)
        print(
            f"{m:<24}{n:<12}{V.RETIRES[m]:<12}"
            f"{left if left is not None else '-':>5}"
            f"{V.stale_after(m):>14}"
        )
    print("(left: days from Fri 23 Jun 2028)")
    old = [a.name for a in V.CATALOGUE if a.embed == V.EMBED_OLD]
    print(f"\nindices built with {V.EMBED_OLD}:")
    print(f"  {', '.join(old)}")
    print(f"  on the allowlist: {sum(n in V.ALLOW for n in old)}")
    est = after_plan(V.estate41())
    es = V.register41()
    for on in ("2028-06-21", "2028-10-31", "2028-11-02"):
        rows = V.rows41(est, R.M2, V.M4, es, on)
        print(f"\nthe gate on {on}, rows 7 and 9:")
        for r in (rows[6], rows[8]):
            print(f"  {'ok ' if r[1] else 'NO '} {r[2]}")
    out(
        "The caller never names a model, and an alias is refused "
        "before anything else. The way back in M2 is claims-model-a, "
        "which the provider retires on 31 December; from Wednesday 1 "
        "November the gate would refuse to carry M2 as a rollback "
        "target."
    )


def s5():
    rule("5. a key rotation, rehearsed on twenty days")
    cs = V.rotation_calls()
    print(f"calls to the model in the twenty days: {len(cs)}")
    print(
        f"rotation at 11:10, two replicas, lag up to "
        f"{V.LAG_MAX:.0f} minutes"
    )
    print(
        f"\n{'old key stays':<15}{'failed calls':>13}{'runs hit':>10}"
    )
    for ov in (0, 2, 3, V.OVERLAP_MIN):
        r = V.rotation_study(ov)
        print(f"{ov:>3} minutes    {r['failed']:>13}{r['runs']:>10}")
    print(
        "\nany minute of the working day (480), calls failed on some day:"
    )
    print(f"{'old key stays':<15}{'lag 6':>8}{'lag 12':>8}")
    for ov in (0, 3, V.OVERLAP_MIN):
        a, n = V.rotation_grid(ov)
        b, _ = V.rotation_grid(ov, lag_max=12)
        print(f"{ov:>3} minutes    {a:>8}{b:>8}")
    out(
        "The old key has to outlive the slowest replica. At ten "
        "minutes the rotation fails no call while replicas lag by up "
        "to six, and fails some when they lag by up to twelve."
    )


def s6():
    rule("6. the workbench: the card, the queue and a held day")
    base, cand = R.release_stream()
    old = T.traces()
    cs = [V.card(t) for t in base]
    print(
        f"cards that name their manifest, release weeks: "
        f"{sum(V.complete(c) for c in cs)} of {len(cs)}"
    )
    print(
        f"cards that name their manifest, shadow weeks:  "
        f"{sum(V.complete(V.card(t)) for t in old)} of {len(old)}"
    )
    c = V.card(cand[0])
    print("one card, 14 Jun, candidate arm:")
    for k, v in c.items():
        print(f"  {k:<9}{v}")
    rank, share = V.ask_rank()
    print("\nwrong share of what went to a person, shadow weeks:")
    for r in rank:
        print(f"  {r:<16}{share[r]:.2f}")
    print(
        f"\n{'a handler reviews':<19}{'fifo':>6}{'conf.':>7}"
        f"{'reason':>8}{'best':>6}   of wrong"
    )
    for cap in (V.REVIEW_CAP + 4 * i for i in range(3)):
        q = V.queue_study(cap)
        print(
            f"{cap:>3} a day (of ~15) {q['fifo']:>6}{q['confidence']:>7}"
            f"{q['reason']:>8}{q['oracle']:>6}   {q['wrong']}"
        )
    days = sorted({t.day for t in base})
    print(
        "\nsent to a person on a day, and with every run held from 12:00:"
    )
    for d in (days[2], days[6]):
        a, b = V.hold_load(base, d, 12 * 60)
        print(f"  {R.S.day(d)}: {a} and {b}")
    out(
        "Capacity moves what the handler catches far more than the "
        "order of the queue. Holding every run from noon nearly "
        "doubles the day's queue."
    )


def s7():
    rule("7. the portal's front door")
    print(f"{'case':<32}{'status':>7}  why")
    for name, tok, acc, n in V.portal_cases():
        st, why = V.portal(tok, acc, n)
        print(f"{name:<32}{st:>7}  {why}")
    out(
        "The portal admits a person, counts the person's day and "
        "calls through an exchange, so the rate service sees the "
        "person's rights and not the service's."
    )


def s8():
    rule("8. a quiet edit to the allowlist")
    est = after_plan(V.estate41())
    import dataclasses

    es = V.register41()
    est = R.promote(est, V.M4, "shadow")
    est = dataclasses.replace(est)
    print(
        f"shadow runs {R.NAMES[R.mdigest(est.running['shadow'])]}, "
        f"recorded {est.recorded['shadow']}"
    )
    print(f"reconcile now: {V.reconcile(est) or 'nothing differs'}")
    entry = [V.BY_NAME["claims_notes"].label, "Kasia Dziedzic", 1]
    q = V.quiet_catalogue_edit(est, "shadow", "claims_notes", entry)
    print("\nclaims_notes added in the console, Thu 22 Jun:")
    print(f"  running  {R.mdigest(q.running['shadow'])}")
    print(f"  recorded {q.recorded['shadow']}")
    print(f"  reconcile: {V.reconcile(q)}")
    rows = V.rows41(q, V.M4, V.M4, es, V.NOTICE_ON, "shadow")
    print(f"  next release's first row: {rows[0][1]} ({rows[0][2]})")
    print(
        f"  assets the running allowlist reaches: "
        f"{len(q.running['shadow']['catalogue'])} against "
        f"{len(est.running['shadow']['catalogue'])}"
    )
    out(
        "Comparing the running digest with the recorded one finds an "
        "allowlist edited by hand. It finds it when the check runs; "
        "until then the notes are readable."
    )


def s9():
    rule("9. the register after R-3")
    es = V.register41()
    print(f"{'#':>3} {'gate':<5}{'recorded':<12}chain")
    for i, e in enumerate(es, 1):
        if i >= 17:
            print(
                f"{i:>3} {e['gate']:<5}{e['recorded']:<12}{e['chain']}"
            )
    print()
    for i, e in enumerate(es, 1):
        if i >= 19:
            out(f"{i}: {e['kind']}", "    ")
    print(
        f"\nlines {len(es)}; chain intact: "
        f"{P.verify_chain(es) is None}"
    )
    out(
        "Three allowances, the manifest, the rotation and the "
        "provider's notice make six lines. The agent stays in shadow "
        "on M4."
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
