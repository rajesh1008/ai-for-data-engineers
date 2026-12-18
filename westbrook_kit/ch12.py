"""Chapter 12 lab: modelling, grain and the semantic layer.

Run: python -m westbrook_kit.ch12
Sections: 1 orders, loads and the bridge; 2 the fan-out in SQL;
3 Q02 at the grain the customer asked; 4 relationships measured on
the data; 5 the semantic layer's compiler; 6 the question bank
against the layer; 7 the October validation re-run; 8 metric cards;
9 one order, two grains. No model is called; every order, load and
figure is synthetic (grain.py, contracts.py, streams.py).
"""
from . import contracts as C
from . import grain as G
from . import streams as S

hm = S.hm


def main():
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    con = G.database(loads, pos, links)

    print("== 1. Orders, loads and the bridge (6 Oct, 12 Aug replayed)")
    b = G.bridge_summary(loads, pos, links)
    print(f"loads {b['loads']}; purchase orders {b['orders']}; "
          f"bridge rows {b['links']:,}")
    print(f"orders on more than one load {b['split']} "
          f"(up to {b['max_loads']} loads)")
    print(f"loads carrying more than one order {b['shared']} "
          f"(up to {b['max_orders']} orders)")
    for cust in (G.PELLHAM, G.HALVORSEN):
        n = sum(v["customer"] == cust for v in loads.values())
        o = sum(v["customer"] == cust for v in pos.values())
        print(f"  {cust:<15} loads {n:>3}  orders {o:>3}")

    print("== 2. The fan-out: one join across the bridge")
    for cust in (G.PELLHAM, G.HALVORSEN):
        (n1, v1), (n2, v2) = G.fan_out(con, cust)
        print(f"{cust}: orders {n1} by the join, {n2} at their grain")
        print(f"  value ${v1:,.0f} by the join, ${v2:,.0f} at the "
              f"grain (+{(v1 / v2 - 1) * 100:.1f}%)")
    a, w = G.by_hour(con), G.by_hour(con, allocate=False)
    worse = sum(w[h] > a[h] + 0.5 for h in a)
    print(f"Pellham value by expected hour: {worse} of {len(a)} hours "
          f"overstated")
    print(f"  by the join; allocated, the hours sum to "
          f"${sum(a.values()):,.0f}")

    print("== 3. Q02 at the grain the customer asked (50 contacts)")
    sc = G.q02_scores(msgs, loads, links,
                      G.contacts(loads, pos, links))
    print("customer   asks by  n split | load grain     "
          "| order grain")
    print("                            | R  W  win dec  "
          "| R  W  win dec")
    tot = {g: dict.fromkeys(G.OUTCOMES, 0) for g in ("load", "order")}
    for (cust, kind), r in sc.items():
        cells = ""
        for g in ("load", "order"):
            x = r[g]
            cells += (f"| {x['right']:<2} {x['wrong']:<2} "
                      f"{x['window']:<3} {x['declined']:<4} ")
            for k in G.OUTCOMES:
                tot[g][k] += x[k]
        print(f"{cust.split()[0]:<10} {kind:<6} {r['n']:>3} "
              f"{r['split']:>5} " + cells.rstrip())
    for g in ("load", "order"):
        t = tot[g]
        print(f"{g} grain: right {t['right']}, wrong {t['wrong']}, "
              f"window {t['window']}, declined {t['declined']}")

    print("== 4. Relationships measured on the data")
    for left, right, key in (("purchase_orders", "po_load_links",
                              "po_number"),
                             ("po_load_links", "carrier_eta",
                              "load_ref")):
        print(f"  {left} to {right} on {key}: "
              f"{G.relationship(con, left, right, key)}")
    for t, k in (("purchase_orders", "po_number"),
                 ("po_load_links", "po_number"),
                 ("po_load_links", "load_ref"),
                 ("carrier_eta", "load_ref")):
        print(f"  most rows for one {k} in {t}: "
              f"{G.rows_per_key(con, t, k)}")

    print("== 5. The semantic layer's compiler")
    try:
        G.compile_metric("order_value", "eta_hour")
    except G.FanOut as e:
        print("order_value by eta_hour: refused")
        print("  " + str(e).replace("; ", ";\n  "))
    sql = G.compile_metric("allocated_order_value", "eta_hour",
                           "purchase_orders.customer = 'Pellham Foods'")
    got = sum(v for _, v in con.execute(sql).fetchall())
    print(f"allocated_order_value by eta_hour (Pellham): ${got:,.0f}")
    print(f"  at the orders' own grain: ${G.fan_out(con)[1][1]:,.0f}")
    sql = G.compile_metric("orders", "order_complete_hour",
                           "customer = 'Halvorsen Home'")
    rows = con.execute(sql).fetchall()
    print(f"orders by order_complete_hour (Halvorsen): "
          f"{sum(n for _, n in rows)} orders in {len(rows)} hours")

    print("== 6. The question bank against the layer")
    for q, cust, grain, res in G.bank_check():
        print(f"  {q:<30} {cust.split()[0]:<9} {grain}")
        print(f"      {res}")

    print("== 7. Q02 validation re-run on October data (7 Oct)")
    val = G.october_validation()
    off = C.offer(val)
    for c, (n, med, share) in val.items():
        print(f"  {c:<17} n {n}  median {med:>2} min  within 30 "
              f"{share * 100:.1f}%  {'offer' if off[c] else 'decline'}")

    print("== 8. Metric cards")
    for stage in ("25 September", "16 October"):
        cards = G.metric_cards(stage)
        print(f"{stage}: {sum(len(c.gaps()) for c in cards)} gap(s)")
        for c in cards:
            print(f"  {c.feed}; {c.mechanism}; owner {c.owner}")
            g = ", ".join(c.gaps()) or "none"
            if len(g) > 60:
                cut = g.rfind(", ", 0, 60)
                g = g[:cut + 1] + "\n            " + g[cut + 2:]
            print(f"      gaps: {g}")

    print("== 9. One order, two grains")
    for g in ("load", "order"):
        t, lines = G.order_answer(msgs, loads, links, "PO 4472189", g)
        print(f"{hm(t)} {g} grain:")
        for line in lines:
            print("  " + line)
    lds = sorted(ld for p, ld, _ in links if p == "PO 4472189")
    print("arrived: " + ", ".join(f"{ld} {hm(loads[ld]['arrived'])}"
                                  for ld in lds))


if __name__ == "__main__":
    main()
