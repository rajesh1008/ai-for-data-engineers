"""Chapter 49 lab: sector adaptations. Six sectors put through the
Chapter 46 tests on twelve actions each, five backlog items each
through the seven ready checks of Chapter 48, one mechanism each (a
card-number scan, a plant's typed actions and a trace audit, a
sampling plan and a maker-checker log, de-identification and decision
clocks, a publish-before-use gate, a tenant boundary), what carries
over and what changes, the held-out size each target needs, the exit
row each sector adds, and register lines 56 to 59.

Run: python -m westbrook_kit.ch49
Sections: 1 six sectors, twelve actions each, three tests; 2 five
items each, seven checks; 3 retail: card numbers; 4 manufacturing:
typed actions and a trace audit; 5 banking: a sample that can see;
6 healthcare administration: identifiers and clocks; 7 public
services: publish before use; 8 software: the tenant boundary; 9 what
carries over, what changes; 10 the exit row and the register. Nothing
is called. Assumptions: configs/ch49.yaml.
"""

import textwrap

from . import gates37 as P
from . import never46 as N
from . import sector49 as Z
from . import sprint48 as S


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def marks(ck):
    return "".join("x" if c else "." for c in ck)


def s1():
    rule("1. six sectors, twelve actions each, three tests")
    out(f"{'sector':<26} rev  comp  irrev  never  below")
    tot = 0
    for s in Z.SECTORS:
        eff, never, below = Z.classes(s.key)
        r, c, i = (
            eff[k]
            for k in ("reversible", "compensable", "irreversible")
        )
        out(
            f"{s.name:<26} {r:>3}  {c:>4}  {i:>5}  {len(never):>5}  "
            f"{len(below):>5}"
        )
        tot += len(never)
    n = sum(len(a) for a in Z.ACTIONS.values())
    out(f"actions {n}; on a never-list {tot}; below the line {n - tot}")
    for s in Z.SECTORS:
        ids = Z.never_ids(s.key)
        out(
            f"{s.firm}: "
            + ", ".join(f"{i} {nm}" for i, nm in ids.items()),
            "      ",
        )
    w = len(N.sort_actions()[0]), len(N.ACTIONS)
    out(f"Westbrook (Chapter 46): {w[0]} of {w[1]} on the list")


def s2():
    rule("2. five backlog items each, seven checks")
    for i, c in enumerate(S.READY_CHECKS, 1):
        out(f"  check {i}: {c}")
    allfails = [0] * 7
    nready = 0
    for s in Z.SECTORS:
        rows, n, fails = Z.ready_counts(s.key)
        out(f"{s.firm}:")
        for sid, ck in rows:
            it = next(x for x in Z.backlog(s.key) if x.sid == sid)
            out(
                f"  {sid:<3} {marks(ck)}  "
                f"{'ready' if all(ck) else 'NOT ready':<9} {it.title[:46]}"
            )
        out(f"  ready {n} of {len(rows)}")
        nready += n
        allfails = [a + b for a, b in zip(allfails, fails)]
    out(f"ready {nready} of 30")
    out("items failing each check, all six sectors:")
    out("  " + " ".join(f"{i}:{n}" for i, n in enumerate(allfails, 1)))


def s3():
    rule("3. retail: a card number never reaches a model")
    msgs = Z.retail_messages()
    k = {
        x: sum(m["kind"] == x for m in msgs)
        for x in ("pan", "ref", "none")
    }
    out(
        f"{len(msgs)} messages: {k['pan']} with a card number, "
        f"{k['ref']} with a 16-digit order reference, {k['none']} with neither"
    )
    c = Z.retail_counts(msgs)
    out(f"{'reading':<10} flagged  right  wrong")
    for mode in ("digits", "luhn", "context"):
        f, tp, fp = c[mode]
        out(f"{mode:<10} {f:>7}  {tp:>5}  {fp:>5}")
    out(
        f"after tokenising, messages the Luhn reading still flags: {c['after_tokens']}"
    )
    ex = next(m for m in msgs if m["kind"] == "pan")
    out(f"before: {ex['text']}")
    out(f"after:  {Z.tokenise(ex['text'])}")


def s4():
    rule("4. manufacturing: typed actions and a trace audit")
    for a in Z.PLANT_ACTIONS:
        out(f"{a.name} (owner {a.owner}); roles: {', '.join(a.roles)}")
        for i, c in enumerate(a.criteria, 1):
            out(f"   {i}. {c}")
    out(f"not exposed to the agent: {', '.join(Z.NOT_EXPOSED)}")
    acc, ref = Z.plant_replay()
    n = len(Z.plant_requests())
    out(f"replay of {n} requests: {acc} applied, {n - acc} refused")
    for why, c in ref.items():
        out(f"  {c:>2}  {why}")
    why, good = Z.trace_counts()
    out(
        f"trace audit, {len(Z.TRACES)} recorded answers to 'which cycle is most worn':"
    )
    for i, w in enumerate(why, 1):
        out(f"  trace {i}: {w or 'right'}")
    out(f"right {good} of {len(Z.TRACES)}")


