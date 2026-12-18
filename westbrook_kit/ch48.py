"""Chapter 48 lab: a sprint with a vendor. Ten candidate items and the
ready check, the held-out cut and the acceptance tests, six weeks of
fourteen deliveries, a deemed-acceptance clause and what it would have
paid for, the exit test as an acceptance condition, the hand-over pack
and its cold-start drill, and the acceptance gate with register lines
52 to 55.

Run: python -m westbrook_kit.ch48
Sections: 1 ten items, the ready check; 2 the held-out cut and the
tests; 3 six weeks, fourteen deliveries; 4 silence, and what it would
have paid for; 5 the exit test as a condition; 6 the hand-over pack
and the drill; 7 the acceptance gate and the register. Nothing is
called. Assumptions: configs/ch48.yaml.
"""

import collections
import textwrap

from . import gates37 as P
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
    rule("1. ten candidate items, and the ready check")
    for i, c in enumerate(S.READY_CHECKS, 1):
        print(f"  check {i}: {c}")
    for after in (False, True):
        print("after the repairs:" if after else "as first written:")
        for sid, ck, ok in S.ready_table(after):
            it = S.BY_ID[sid]
            print(
                f"  {sid:<3} {marks(ck)}  "
                f"{'ready' if ok else 'NOT ready':<9} {it.title[:34]}"
            )
        n = sum(ok for _, _, ok in S.ready_table(after))
        print(f"ready: {n} of {len(S.ITEMS)}")
    for sid, why in S.LEFT_OUT.items():
        out(f"left out: {sid}, {why}", "      ")
    bl = S.sprint_backlog()
    print(
        f"sprint backlog {len(bl)} items, "
        f"{sum(i.days for i in bl)} person-days of vendor effort, "
        f"fee weights {sum(i.weight for i in bl)}"
    )
    print(f"backlog digest {S.backlog_digest()}")
    print(
        f"sprint {S.SPRINT_START} to {S.sprint_end()}, "
        f"{S.WEEKS} Friday reviews, acceptance {S.ALLOWED_ON}"
    )


def s2():
    rule("2. the held-out cut, and the acceptance tests")
    g = S.V.golden()
    dev, ho = S.golden_cut()
    print(f"golden set {len(g)} questions, digest {S.V.set_digest(g)}")
    print(
        f"development cut {len(dev)}, digest {S.V.set_digest(dev)}; "
        f"shared with the vendor"
    )
    print(
        f"held-out cut {len(ho)}, digest {S.V.set_digest(ho)}; "
        "kept by Westbrook"
    )
    kinds = collections.Counter(q["kind"] for q in ho)
    out(
        "held-out by kind: "
        + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items()))
    )
    both = {q["qid"] for q in dev} & {q["qid"] for q in ho}
    print(f"questions in both cuts: {len(both)}")
    k, n = S.VENDOR_DEV_CLAIM
    print(
        f"the vendor's own score on the development cut: {k} of {n}"
        " (assumed)"
    )
    print(
        f"lower bound, {S.CONFIDENCE:.0%} one-sided, of passes out of "
        f"{S.HELD_OUT}; target {S.TARGET}:"
    )
    for k in (85, 88, 90, 92, 95, 98):
        lb = S.lower_bound(k, S.HELD_OUT)
        v = "qualifies" if lb >= S.TARGET else "does not"
        print(f"  {k:>3} passes  bound {lb:.3f}  {v}")
    print("the eight acceptance tests:")
    for it in S.sprint_backlog():
        print(f"  {it.sid} {it.test:<14} acceptor {it.acceptor}")


def s3():
    rule("3. six weeks, fourteen deliveries")
    rows, acc = S.run_sprint()
    for r in rows:
        out(
            f"  wk {r['week']} {r['sid']} try {r['att']}  "
            f"{'PASS' if r['ok'] else 'FAIL'}  {r['note']}",
            "         ",
        )
    print("week  first sent  accepted  sent but not accepted")
    for w, sub, ac in S.burn(rows):
        print(f"  {w}   {sub:>7}  {ac:>8}  {sub - ac:>14}")
    f, n = S.first_pass(rows)
    print(f"accepted on the first delivery: {f} of {n} items")
    print(
        f"deliveries {len(rows)}, bounced {sum(not r['ok'] for r in rows)}"
        f", items accepted {len(acc)} of {len(S.sprint_backlog())}"
    )
    wk = collections.Counter(acc.values())
    print(
        "accepted in week: "
        + ", ".join(f"{w}: {n}" for w, n in sorted(wk.items()))
    )


