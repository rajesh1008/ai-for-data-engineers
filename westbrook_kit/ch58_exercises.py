"""Chapter 58 exercises: four synthetic companies testing each table's
failure modes (bake-off rework omission, CFO commitment lock-in,
uptime-only SLA blind spot, and hiring-panel calibration).

Run: python -m westbrook_kit.ch58_exercises
Nothing is called; no model, network or vendor.
"""

from dataclasses import replace
from decimal import Decimal

from . import table58 as T


def ex1():
    print("==== 58.1 Alder & Finch (bake-off flips when rework cost is omitted)")
    eligible_only = [b for b in T.VENDOR_BIDS if b.name != "Northstar Cloud"]
    bids = [
        replace(b, golden_pass_rate=0.932, p95_ms=1550) if b.name == "Meridian Data" else b
        for b in eligible_only
    ]
    without_rework = T.bakeoff_table(bids, include_rework=False)
    with_rework = T.bakeoff_table(bids, include_rework=True)
    print(
        f"API-only winner: {without_rework[0]['name']} "
        f"(unit=${without_rework[0]['all_in_usd']}, score={without_rework[0]['score']:.4f})"
    )
    print(
        f"All-in winner:   {with_rework[0]['name']} "
        f"(unit=${with_rework[0]['all_in_usd']}, score={with_rework[0]['score']:.4f})"
    )


def ex2():
    print("\n==== 58.2 Brampton Freight (1-year commitment trap under 35% demand drop)")
    rows = T.commitment_sensitivity(
        base_annual_usd=Decimal("240000.00"),
        demand_factors=(Decimal("1.00"), Decimal("0.65")),
        discount=Decimal("0.25"),
        commit_share=Decimal("0.90"),
    )
    for r in rows:
        print(
            f"demand={r['demand_factor']:.2f}x | payg=${r['payg_usd']:,.2f} | "
            f"commit=${r['commit_usd']:,.2f} | savings=${r['savings_usd']:,.2f} | "
            f"commit_wins={r['commit_wins']}"
        )


def ex3():
    print("\n==== 58.3 Cromwell Marine (upstream 100% uptime green while customer suffers silent breach)")
    inc = (
        T.SlaIncident(
            incident_id="INC-CM-01",
            kind="silent_freshness_lag",
            duration_min=195,
            http_500_intervals=0,
            affected_outputs=960,
            wrong_outputs=168,
            max_freshness_lag_min=195,
        ),
    )
    res = T.evaluate_customer_sla(
        incidents=inc,
        total_outputs=10000,
        monthly_fee=Decimal("25000.00"),
    )
    print(
        f"cloud uptime={res['uptime_pct']:.4f}% credit=${res['cloud_credit_usd']:,.2f} | "
        f"wrong_share={res['wrong_share']*100:.2f}% | "
        f"operational credit=${res['westbrook_credit_usd']:,.2f} | silent_breach={res['silent_breach']}"
    )


def ex4():
    print("\n==== 58.4 Dunmore Logistics (high composite blocked by rater drift and floor veto)")
    c_drift = T.CandidatePanel(
        candidate_id="DL-14",
        role_track="Delta (FDE)",
        scores={
            "decomposition_case": (4, 4, 4),
            "customer_roleplay": (4, 2, 3),
            "live_data_debugging": (3, 3, 4),
            "system_governance_debrief": (4, 4, 3),
        },
    )
    c_veto = T.CandidatePanel(
        candidate_id="DL-19",
        role_track="Delta (FDE)",
        scores={
            "decomposition_case": (4, 4, 4),
            "customer_roleplay": (4, 4, 4),
            "live_data_debugging": (2, 2, 2),
            "system_governance_debrief": (4, 3, 4),
        },
    )
    for c in (c_drift, c_veto):
        h = T.evaluate_candidate(c)
        print(
            f"{h['candidate_id']}: composite={h['composite']:.3f} | decision={h['decision']} | "
            f"flags={h['spread_flags'] + h['floor_fails']}"
        )


def main():
    ex1()
    ex2()
    ex3()
    ex4()


if __name__ == "__main__":
    main()
