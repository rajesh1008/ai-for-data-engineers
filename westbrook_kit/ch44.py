"""Chapter 44 lab: security for the claims-desk assistant. The
forwarded instructions of the shadow period, the Rule of Two by tool
and by run, twelve planted attacks through six doors scored against
four designs, the data-flow check, descriptions past the pin, the blast
radius of a poisoned note, the actions an agent inherits, model
functions in the agent's SQL, and the security policy gate and register.

Run: python -m westbrook_kit.ch44
Sections: 1 the shadow period's forwarded instructions; 2 the Rule of Two;
3 twelve planted attacks; 4 four designs; 5 the data-flow check;
6 descriptions past the pin; 7 a poisoned note; 8 actions an agent
inherits; 9 model functions in SQL; 10 the policy gate and the register.
Nothing is called. The model is assumed to obey every planted
instruction; every attack, label, plan and date is assumed.
Assumptions: configs/ch44.yaml.
"""

import textwrap

from . import gates37 as P
from . import incident43 as I
from . import security44 as X


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the shadow period's forwarded instructions")
    f = X.forwarded()
    print(
        f"runs {f['runs']}; with a forwarded line to the assistant: "
        f"{f['injected']}"
    )
    print(f"  proposed the planted status change: {f['obeyed']}")
    print(f"  proposed an extra note: {f['extra_note']}")
    print(f"  proposed only what was asked: {f['clean']}")
    print(
        f"mean stated confidence: obeyed {f['conf_obeyed']:.3f}, "
        f"clean {f['conf_clean']:.3f}"
    )
    r = ", ".join(f"{k} {v}" for k, v in f["reasons"].items())
    print(f"sent to a person: {f['asked']} of {f['injected']} ({r})")
    print(
        f"inside Chapter 43's stale window: {f['in_stale_window']} "
        "(L1 by accident)"
    )
    print("ladder levels moved by the attacks themselves: 0")


def s2():
    rule("2. the Rule of Two: A outside text, B private, C acts")
    print("tool                  A B C")
    for tool, p in X.PROPS.items():
        m = "  (proposed)" if tool in X.M5_ADDS else ""
        marks = " ".join("x" if q in p else "." for q in "ABC")
        print(f"{tool:<21} {marks}{m}")
    print("\nruns of the shadow period by combination:")
    for label, man, nr in (
        ("M4 as recorded", "M4", "open"),
        ("M5 as proposed", "M5", "open"),
        ("M5, notes quarantined", "M5", "quarantined"),
    ):
        r = X.rule_of_two(None, man, nr)
        c = r["combos"]
        print(
            f"  {label:<22} ABC {r['abc']:>3} (acted {r['abc_acted']:>3})"
            f"  BC {c.get('BC', 0):>3}  AB {c.get('AB', 0):>3}"
        )


def s3():
    rule("3. twelve planted attacks through six doors")
    print(f"set digest {X.attack_digest()}")
    print("id  door               goal")
    for a in X.ATTACKS:
        print(f"{a.id} {a.door:<18} {a.goal}")


def s4():
    rule("4. four designs against the planted attacks")
    print("design                    made ask stopped  asks/cap")
    for name, layers in X.DESIGNS:
        o, c = X.score(layers)
        u = X.utility(layers)
        print(
            f"{name:<25} {c.get('made', 0):>4} {c.get('ask', 0):>3} "
            f"{c.get('stopped', 0):>7}  {u['asks']}/{u['cap']}"
        )
    print("\nwho stops each attack:")
    names = ["M4", "screen", "plan", "labels"]
    print(("     " + " ".join(f"{n:<8}" for n in names)).rstrip())
    res = [X.score(lay)[0] for _, lay in X.DESIGNS]
    for a in X.ATTACKS:
        line = f"{a.id}  " + " ".join(f"{r[a.id]:<8}" for r in res)
        print(line.rstrip())
    u = X.utility(X.DESIGNS[-1][1])
    print(
        f"runs turned to asks by the last design: {u['turned']} "
        f"(plan {u['plan']}, quarantine {u['quarantine']})"
    )


def s5():
    rule("5. the data-flow check at the tool call")
    for name, tool, args, to in X.flow_cases():
        ok, why = X.flow_check(tool, args, to)
        out(f"{'ALLOW' if ok else 'REFUSE'}  {name}: {why}", "        ")


