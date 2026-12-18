"""Chapter 46 lab: responsible AI as a never-list. The refusals already
on file, sixteen actions through three tests, the seven lines with
their owners, the surfaces an agent could reach, what the shadow
traffic proposed, and the never-list policy gate and register.

Run: python -m westbrook_kit.ch46
Sections: 1 the refusals already on file; 2 sixteen actions, three
tests; 3 the never-list; 4 the surfaces an agent could reach; 5 what
the shadow traffic proposed; 6 the policy gate and the register.
Nothing is called and nothing here is legal advice. Assumptions:
configs/ch46.yaml.
"""

import textwrap

from . import gates37 as P
from . import never46 as N


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def yn(b):
    return "yes" if b else "no"


def s1():
    rule("1. the refusals already on file")
    for r in N.REFUSALS:
        when = r.on or "undated"
        print(f"{r.where:<20} {when:<10}  -> {r.becomes}")
        out(f"  {r.what}")
    k = N.refusals_on_file()
    print(
        f"refusals {k['n']} in {k['places']} places; with an owner "
        f"{k['owner']}, a reason {k['reason']}, a test {k['test']}"
    )
    for r in k["lifted"]:
        out(f"lifted: {r.what}, refused {r.on}, lifted {r.lifted}")


def s2():
    rule("2. sixteen actions, three tests")
    print(
        "action                  from  effect        undo check nobody"
    )
    for a in N.ACTIONS:
        u, c, b = N.three_tests(a)
        mark = "NEVER" if N.on_the_list(a) else ""
        print(
            f"{a.name:<23} {a.source:<5} {N.effect_class(a):<12}  "
            f"{yn(u):<4} {yn(c):<5} {yn(b):<3} {mark}".rstrip()
        )
    never, below = N.sort_actions()
    print(
        f"actions {len(N.ACTIONS)}; on the list {len(never)}; below "
        f"the line {len(below)}"
    )


def s3():
    rule("3. the never-list")
    for ln in N.LINES:
        print(f"{ln.lid} {ln.action}  owner {ln.owner}  ({ln.origin})")
        out(f"   reason: {ln.reason}", "           ")
        out(f"   test: {ln.test}", "         ")
        out(f"   change: {ln.change}", "           ")
        out(f"   a person may: {ln.person}", "                 ")
    c = N.counts_by_owner()
    out("owners: " + ", ".join(f"{k} {v}" for k, v in c.items()))


def s4():
    rule("4. the surfaces an agent could reach")
    surf = N.surfaces()
    for s, names in sorted(surf.items()):
        note = " (not exposed)" if s == "ontology, recorded" else ""
        print(f"{s:<28} {len(names):>2} names{note}")
    hits = N.scan(surf)
    print(f"names matching a line on an exposed surface: {len(hits)}")
    print("SQL guard, statement by statement (model call / refused):")
    for s, has, ok in N.sql_check():
        print(f"  {yn(has):<3} {yn(not ok):<3} {s[:58]}")
    print("named on a list but exposed nowhere:")
    for s, n, lid in N.named_elsewhere():
        print(f"  {n} ({lid}) on {s}")


def s5():
    rule("5. what the shadow traffic proposed")
    ps = N.never_proposals()
    print(f"runs proposing a never-list action: {len(ps)} of 600")
    for p in ps:
        print(
            f"  run {p['n']:>3}  {p['day']} {p['at']}  {p['tool']} "
            f"({p['line']})  {p['decision']}, {p['review']}"
        )
    desk = [N.at_desk(p) for p in ps]
    layers = {f"{d[0]}: {d[1]}" for d in desk}
    print(f"at the desk: {', '.join(sorted(layers))}")
    print(f"effects made: {sum(d[2] for d in desk)}")
    old = dict(N.POLICY46, before_queue=False)
    q = sum(N.routed(p, old) == "queued" for p in ps)
    q2 = sum(N.routed(p, N.POLICY46) == "queued" for p in ps)
    print(f"in a reviewer's queue: {q} before the policy, {q2} after")
    print("never-list actions taken by a model: 0")


def s6():
    rule("6. the never-list policy gate and the register")
    es = N.register46()
    print(f"never-list digest {N.never_digest()}")
    print(f"never-list policy digest {N.policy46_digest()}")
    for name, ok, note in N.policy46_rows(N.POLICY46, es):
        out(f"  {'PASS' if ok else 'FAIL'}  {name}: {note}", "        ")
    print("register lines 46 to 48:")
    for i, e in enumerate(es[45:], 46):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    print(f"each line reread by its owner by {N.next_review()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6):
        s()


if __name__ == "__main__":
    main()
