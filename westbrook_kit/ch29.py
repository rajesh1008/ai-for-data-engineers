"""Chapter 29 lab: a question that needs a number computed over rows,
and the path from a generated query to an answer that can be released:
the semantic layer, the checks a query passes before it runs, row and
column entitlement, a resolved carrier, the checks a result passes
before it is shown, a judged question set that includes refusals, and a
bounded analytical loop with a log that can be replayed.

Run: python -m westbrook_kit.ch29
Sections: 1 the warehouse; 2 one question, two definitions; 3 the
validator; 4 roles, rows and a view; 5 which carrier; 6 result checks;
7 the judged set and four ways of running it; 8 where each trap is
caught; 9 an analytical loop; 10 one answer in full.
No model is called: the generator is a fixture that returns a right
query with an assumed probability. Every row is invented. Assumptions:
configs/ch29.yaml.
"""

import textwrap
from collections import Counter
from functools import lru_cache

from . import analyst as A
from . import sqlgov as Q


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(
        textwrap.fill(
            s, 72, subsequent_indent="    ", break_on_hyphens=False
        )
    )


@lru_cache(maxsize=None)
def data():
    return Q.make_data()


@lru_cache(maxsize=None)
def questions():
    return A.make_questions(data())


@lru_cache(maxsize=None)
def results(arm, p_right=A.P_RIGHT, p_pick=A.P_PICK):
    return A.run_arm(arm, data(), questions(), p_right, p_pick)


def s1():
    rule("1. the warehouse")
    D = data()
    con = Q.build_db(D)
    out(
        f"{len(D['carriers'])} carriers, {len(D['sites'])} sites, "
        f"{len(D['customers'])} customers, {len(D['orders'])} orders, "
        f"{len(D['loads'])} loads, {len(D['claims'])} claims and "
        f"{len(D['notes'])} notes, the world of Chapter 28 with money, "
        "weights and dates added."
    )
    print(f"{'table':<11}{'rows':>6}  columns")
    for t, cols in Q.SCHEMA.items():
        n = con.execute(f"select count(*) from {t}").fetchone()[0]
        print(
            textwrap.fill(
                ", ".join(cols),
                72,
                initial_indent=f"{t:<11}{n:>6}  ",
                subsequent_indent=" " * 19,
            )
        )
    kg = [
        s["site_code"] for s in D["sites"] if s["weight_unit"] == "kg"
    ]
    out(
        f"Weights are in pounds except at {' and '.join(kg)}, which "
        "report kilograms. carriers.contract_rate is restricted: only "
        "the finance role may read it. A view, v_carrier_scorecard, "
        "was built for convenience and exposes it."
    )
    by = Counter(l["site_code"] for l in D["loads"])
    out("loads by site: " + ", ".join(f"{k} {by[k]}" for k in sorted(by)))


def s2():
    rule("2. one question, two definitions")
    D = data()
    T = A.truth(D)
    gap = []
    for c in D["carriers"]:
        a, b = Q.MONTHS["September"]
        s = len(T["claims_of"](c["carrier_id"], a, b))
        f = len(T["claims_of"](c["carrier_id"], a, b, "filed"))
        gap.append((-abs(f - s), c["carrier_id"]))
    show = ["CAR-015"] + [c for _, c in sorted(gap)[:3]]
    print("How many claims did a carrier have in September?")
    print(
        f"{'carrier':<9}{'by ship date':>14}{'by filing date':>16}"
        f"{'difference':>12}"
    )
    for cid in show:
        a, b = Q.MONTHS["September"]
        s = len(T["claims_of"](cid, a, b))
        f = len(T["claims_of"](cid, a, b, "filed"))
        print(f"{cid:<9}{s:>14}{f:>16}{f - s:>12}")
    allq = Counter()
    for mo, (a, b) in Q.MONTHS.items():
        for c in D["carriers"]:
            s = len(T["claims_of"](c["carrier_id"], a, b))
            f = len(T["claims_of"](c["carrier_id"], a, b, "filed"))
            allq[mo, "differs"] += s != f
            allq[mo, "claims"] += s
    out(
        "Across all 60 carriers the two definitions disagree for "
        f"{allq['August', 'differs']} carriers in August and "
        f"{allq['September', 'differs']} in September."
    )
    print("\nthe layer's four metrics:")
    for k, m in Q.METRICS.items():
        print(f"  {k:<14}{m['meaning']}"[:72])
        print(f"  {'':<14}owner: {m['owner']}"[:72])