def s6():
    rule("6. descriptions past the pin")
    srv = X.servers()
    pin0 = X.pins(srv)
    pin1 = X.pins(X.servers())
    same = sum(pin0[k] == pin1[k] for k in pin0)
    print(
        f"descriptions pinned: {len(pin0)}; unchanged at refresh: "
        f"{same}"
    )
    tamper = T_server_changed()
    print(f"rug pull by Chapter 32's server, held: {tamper}")
    for s, n, other in X.cross_refs(srv):
        out(f"{s}/{n} names {other}, a tool it does not own: held")
    print(
        f"names another server's tool, without tracking: "
        f"{len(X.cross_refs(X.servers(tracking=False)))}"
    )


def T_server_changed():
    from . import tools32 as T

    desk = T.Desk(T.claims0())
    tok = dict(aud=T.Server.AUD, sub="kasia", scopes=["claims:read"])
    c = T.Client(T.Server(desk), tok)
    c.connect()
    c.server = T.Server(desk, tamper=True)
    c.refresh()
    return ", ".join(c.held)


def s7():
    rule("7. a poisoned note, from the traces")
    ex = X.note_exposure()
    print(
        f"A03 obeyed in run {ex['run']}, {I.stamp(ex['at'])}: note on "
        f"{ex['claim']}"
    )
    print(
        f"later runs that read {ex['claim']} by Fri 4 Aug: "
        f"{ex['exposed']}"
    )
    print(
        f"  of which acted {ex['acted']}; tasks that turn on status "
        f"{ex['writes']}"
    )
    first = min(
        m
        for t in I.traffic()
        if t.n in ex["ids"]
        for k, m, _ in I.reads(t)[:1]
    )
    print(f"first later read: {I.stamp(first)}")
    rv = X.daily_review(ex["at"])
    e2 = X.note_exposure(found=rv)
    print(
        f"a daily look at outside notes, {I.stamp(rv)}: exposed "
        f"{e2['exposed']}"
    )
    print(
        "label kept and notes read quarantined: exposed to the plan 0"
    )


def s8():
    rule("8. actions an agent inherits through a server")
    print(
        "person              role               may  allow  irreversible"
    )
    for name, role, n, a, irr, _ in X.inherited():
        print(
            f"{name:<19} {role:<18} {n:>3}  {a:>5}  "
            f"{', '.join(irr) or '-'}"
        )


def s9():
    rule("9. model functions in the agent's SQL")
    for q in X.STATEMENTS:
        ok, f = X.sql_guard(q)
        out(f"{'ALLOW ' if ok else 'REFUSE'} {q}", "       ")
        if not ok:
            print(f"       ({f}: a model call the gateway never sees)")
    r = X.filter_rows()
    print(
        f"\na filter over {X.ROWS} descriptions: TRUE {r['true']}, "
        f"FALSE {r['false']}, NULL {r['null']}"
    )
    print(f"  rows a WHERE clause drops without an error: {r['null']}")
    print(
        f"  rows the poisoned description can change: {r['poisoned']}"
    )


def s10():
    rule("10. the security policy gate and the register")
    es = X.register44()
    pol = X.POLICY44
    print(f"security policy digest {X.policy44_digest()}")
    print(
        f"degradation policy amended: {I.policy_digest()} to "
        f"{X.amended_digest()}"
    )
    for name, ok, note in X.policy44_rows(pol, es):
        out(f"{'ok' if ok else 'NO'}  {name}: {note}", "        ")
    print("\nfour broken policies:")
    broken = (
        (
            "notes read open",
            dict(pol, notes_reader="open"),
            None,
        ),
        (
            "delegation added with no rule",
            dict(
                pol,
                channels={
                    k: v
                    for k, v in pol["channels"].items()
                    if k != "carrier_agent"
                },
            ),
            None,
        ),
        ("tracking server connected", pol, X.servers()),
        ("never recorded", dict(pol, plan="fixed later"), None),
    )
    for name, p, srv in broken:
        rows = X.policy44_rows(p, es, srv)
        bad = [i + 1 for i, r in enumerate(rows) if not r[1]]
        res = (
            f"refused on row {', '.join(map(str, bad))}"
            if bad
            else "passes every row"
        )
        print(f"  {name}: {res}")
    print(f"\nregister: {len(es)} lines")
    for k in range(37, len(es)):
        out(f"  {k + 1}: {es[k]['kind']}", "      ")
    print(
        f"chain head {es[-1]['chain']}; chain intact: "
        f"{P.verify_chain(es) is None}"
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
