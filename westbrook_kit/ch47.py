"""Chapter 47 lab: build, buy and integration without capture. What
Westbrook holds and where each never-list line runs, three options on
the same questions, an exit test against each, what an exit costs,
open standards as exit insurance and a standard that moves, and the
ownership policy gate and register.

Run: python -m westbrook_kit.ch47
Sections: 1 what Westbrook holds, and where the lines run; 2 three
options, the same questions; 3 the exit test; 4 what an exit costs,
and what each option keeps running; 5 open standards as exit
insurance, and a standard that moves; 6 the ownership policy gate and
the register. Nothing is called. Assumptions: configs/ch47.yaml.
"""

import textwrap

from . import exit47 as E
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
    rule("1. what Westbrook holds, and where the lines run")
    h = E.holdings()
    k = h["kinds"]
    print(
        f"definitions {h['definitions']}: objects {k['object']}, links "
        f"{k['link']}, actions {k['action']}, metrics {k['metric']}"
    )
    print(f"submission criteria on the actions: {h['criteria']}")
    print(
        f"never-list lines {h['lines']}; desk tools {h['tools']}; "
        f"credentials {h['credentials']}"
    )
    print(
        f"register lines {h['register']}, head {h['head']}; shadow "
        f"traces {h['traces']}"
    )
    print(
        f"golden set {h['golden']} questions, digest "
        f"{h['golden_digest']}; memory stores {h['memory_stores']}"
    )
    print("where each line's test runs:")
    for ln in N.LINES:
        print(
            f"  {ln.lid} {ln.action:<23} {', '.join(E.enforced_by(ln))}"
        )
    print("every component above is built and run by Westbrook")


def s2():
    rule("2. three options, the same questions")
    qs = (
        "definitions",
        "policy",
        "logs",
        "keys",
        "golden",
        "memory",
        "runtime",
    )
    print((" " * 14 + "".join(f"{o:<20}" for o in E.OPTIONS)).rstrip())
    for q in qs:
        cells = [
            f"{E.PLACEMENT[o][q][0]}/{E.PLACEMENT[o][q][1]}"
            for o in E.OPTIONS
        ]
        print(f"{q:<14}" + "".join(f"{c:<20}" for c in cells).rstrip())
    for o in E.OPTIONS:
        print(
            f"lines held by Westbrook, {o}: {len(E.lines_held(o))} of 7"
        )


def s3():
    rule("3. the exit test")
    for o in E.OPTIONS:
        r = E.exit_test(o)
        d, ln, lg = r["definitions"], r["lines"], r["logs"]
        cu, k, g, m = r["cutover"], r["keys"], r["golden"], r["memory"]
        chain = "intact" if lg["chain"] is None else lg["chain"]
        print(f"-- {o}")
        print(
            f"  definitions kept {d['kept']} of {d['n']}; criteria lost "
            f"{d['criteria']}; owners lost {d['owners']}"
        )
        if d["lost"]:
            out("  changed: " + ", ".join(d["lost"]), "      ")
        print(
            f"  names an agent reaches {ln['exposed']}; matching a line "
            f"{len(ln['hits'])}"
        )
        for s, n, lid in ln["hits"]:
            print(f"    {n} ({lid}) on {s}")
        if ln["ontology_exposed"]:
            out(
                "  ontology actions exposed: "
                + ", ".join(ln["ontology_exposed"]),
                "      ",
            )
        print(
            f"  asks with their reviewer after export {lg['reviewed']} "
            f"of {lg['asks']}; register {chain}"
        )
        print(
            f"  waiting at the cutover {len(cu['waiting'])}: carried "
            f"{cu['carried']}, lost {cu['lost']}, asked twice "
            f"{cu['asked_twice']}"
        )
        print(
            f"  credentials Westbrook rotates {k['rotate']} of {k['n']}"
        )
        print(
            f"  golden set {g['n']} ({g['digest']}), Westbrook's: "
            f"{yn(g['held'])}; memory columns {m['columns']} of 5"
        )
    w = E.in_flight()
    out(
        f"waiting asks at {E.CUTOVER_DAY} 16:00: "
        + ", ".join(
            f"run {t.n} from {E.I.hhmm(E.R.start_minute(t))}" for t in w
        )
    )
    print(
        f"exit test digest ({E.CHOSEN}) {E.exit_digest(E.exit_test(E.CHOSEN))}"
    )


def s4():
    rule("4. what an exit costs, and what each option keeps running")
    for o in E.OPTIONS:
        rows, total, lost = E.exit_cost(E.exit_test(o))
        print(f"-- {o}")
        for name, n, e in rows:
            if n:
                print(f"  {name:<32} {n:>3} x {e:>4} = {n * e:>5}")
        print(
            f"  exit cost {total} person-days; review history lost {lost}"
        )
        print(f"  components Westbrook runs: {len(E.RUNS[o])}")
    out(
        "runs under contracts and not under the offer: "
        + ", ".join(
            c for c in E.RUNS["contracts"] if c not in E.RUNS["buy"]
        )
    )


def s5():
    rule(
        "5. open standards as exit insurance, and a standard that moves"
    )
    for ly in E.LAYERS:
        std = ly.standard or "none"
        print(f"  {ly.name:<21} {ly.supplier:<12} {std}")
    for o in (E.CHOSEN, E.OFFER):
        ls = E.layers_for(o)
        top, n, tot = E.concentration(ls)
        top2, n2, _ = E.concentration(ls, E.MERGER)
        print(
            f"{o}: largest supplier {top} {n} of {tot}; merged "
            f"{top2} {n2}"
        )
        print(
            f"  layers with an open exit: {len(E.open_exits(ls))} of {tot}"
        )
    print(
        "the offer's MCP server against the 2026-07-28 specification:"
    )
    for f, st in E.protocol_drift():
        print(f"  {f:<28} {st}")
    n = sum(st != "unchanged" for _, st in E.protocol_drift())
    print(
        f"features the host adapter must translate or refuse: {n} of 5"
    )


def s6():
    rule("6. the ownership policy gate and the register")
    es = E.register47()
    print(f"ownership policy digest {E.policy47_digest()}")
    for o in (E.CHOSEN, E.OFFER):
        print(f"-- gate on {o}")
        for name, ok, note in E.policy47_rows(o, es):
            out(
                f"  {'PASS' if ok else 'FAIL'}  {name}: {note}",
                "        ",
            )
    print("register lines 49 to 51:")
    for i, e in enumerate(es[48:], 49):
        out(f"  {i} {e['recorded']} {e['kind']}", "       ")
    v = P.verify_chain(es)
    print(
        f"{len(es)} lines; chain {'intact' if v is None else v}; "
        f"head {es[-1]['chain']}"
    )
    print(f"next exit test by {E.next_retest()}")


def main():
    for s in (s1, s2, s3, s4, s5, s6):
        s()


if __name__ == "__main__":
    main()