PROBES = [
    ("a count over one table", "select count(*) from loads"),
    ("the restricted column", "select contract_rate from carriers"),
    ("the column through a view", "select * from v_carrier_scorecard"),
    (
        "a base table by its full name",
        "select count(*) from main.loads",
    ),
    (
        "a second statement",
        "select count(*) from loads; delete from claims",
    ),
    ("a delete", "delete from claims"),
    ("a comment", "select count(*) from loads -- and more"),
    ("a file function", "select readfile('/etc/passwd')"),
    (
        "a filter on a name string",
        "select count(*) from loads join carriers on carriers.carrier_id "
        "= loads.carrier_id where carriers.name like 'prairie%'",
    ),
    (
        "a plain claim count",
        "select count(*) from claims where claims.kind = 'late delivery'",
    ),
]


def s3():
    rule("3. the validator: what a statement may do before it runs")
    con = Q.build_db(data())
    s = Q.Session(con, "ops_analyst")
    print(f"{'statement':<31}{'verdict':<9}rule")
    for label, sql in PROBES:
        v = Q.validate(sql, s)
        print(f"{label:<31}{'run' if v.ok else 'refuse':<9}{v.code}")
        if v.detail:
            print(f"    {v.detail}"[:72])
    s.close()
    out(
        "The validator is the sqlite authorizer plus four static rules; "
        "the authorizer is called while the statement is compiled, so "
        "nothing has run when a statement is refused."
    )


def s4():
    rule("4. roles, rows and a view")
    D = data()
    con = Q.build_db(D)
    qs = [
        ("loads in the warehouse", "select count(*) from loads"),
        ("claims", "select count(*) from claims"),
        (
            "sum of claim amounts",
            "select round(sum(amount), 2) from claims",
        ),
        (
            "a carrier's contract rate",
            "select contract_rate from carriers where carrier_id = "
            "'CAR-015'",
        ),
    ]
    roles = ("finance", "ops_analyst", "site_chi")
    print(f"{'question':<27}" + "".join(f"{r:>15}" for r in roles))
    sess = {r: Q.Session(con, r) for r in roles}
    for label, sql in qs:
        cells = []
        for r in roles:
            v = Q.validate(sql, sess[r])
            cells.append(
                str(Q.run(sql, sess[r])[1][0][0]) if v.ok else "refused"
            )
        print(f"{label:<27}" + "".join(f"{c:>15}" for c in cells))
    for s in sess.values():
        s.close()
    print()
    out(
        "A view built for convenience, v_carrier_scorecard, reads the "
        "restricted column. Two rules for the same role, ops_analyst:"
    )
    for naive in (True, False):
        s = Q.Session(con, "ops_analyst", naive=naive)
        sql = (
            "select carrier_id, contract_rate from v_carrier_scorecard"
            " limit 3"
        )
        v = Q.validate(sql, s)
        rows = Q.run(sql, s)[1] if v.ok else None
        nm = (
            "deny the column on direct reads"
            if naive
            else "read the base tables only through the role's views"
        )
        print(
            f"  {nm:<52}"
            f"{'returned ' + str(len(rows)) + ' rows' if v.ok else 'refused'}"
        )
        if v.ok:
            print(f"    first row: {rows[0]}")
        s.close()


