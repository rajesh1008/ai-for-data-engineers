"""Chapter 12 worked exercises.

Run: python -m westbrook_kit.ch12_exercises
12.1 declare and test a table's grain; 12.2 grade a semantic model a
model drafted; 12.3 three definitions of an order's arrival; 12.4
Harrow & Pike's revenue three ways and Pantry's fan-out; 12.5
Saltmarsh's stops and consignments. No model is called (the drafted
semantic model comes from a rule-based stand-in); all data synthetic.
"""
import sqlite3

from . import grain as G


def main():
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    con = G.database(loads, pos, links)

    print("Exercise 12.1: shipment_status, 'one row per load'")
    rows = G.status_rows(loads)
    s = sqlite3.connect(":memory:")
    s.execute("create table shipment_status (load_ref text, status text)")
    s.executemany("insert into shipment_status values (?,?)", rows)
    n, d = s.execute("select count(*), count(distinct load_ref) "
                     "from shipment_status").fetchone()
    print(f"rows {n:,}; distinct load_ref {d}; most rows for one load "
          f"{G.rows_per_key(s, 'shipment_status', 'load_ref')}")
    arrived = s.execute("select count(*) from shipment_status where "
                        "status = 'arrived'").fetchone()[0]
    print("declared grain fails; actual grain: one row per load and "
          "status")
    print(f"  ('arrived' rows by 16:00: {arrived})")

    print("Exercise 12.2: grade a semantic model drafted from the schema")
    rels, sums = G.draft_model(con)
    tested, right, bad = G.grade_model(con, rels, sums)
    for a, b, c, said, real in tested:
        print(f"  {a} to {b}:")
        print(f"      drafted {said}, measured {real}")
    print(f"relationships right {right} of {len(tested)}; columns "
          f"declared summable that are not: {len(bad)}")
    print("  " + ", ".join(f"{t}.{c}" for t, c in bad))

    print("Exercise 12.3: three definitions of an order's arrival")
    n, score = G.definitions(msgs, loads, links, pos)
    print(f"split orders with no Prairie Express load: {n}")
    print("definition       within 30 of first  within 30 of complete")
    for dname, (a, b) in score.items():
        print(f"{dname:<16} {a:>6} ({a / n * 100:4.1f}%) "
              f"{b:>12} ({b / n * 100:4.1f}%)")

    print("Exercise 12.4: Harrow & Pike, revenue three ways")
    gross, net, ex = G.revenue_three_ways()
    print(f"gross bookings      ${gross:,.0f}")
    print(f"revenue (Finance)   ${net:,.0f}")
    print(f"revenue ex tax      ${ex:,.0f}")
    net, joined = G.harrow_promotions()
    print(f"Pantry's join to order_promotions: ${joined:,.0f}; "
          f"gap ${joined - net:,.0f}")
    print(f"Pantry's sixty questions: "
          f"{sum(G.PANTRY_60.values())}")
    for k, v in G.PANTRY_60.items():
        print(f"  {k:<34} {v:>3}")
    print(f"  of those answered, raw-schema paths that fan out: "
          f"{G.PANTRY_RAW_FANOUT}")

    print("Exercise 12.5: Saltmarsh, stops and consignments (one week)")
    c, st, ds, dc, part = G.saltmarsh_stops()
    print(f"consignments {c:,}; stop rows {st:,}; stops delivered "
          f"{ds:,}")
    print(f"consignments fully delivered {dc:,}")
    print(f"told 'delivered' with a stop still open: {part}")


if __name__ == "__main__":
    main()
