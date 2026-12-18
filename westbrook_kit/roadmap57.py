"""Chapter 57 fixtures: Westbrook's twelve-month autonomy roadmap
(L0 to L5, with L5 out of scope) and six quarters in numbers
(Q1 2028 to Q2 2029).

Imports Chapter 56's register (76 lines, head 368c242f30bb) and
Chapter 37's deterministic hash helpers without editing either.
Money uses Decimal rounded half up to the cent. Nothing is called;
no model, network or vendor. Everything is synthetic (configs/ch57.yaml).
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from . import gates37 as P
from . import system56 as S

SEED = 570
GATE = 57
REVIEW_ON = "2029-08-16"
TOTAL_SEATS = 164  # matches Chapter 52 (adopt52.py)

CENT = Decimal("0.01")


def money(val):
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class StageGate:
    level: str
    name: str
    months: str
    scope: str
    owner: str
    rollback_trigger: str
    min_pass_rate: float
    max_wrong_share: float
    max_p95_ms: int
    min_freshness: float
    min_refusal: float
    max_refusal: float
    max_unit_usd: Decimal
    min_kept_share: float
    min_observed_match: float
    min_clean_quarters: int


# L0-L5 autonomy stages (adapted from S027 / R1070; L5 out of scope)
STAGES = (
    StageGate(
        level="L0",
        name="no autonomy (baseline)",
        months="M0",
        scope="manual rules and scripts; baseline frozen",
        owner="Kasia Dziedzic",
        rollback_trigger="baseline re-freeze if schema changes",
        min_pass_rate=0.0,
        max_wrong_share=1.0,
        max_p95_ms=99999,
        min_freshness=0.950,
        min_refusal=0.0,
        max_refusal=1.0,
        max_unit_usd=Decimal("1.00"),
        min_kept_share=0.0,
        min_observed_match=0.0,
        min_clean_quarters=0,
    ),
    StageGate(
        level="L1",
        name="assistance (stateless)",
        months="M1-M3",
        scope="suggest SQL/answers; human executes; 0 write paths",
        owner="Kasia Dziedzic",
        rollback_trigger="pass < 0.80 or data-contract break",
        min_pass_rate=0.850,
        max_wrong_share=0.050,
        max_p95_ms=4500,
        min_freshness=0.960,
        min_refusal=0.100,
        max_refusal=0.350,
        max_unit_usd=Decimal("4.50"),
        min_kept_share=0.150,
        min_observed_match=0.0,
        min_clean_quarters=0,
    ),
    StageGate(
        level="L2",
        name="partial autonomy (tools)",
        months="M4-M6",
        scope="shadow then supervised tool calls; audited writes",
        owner="Erik Lundgren",
        rollback_trigger="wrong_share > 0.05 or stale exposure > 0",
        min_pass_rate=0.880,
        max_wrong_share=0.030,
        max_p95_ms=4200,
        min_freshness=0.980,
        min_refusal=0.080,
        max_refusal=0.250,
        max_unit_usd=Decimal("2.50"),
        min_kept_share=0.300,
        min_observed_match=0.850,
        min_clean_quarters=1,
    ),
    StageGate(
        level="L3",
        name="conditional autonomy",
        months="M7-M9",
        scope="end-to-end orchestration under human confirmation",
        owner="Linda Kessler",
        rollback_trigger="2 weeks over error budget or chain break",
        min_pass_rate=0.920,
        max_wrong_share=0.015,
        max_p95_ms=3200,
        min_freshness=0.990,
        min_refusal=0.050,
        max_refusal=0.180,
        max_unit_usd=Decimal("1.50"),
        min_kept_share=0.500,
        min_observed_match=0.920,
        min_clean_quarters=1,
    ),
    StageGate(
        level="L4",
        name="high autonomy (bounded)",
        months="M10-M12",
        scope="proactive low-blast-radius workflows; no step prompt",
        owner="Martin Hollings",
        rollback_trigger="any unverified write or SLA breach > 0.5%",
        min_pass_rate=0.960,
        max_wrong_share=0.005,
        max_p95_ms=2500,
        min_freshness=0.995,
        min_refusal=0.020,
        max_refusal=0.120,
        max_unit_usd=Decimal("1.00"),
        min_kept_share=0.600,
        min_observed_match=0.980,
        min_clean_quarters=2,
    ),
    StageGate(
        level="L5",
        name="full autonomy (out of scope)",
        months="gated",
        scope="unattended self-directed; excluded by board policy",
        owner="board (excluded)",
        rollback_trigger="prohibited without board charter change",
        min_pass_rate=1.0,
        max_wrong_share=0.0,
        max_p95_ms=0,
        min_freshness=1.0,
        min_refusal=0.0,
        max_refusal=0.0,
        max_unit_usd=Decimal("0.00"),
        min_kept_share=1.0,
        min_observed_match=1.0,
        min_clean_quarters=99,
    ),
)

STAGE_BY_LEVEL = {s.level: s for s in STAGES}


@dataclass(frozen=True)
class QuarterRecord:
    quarter: str
    stage: str
    milestone: str
    verified_outputs: int
    kept_users: int
    pass_rate: float
    wrong_share: float
    refusal_rate: float
    p95_ms: int
    freshness_sla: float
    observed_match: float
    clean_quarters: int
    model_infra_usd: Decimal
    platform_build_usd: Decimal
    review_rework_usd: Decimal
    cash_savings_usd: Decimal
    risk_reduction_usd: Decimal
    capacity_released_usd: Decimal


# Six quarters of Westbrook (Q1 2028 to Q2 2029; synthetic)
QUARTERS = (
    QuarterRecord(
        quarter="2028-Q1",
        stage="L0->L1",
        milestone="baseline & eval gate (Ch34)",
        verified_outputs=18000,
        kept_users=26,
        pass_rate=0.860,
        wrong_share=0.042,
        refusal_rate=0.240,
        p95_ms=4400,
        freshness_sla=0.962,
        observed_match=0.820,
        clean_quarters=0,
        model_infra_usd=Decimal("14000.00"),
        platform_build_usd=Decimal("98000.00"),
        review_rework_usd=Decimal("32000.00"),
        cash_savings_usd=Decimal("18000.00"),
        risk_reduction_usd=Decimal("10000.00"),
        capacity_released_usd=Decimal("15000.00"),
    ),
    QuarterRecord(
        quarter="2028-Q2",
        stage="L1->L2",
        milestone="shadow, canary rollback, cost card (Ch38-42)",
        verified_outputs=42000,
        kept_users=44,
        pass_rate=0.885,
        wrong_share=0.028,
        refusal_rate=0.195,
        p95_ms=4100,
        freshness_sla=0.981,
        observed_match=0.865,
        clean_quarters=0,
        model_infra_usd=Decimal("26000.00"),
        platform_build_usd=Decimal("92000.00"),
        review_rework_usd=Decimal("38000.00"),
        cash_savings_usd=Decimal("64000.00"),
        risk_reduction_usd=Decimal("28000.00"),
        capacity_released_usd=Decimal("34000.00"),
    ),
    QuarterRecord(
        quarter="2028-Q3",
        stage="L2",
        milestone="kill switch, security, never-list (Ch43-47)",
        verified_outputs=68000,
        kept_users=61,
        pass_rate=0.904,
        wrong_share=0.021,
        refusal_rate=0.160,
        p95_ms=3650,
        freshness_sla=0.986,
        observed_match=0.895,
        clean_quarters=1,
        model_infra_usd=Decimal("31000.00"),
        platform_build_usd=Decimal("78000.00"),
        review_rework_usd=Decimal("34000.00"),
        cash_savings_usd=Decimal("118000.00"),
        risk_reduction_usd=Decimal("48000.00"),
        capacity_released_usd=Decimal("52000.00"),
    ),
    QuarterRecord(
        quarter="2028-Q4",
        stage="L2",
        milestone="vendor sprint & exit test (Ch48-49)",
        verified_outputs=94000,
        kept_users=72,
        pass_rate=0.916,
        wrong_share=0.017,
        refusal_rate=0.135,
        p95_ms=3350,
        freshness_sla=0.989,
        observed_match=0.912,
        clean_quarters=1,
        model_infra_usd=Decimal("36000.00"),
        platform_build_usd=Decimal("68000.00"),
        review_rework_usd=Decimal("32000.00"),
        cash_savings_usd=Decimal("162000.00"),
        risk_reduction_usd=Decimal("64000.00"),
        capacity_released_usd=Decimal("68000.00"),
    ),
    QuarterRecord(
        quarter="2029-Q1",
        stage="L2->L3",
        milestone="role cards & 84/164 kept adoption (Ch51-52)",
        verified_outputs=118000,
        kept_users=84,
        pass_rate=0.931,
        wrong_share=0.011,
        refusal_rate=0.112,
        p95_ms=2950,
        freshness_sla=0.992,
        observed_match=0.928,
        clean_quarters=1,
        model_infra_usd=Decimal("39000.00"),
        platform_build_usd=Decimal("56000.00"),
        review_rework_usd=Decimal("29000.00"),
        cash_savings_usd=Decimal("205000.00"),
        risk_reduction_usd=Decimal("78000.00"),
        capacity_released_usd=Decimal("86000.00"),
    ),
    QuarterRecord(
        quarter="2029-Q2",
        stage="L3",
        milestone="board pack v3 & whole-system HLD (Ch53-56)",
        verified_outputs=145000,
        kept_users=104,
        pass_rate=0.942,
        wrong_share=0.008,
        refusal_rate=0.095,
        p95_ms=2650,
        freshness_sla=0.994,
        observed_match=0.935,
        clean_quarters=1,
        model_infra_usd=Decimal("42000.00"),
        platform_build_usd=Decimal("48000.00"),
        review_rework_usd=Decimal("26000.00"),
        cash_savings_usd=Decimal("242000.00"),
        risk_reduction_usd=Decimal("90000.00"),
        capacity_released_usd=Decimal("104000.00"),
    ),
)

# Cancelled option: simpler human process beats L4 automation
CANCELLED_OPTION = {
    "name": "autonomous_rate_renegotiation",
    "proposed_level": "L4",
    "cancelled_on": "2029-03-19",
    "owner": "Martin Hollings",
    "projected_tca_usd": Decimal("185000.00"),
    "projected_hard_benefit_usd": Decimal("92000.00"),
    "simpler_alternative": "1-page exception sheet by account managers",
    "alternative_cost_usd": Decimal("14000.00"),
    "reason": "negative hard net (-93k USD) and high dispute blast radius",
}

SCENARIOS = (
    ("base", Decimal("1.00"), Decimal("1.00")),
    ("downside", Decimal("0.75"), Decimal("1.20")),
    ("upside", Decimal("1.15"), Decimal("0.90")),
)


def quarter_tca(q):
    return money(
        q.model_infra_usd + q.platform_build_usd + q.review_rework_usd
    )


def unit_cost(q):
    return money(quarter_tca(q) / Decimal(q.verified_outputs))


def hard_benefit(q):
    return money(q.cash_savings_usd + q.risk_reduction_usd)


def full_benefit(q):
    return money(hard_benefit(q) + q.capacity_released_usd)


def kept_share(q):
    return round(q.kept_users / TOTAL_SEATS, 4)


def ledger(quarters=QUARTERS):
    rows = []
    cum_tca = Decimal("0.00")
    cum_hard = Decimal("0.00")
    cum_full = Decimal("0.00")
    for q in quarters:
        tca = quarter_tca(q)
        hb = hard_benefit(q)
        fb = full_benefit(q)
        cum_tca = money(cum_tca + tca)
        cum_hard = money(cum_hard + hb)
        cum_full = money(cum_full + fb)
        rows.append(
            dict(
                quarter=q.quarter,
                stage=q.stage,
                outputs=q.verified_outputs,
                kept_share=kept_share(q),
                tca=tca,
                unit_usd=unit_cost(q),
                hard_benefit=hb,
                capacity_usd=q.capacity_released_usd,
                net_hard=money(hb - tca),
                cum_tca=cum_tca,
                cum_hard=cum_hard,
                cum_net_hard=money(cum_hard - cum_tca),
                cum_net_full=money(cum_full - cum_tca),
            )
        )
    return rows


def payback_quarter(rows, include_capacity=False):
    key = "cum_net_full" if include_capacity else "cum_net_hard"
    for r in rows:
        if r[key] >= Decimal("0.00"):
            return r["quarter"]
    return "not reached"


def scenario_table(quarters=QUARTERS, scenarios=SCENARIOS):
    out = []
    for name, ben_mult, cost_mult in scenarios:
        cum_c = Decimal("0.00")
        cum_b = Decimal("0.00")
        payback = "not reached"
        for q in quarters:
            c = money(quarter_tca(q) * cost_mult)
            b = money(hard_benefit(q) * ben_mult)
            cum_c = money(cum_c + c)
            cum_b = money(cum_b + b)
            if payback == "not reached" and cum_b >= cum_c:
                payback = q.quarter
        net = money(cum_b - cum_c)
        roi = round(float(net / cum_c), 3) if cum_c else 0.0
        out.append(
            dict(
                name=name,
                cum_tca=cum_c,
                cum_hard=cum_b,
                net_hard=net,
                roi=roi,
                payback=payback,
            )
        )
    return out


def evaluate_gate(level, q):
    """Evaluate a quarter's metrics against a target autonomy gate."""
    if level == "L5":
        return False, ["L5 is out of scope by board policy"]
    g = STAGE_BY_LEVEL[level]
    fails = []
    if q.pass_rate < g.min_pass_rate:
        fails.append(
            f"pass_rate {q.pass_rate:.3f} < {g.min_pass_rate:.3f}"
        )
    if q.wrong_share > g.max_wrong_share:
        fails.append(
            f"wrong_share {q.wrong_share:.3f} > {g.max_wrong_share:.3f}"
        )
    if q.p95_ms > g.max_p95_ms:
        fails.append(f"p95_ms {q.p95_ms} > {g.max_p95_ms}")
    if q.freshness_sla < g.min_freshness:
        fails.append(
            f"freshness {q.freshness_sla:.3f} < {g.min_freshness:.3f}"
        )
    if not (g.min_refusal <= q.refusal_rate <= g.max_refusal):
        fails.append(
            f"refusal {q.refusal_rate:.3f} outside "
            f"[{g.min_refusal:.2f},{g.max_refusal:.2f}]"
        )
    uc = unit_cost(q)
    if uc > g.max_unit_usd:
        fails.append(f"unit_usd {uc} > {g.max_unit_usd}")
    ks = kept_share(q)
    if ks < g.min_kept_share:
        fails.append(f"kept_share {ks:.3f} < {g.min_kept_share:.3f}")
    if q.observed_match < g.min_observed_match:
        fails.append(
            f"observed {q.observed_match:.3f} < {g.min_observed_match:.3f}"
        )
    if q.clean_quarters < g.min_clean_quarters:
        fails.append(
            f"clean_q {q.clean_quarters} < {g.min_clean_quarters}"
        )
    return (len(fails) == 0), fails


def roadmap_digest():
    payload = dict(
        seed=SEED,
        review=REVIEW_ON,
        stages=[
            (s.level, s.months, s.owner, str(s.max_unit_usd))
            for s in STAGES
        ],
        quarters=[
            (
                q.quarter,
                q.stage,
                q.verified_outputs,
                str(quarter_tca(q)),
                str(hard_benefit(q)),
            )
            for q in QUARTERS
        ],
    )
    return P.digest(payload)


def register57():
    es = S.register56()
    q6 = QUARTERS[-1]
    l3_ok, _ = evaluate_gate("L3", q6)
    l4_ok, l4_fails = evaluate_gate("L4", q6)
    body = dict(
        gate=GATE,
        recorded=REVIEW_ON,
        kind=(
            f"board: 12-month L0-L4 roadmap and 6-quarter ledger "
            f"(2028-Q1..2029-Q2); L3={l3_ok}, L4={l4_ok} "
            f"({len(l4_fails)} gates failed), L5 out of scope"
        ),
        digest=roadmap_digest(),
    )
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]