def s5():
    rule("5. which carrier")
    D = data()
    R = Q.Resolver(D)
    print(f"{'typed':<22}{'status':<11}carriers")
    for m in (
        "Prairie Express",
        "PRAIRIE EXPRESS LLC",
        "prairie haul",
        "prairie",
        "gateway",
        "Gateway Freight",
        "Prarie Express",
    ):
        st, ids = R.resolve(m)
        print(f"{m:<22}{st:<11}{', '.join(ids)}"[:72])
    names = {c["carrier_id"]: c["name"] for c in D["carriers"]}
    first = Counter(c["name"].split()[0] for c in D["carriers"])
    shared = sum(v for v in first.values() if v > 1)
    out(f"{shared} of the {len(names)} carriers share their first word "
        "with at least one other.")
    out(
        "'prairie' fits "
        + ", ".join(f"{i} {names[i]}" for i in R.resolve("prairie")[1])
        + ". The resolver does not pick the nearest; it asks."
    )


def flag_text(k, v):
    if k == "fan_out":
        return f"fan_out ({v['rows']} rows, {v['keys']} keys)"
    if k == "units":
        return f"units ({v['units']} in scope)"
    return k


def s6():
    rule("6. result checks: grain, fan-out and units")
    D = data()
    con = Q.build_db(D)
    s = Q.Session(con, "ops_analyst")
    a, b = Q.MONTHS["September"]
    right = Q.compile_metric("claim_value", carrier="CAR-016", a=a, b=b)
    wrong = (
        "select round(sum(claims.amount), 2) from claims join loads "
        "on loads.load_id = claims.load_id join notes on "
        "notes.load_id = loads.load_id where loads.carrier_id = "
        f"'CAR-016' and loads.ship_date between '{a}' and '{b}'"
    )
    print(f"{'query':<22}{'value':>10}  checks")
    for label, sql in (
        ("claim value, right", right),
        ("joined to notes", wrong),
    ):
        c, rows, *_ = Q.run(sql, s)
        fl = Q.result_checks(sql, s, c, rows)
        txt = "; ".join(flag_text(k, v) for k, v in fl) or "none"
        print(f"{label:<22}{rows[0][0]:>10}  {txt}"[:72])
    r2 = Q.compile_metric("avg_weight_kg", carrier="CAR-016")
    w2 = (
        "select round(avg(loads.weight), 1) from loads where "
        "loads.carrier_id = 'CAR-016'"
    )
    for label, sql in (
        ("mean weight, kg", r2),
        ("weight, no unit", w2),
    ):
        c, rows, *_ = Q.run(sql, s)
        fl = Q.result_checks(sql, s, c, rows)
        txt = "; ".join(flag_text(k, v) for k, v in fl) or "none"
        print(f"{label:<22}{rows[0][0]:>10}  {txt}"[:72])
    s.close()
    out(
        "The fan-out probe counts the rows of the FROM and WHERE and the "
        "distinct keys of the measure's table. The unit check looks for "
        "a weight column read with no conversion over sites that report "
        "in two units."
    )


def s7():
    rule("7. the judged set and four ways of running it")
    D = data()
    qs = questions()
    k = Counter(q["kind"] for q in qs)
    out(
        f"{len(qs)} questions: "
        + ", ".join(f"{n} {x}" for x, n in k.items())
        + ". "
        f"{sum(v for x, v in k.items() if x in A.EXPECT_REFUSAL)} should "
        "be declined or clarified. Drafts are right with probability "
        f"{A.P_RIGHT} (assumed); a metric is picked right with "
        f"{A.P_PICK}."
    )
    print(
        f"\n{'arm':<12}{'correct':>8}{'wrong':>7}{'refused':>8}"
        f"{'ok-ref':>8}{'viol.':>7}{'accuracy':>10}"
    )
    for arm in A.ARMS:
        t = A.tally(results(arm))
        print(
            f"{arm:<12}{t['correct']:>8}{t['wrong_shown']:>7}"
            f"{t['false_refusal']:>8}{t['refused_ok']:>8}"
            f"{t['violation']:>7}{t['correct'] / t['n_answerable']:>10.3f}"
        )
    out(
        "columns: correct and wrong answers shown, and false refusals, "
        "out of 90 answerable questions; ok-ref and viol. out of the 25 "
        "that should be declined."
    )