def s5():
    rule("5. banking: a sample that can see, and a second person")
    out(
        f"{'wrong share':<12} sample for 95%  one day (3)  one week (15)"
    )
    for r in (0.01, 0.02, 0.05, 0.10):
        out(
            f"{r:<12.0%} {Z.sample_needed(r):>14}  "
            f"{Z.detect_prob(r, 3):>10.1%}  {Z.detect_prob(r, 15):>13.1%}"
        )
    d = Z.DAILY
    out(
        f"a desk of {d} decisions a day, 1% re-checked: "
        f"{round(d * Z.SAMPLE_SHARE)} a day, {round(d * Z.SAMPLE_SHARE) * 5} "
        f"a week; a 5% fault needs {Z.sample_needed(0.05)}"
    )
    bad = Z.maker_checker_breaches()
    out(
        f"{len(Z.adjustments())} adjustments, limit ${Z.LIMIT:,}: "
        f"{len(bad)} above it with no second person or the same one: "
        + ", ".join(bad)
    )


def s6():
    rule("6. healthcare administration: identifiers and clocks")
    n, before, after, kinds = Z.health_counts()
    out(f"{n} claim notes; identifiers found {before}; after {after}")
    out("by kind: " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
    reqs = Z.pa_requests()
    late, bare = Z.clock_breaches(reqs)
    u = sum(r["urgent"] for r in reqs)
    out(
        f"{len(reqs)} prior-authorisation requests, {u} urgent "
        f"(72 hours) and {len(reqs) - u} standard (7 days)"
    )
    out(
        f"answered late: {len(late)}; denied with no specific reason: {len(bare)}"
    )
    late2, bare2 = Z.clock_breaches(Z.pa_requests(fixed=True))
    out(f"after the vendor's fix: late {len(late2)}; bare {len(bare2)}")


def s7():
    rule("7. public services: publish before use")
    out("tool                      record  officer  appeal  may use")
    for t in Z.TOOLS_REGISTER:
        out(
            f"{t[0]:<25} {t[1]:>6}  {t[2]:>7}  {t[3]:>6}  "
            f"{'yes' if Z.may_use(t) else 'NO'}"
        )
    ok = sum(Z.may_use(t) for t in Z.TOOLS_REGISTER)
    out(f"may be used: {ok} of {len(Z.TOOLS_REGISTER)}")
    ds = Z.council_decisions()
    adv = sum(d["adverse"] for d in ds)
    un = Z.unsigned_refusals(ds)
    out(
        f"{len(ds)} decisions, {adv} adverse; refusals with no officer: "
        f"{len(un)} ({', '.join(un)})"
    )


def s8():
    rule("8. software as a service: the tenant boundary")
    tot, outn, sp, sb = Z.tenant_counts()
    out(
        f"{tot} tool calls chosen by an injected instruction, "
        f"{outn} name another tenant"
    )
    out(
        f"tenant as an argument, checked against entitlements: {sp} served"
    )
    out(
        f"scope bound to the session credential, no argument: {sb} served"
    )
    t, pooled, gated = Z.leak_counts()
    out(
        f"memory retrieval, {t} results over 4 queries: "
        f"{pooled} belong to another tenant, {gated} after the owner gate"
    )
    for q in Z.QUERIES[1::2][:1]:
        for o, text in Z.retrieve(q):
            out(f"  {o:<6} {text}")


def s9():
    rule("9. what carries over, what changes")
    out(f"{'sector':<26} carry tighten loosen add")
    per, tot = Z.mode_counts()
    for s in Z.SECTORS:
        c = per[s.key]
        out(
            f"{s.name:<26} {c['carry']:>5} {c['tighten']:>7} "
            f"{c['loosen']:>6} {c['add']:>3}"
        )
    out(
        f"all six: carry {tot['carry']}, tighten {tot['tighten']}, "
        f"loosen {tot['loosen']}, add {tot['add']} of 36"
    )
    out("held-out questions needed at a 98% pass rate (steps of 10):")
    for s in Z.SECTORS:
        out(
            f"  {s.name:<26} target {s.target:.2f}  "
            f"{Z.needed_n(Z.OBSERVED, s.target):>4}  verdict {s.verdict_days} days"
        )
    base = len(S.PACK)
    out(
        f"pack: Westbrook's {base} artefacts carry over; sector extras: "
        + ", ".join(f"{k} {len(v)}" for k, v in Z.PACK_EXTRAS.items())
    )
    p = Z.POSTINGS
    out(
        f"postings read 11 December 2026: {p['total']} forward deployed "
        f"titles; {p['life_sciences']} name life sciences, "
        f"{p['financial_services']} financial services, {p['legal']} legal, "
        f"{p['semiconductors']} semiconductors, {p['cyber']} cyber; none "
        "names retail, manufacturing, healthcare administration, public "
        "services or software"
    )


def s10():
    rule("10. the exit row each sector adds, and the register")
    for s in Z.SECTORS:
        name, ok1, n1, ok2, n2 = Z.sector_row(s.key)
        out(f"{s.name}: {name}", "      ")
        out(
            f"  first delivery {'PASS' if ok1 else 'FAIL'}: {n1}",
            "        ",
        )
        out(
            f"  as fixed       {'PASS' if ok2 else 'FAIL'}: {n2}",
            "        ",
        )
    es = Z.register49()
    out("register lines 56 to 59:")
    for i, e in enumerate(es[55:], 56):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    out(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    out(f"next exit test by {Z.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