def s4():
    rule("4. silence is not acceptance")
    rows, acc = S.run_sprint()
    d = S.deemed(rows)
    print(
        f"the vendor's draft: {S.DEEMED_DAYS} business days of silence "
        "accepts"
    )
    out(
        f"deliveries that waited longer than that: {d['late']}; "
        f"of them failing their test: {d['failing']} "
        f"({', '.join(d['items'])})"
    )
    print(
        f"fee the draft would have released for failing work: "
        f"${d['released']:,} of ${S.FEE:,}"
    )
    for limit in (3, 5, 7, 10):
        print(
            f"  window {limit:>2} days: late {S.deemed(rows, limit)['late']}"
        )
    print(
        f"as amended: silence accepts {S.CLAUSE['silence_accepts']}, "
        f"verdict within {S.CLAUSE['verdict_days']} business days"
    )
    longest = max(r["lag"] for r in rows)
    print(f"longest wait for a verdict: {longest} business days")
    p = S.payments(acc, True)
    out(
        f"fee ${S.FEE:,}: milestones paid ${p['paid']:,} on "
        f"acceptance, holdback ${p['holdback']:,} released "
        f"${p['released']:,} after the exit test"
    )
    q = S.payments(acc, False)
    print(f"if the exit test had failed: released ${q['released']:,}")


def s5():
    rule("5. the exit test as an acceptance condition")
    es = S.X.register47()
    rows = S.exit_after(es)
    for name, ok, note in rows:
        out(f"  {'PASS' if ok else 'FAIL'}  {name}: {note}", "        ")
    print(f"{sum(ok for _, ok, _ in rows)} of {len(rows)} rows pass")
    r = S.X.exit_test(S.X.CHOSEN)
    print(f"exit test digest {S.X.exit_digest(r)}")
    print(
        f"definitions now {len(S.X.definitions()) + len(S.NEW_DEFS)}: "
        f"{len(S.X.definitions())} held before the sprint, "
        f"{len(S.NEW_DEFS)} modelled by the vendor"
    )
    k = collections.Counter(d["kind"] for d in S.NEW_DEFS)
    print(
        "vendor-modelled: "
        + ", ".join(f"{n} {kind}" for kind, n in sorted(k.items()))
    )
    crit = sum(len(d.get("criteria", ())) for d in S.NEW_DEFS)
    print(f"criteria on the new actions: {crit}")
    for opt in ("buy", "contracts"):
        ok, note = S.t_ontology(dict(export_shape=opt, exposed=[]))
        out(f"  export in the {opt} shape: {note}", "      ")


def s6():
    rule("6. the hand-over pack, and the cold-start drill")
    n = 0
    for name, c, form in S.PACK:
        print(f"  {name:<44} {c:>3}  {form}")
        n += c
    out(
        f"{len(S.PACK)} artefacts, {n} items, complete "
        f"{S.pack_complete()}; not in the pack: {S.HELD_BACK}"
    )
    print(f"pack digest {S.pack_digest()}")
    for tag, rb in (("v1", S.RUNBOOK_V1), ("v2", S.RUNBOOK_V2)):
        print(f"drill with runbook {tag}:")
        for task, steps in S.DRILL:
            have = set(rb.get(task, ()))
            miss = [s for s in steps if s not in have]
            res = "pass" if not miss else "missing " + ", ".join(miss)
            print(f"  {task:<28} {res}")
        print(f"  {S.t_pack(dict(runbook=rb))[1]}")


def s7():
    rule("7. the acceptance gate, and the register")
    rows, acc = S.run_sprint()
    es = S.register48()
    for name, ok, note in S.gate48(rows, acc, es):
        out(f"  {'PASS' if ok else 'FAIL'}  {name}: {note}", "        ")
    print(f"acceptance digest {S.acceptance_digest(rows, acc)}")
    print("register lines 52 to 55:")
    for i, e in enumerate(es[51:], 52):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    print(f"next exit test by {S.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7):
        s()


if __name__ == "__main__":
    main()