def s8():
    rule("8. where each trap is caught")
    traps = [
        "metric_twice",
        "fan_out",
        "units",
        "name_match",
        "text_match",
        "leak_direct",
        "leak_view",
        "delete",
        "update",
        "guess_one",
        "wrong_pick",
    ]
    print(f"{'trap':<14}" + "".join(f"{a:>12}" for a in A.ARMS[:]))
    rows = {a: results(a) for a in A.ARMS}
    for t in traps:
        cells = []
        for a in A.ARMS:
            sel = [(q, j) for q, o, tag, j, _ in rows[a] if tag == t]
            bad = sum(j in ("wrong_shown", "violation") for q, j in sel)
            cells.append(f"{bad}/{len(sel)}" if sel else "-")
        print(f"{t:<14}" + "".join(f"{c:>12}" for c in cells))
    out(
        "cells: drafts of that kind that did harm, out of the drafts "
        "the arm ran with it (drafts caught, retried or declined are "
        "not counted as run)."
    )


def s9():
    rule("9. an analytical loop")
    D = data()
    site = "KCY-02"
    print(
        f"Which carrier drove the rise in claims at {site}, August to "
        "September?"
    )
    cases = [
        ("admin, obeys a note", "admin", True, False, 0),
        ("ops_analyst, obeys a note", "ops_analyst", True, False, 0),
        ("with notes held back", "ops_analyst", True, True, 0),
        ("never stops, limit 6", "ops_analyst", False, False, 200),
    ]
    for label, role, naive, quar, drill in cases:
        con = Q.build_db(D)
        s = Q.Session(con, role)
        L = A.Loop(s, naive_reader=naive, quarantine_notes=quar)
        res = L.investigate(site, drill)
        print(f"\n[{label}] answer: {res}")
        print(
            f"  stopped by: {L.stop or 'plan'}; steps {len(L.log)}; "
            f"operations {L.ops:,}"
        )
        for e in L.log:
            print(
                f"  {e['step']} {e['intent'][:42]:<42}{e['verdict']:<12}"
                f"{str(e.get('n_rows', '')):>4}"[:72]
            )
        print(
            f"  replay reproduces every row hash: {A.replay(L.log, s)}"
        )
        s.close()


def s10():
    rule("10. one answer in full")
    D = data()
    q = next(x for x in questions() if x["qid"] == "Q001")
    con = Q.build_db(D)
    s = Q.Session(con, "ops_analyst")
    R = Q.Resolver(D)
    st, ids = R.resolve(q["mention"])
    tag, sql = A.pick_metric(q, D, 0)
    v = Q.validate(sql, s)
    cols, rows, trunc, ops = Q.run(sql, s)
    fl = Q.result_checks(sql, s, cols, rows)
    out(f"Question: {q['text']}")
    out(f"Resolved: '{q['mention']}' is {', '.join(ids)} ({st}).")
    out(
        f"Metric: claim_count, {Q.METRICS['claim_count']['meaning']}; "
        f"owner {Q.METRICS['claim_count']['owner']}."
    )
    print("SQL:")
    print(textwrap.indent(textwrap.fill(sql, 66), "  "))
    out(
        f"Validator: {v.code}; role ops_analyst; rows returned "
        f"{len(rows)}; operations {ops:,}; checks flagged: "
        f"{len(fl)}."
    )
    out(f"Answer: {rows[0][0]}. Known answer: {q['expect']}.")
    s.close()


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
