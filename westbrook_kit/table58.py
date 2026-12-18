"""Chapter 58 fixtures: Westbrook from both sides of the table —
vendor bake-off, CFO review, external audit, customer SLA dossier,
and structured hiring panel (including the FDE interview loop).

Imports Chapter 57's register (77 lines, head 9044505ae81f) and
Chapter 37's deterministic hash helpers without editing either.
Money uses Decimal rounded half up to the cent. Nothing is called;
no model, network or vendor. Everything is synthetic (configs/ch58.yaml).
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from . import gates37 as P
from . import roadmap57 as R

SEED = 580
GATE = 58
REVIEW_ON = "2029-08-23"

CENT = Decimal("0.01")


def money(val):
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 1. Vendor bake-off (Buyer vs Vendor side)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class VendorBid:
    name: str
    public_bench_pct: float
    golden_pass_rate: float
    p95_ms: int
    api_unit_usd: Decimal
    rework_unit_usd: Decimal
    portability_score: float  # 0..1 (1 = full export, zero lock-in)
    provenance_score: float   # 0..1 (1 = pinned model/prompt hashes)


BAKEOFF_WEIGHTS = {
    "golden_pass_rate": 0.35,
    "latency": 0.15,
    "all_in_cost": 0.25,
    "portability": 0.15,
    "provenance": 0.10,
}

BAKEOFF_FLOORS = {
    "golden_pass_rate": 0.90,
    "p95_ms": 2200,
    "all_in_unit_usd": Decimal("0.55"),
    "portability_score": 0.70,
    "provenance_score": 0.75,
}

VENDOR_BIDS = (
    VendorBid(
        name="Northstar Cloud",
        public_bench_pct=94.2,
        golden_pass_rate=0.918,
        p95_ms=1720,
        api_unit_usd=Decimal("0.22"),
        rework_unit_usd=Decimal("0.28"),
        portability_score=0.45,
        provenance_score=0.60,
    ),
    VendorBid(
        name="Vellum AI",
        public_bench_pct=91.5,
        golden_pass_rate=0.934,
        p95_ms=1580,
        api_unit_usd=Decimal("0.29"),
        rework_unit_usd=Decimal("0.14"),
        portability_score=0.88,
        provenance_score=0.92,
    ),
    VendorBid(
        name="Meridian Data",
        public_bench_pct=89.8,
        golden_pass_rate=0.912,
        p95_ms=1940,
        api_unit_usd=Decimal("0.25"),
        rework_unit_usd=Decimal("0.23"),
        portability_score=0.82,
        provenance_score=0.84,
    ),
)


def all_in_unit_usd(v: VendorBid, include_rework: bool = True) -> Decimal:
    return money(v.api_unit_usd + (v.rework_unit_usd if include_rework else Decimal("0.00")))


def score_vendor(v: VendorBid, include_rework: bool = True):
    cost = all_in_unit_usd(v, include_rework=include_rework)
    lat_norm = max(0.0, min(1.0, (3000 - v.p95_ms) / 2000.0))
    cost_norm = max(0.0, min(1.0, (0.75 - float(cost)) / 0.60))
    weighted = (
        BAKEOFF_WEIGHTS["golden_pass_rate"] * v.golden_pass_rate
        + BAKEOFF_WEIGHTS["latency"] * lat_norm
        + BAKEOFF_WEIGHTS["all_in_cost"] * cost_norm
        + BAKEOFF_WEIGHTS["portability"] * v.portability_score
        + BAKEOFF_WEIGHTS["provenance"] * v.provenance_score
    )
    vetoes = []
    if v.golden_pass_rate < BAKEOFF_FLOORS["golden_pass_rate"]:
        vetoes.append(f"golden {v.golden_pass_rate:.3f} < {BAKEOFF_FLOORS['golden_pass_rate']:.2f}")
    if v.p95_ms > BAKEOFF_FLOORS["p95_ms"]:
        vetoes.append(f"p95_ms {v.p95_ms} > {BAKEOFF_FLOORS['p95_ms']}")
    if cost > BAKEOFF_FLOORS["all_in_unit_usd"]:
        vetoes.append(f"unit_usd {cost} > {BAKEOFF_FLOORS['all_in_unit_usd']}")
    if v.portability_score < BAKEOFF_FLOORS["portability_score"]:
        vetoes.append(f"portability {v.portability_score:.2f} < {BAKEOFF_FLOORS['portability_score']:.2f}")
    if v.provenance_score < BAKEOFF_FLOORS["provenance_score"]:
        vetoes.append(f"provenance {v.provenance_score:.2f} < {BAKEOFF_FLOORS['provenance_score']:.2f}")
    return dict(
        name=v.name,
        public_bench_pct=v.public_bench_pct,
        golden_pass_rate=v.golden_pass_rate,
        p95_ms=v.p95_ms,
        all_in_usd=cost,
        portability=v.portability_score,
        provenance=v.provenance_score,
        score=round(weighted, 4),
        eligible=(len(vetoes) == 0),
        vetoes=vetoes,
    )


def bakeoff_table(bids=VENDOR_BIDS, include_rework: bool = True):
    rows = [score_vendor(b, include_rework=include_rework) for b in bids]
    rows.sort(key=lambda r: (r["eligible"], r["score"]), reverse=True)
    return rows


# ---------------------------------------------------------------------------
# 2. CFO review & commitment sensitivity (Engineering vs CFO side)
# ---------------------------------------------------------------------------
ALLOCATED_COST_SHARE = 0.94
CFO_MIN_ALLOCATED_SHARE = 0.90
CFO_MAX_PAYBACK_QUARTERS = 5
CFO_MIN_BASE_HARD_ROI = 0.25

ANNUAL_BASE_INFRA_USD = Decimal("176000.00")
COMMIT_DISCOUNT = Decimal("0.22")
COMMIT_FLOOR_SHARE = Decimal("0.90")


def commitment_sensitivity(
    base_annual_usd: Decimal = ANNUAL_BASE_INFRA_USD,
    demand_factors=(Decimal("1.00"), Decimal("0.80"), Decimal("0.65"), Decimal("1.20")),
    discount: Decimal = COMMIT_DISCOUNT,
    commit_share: Decimal = COMMIT_FLOOR_SHARE,
):
    committed_base = money(base_annual_usd * commit_share)
    committed_fee = money(committed_base * (Decimal("1.00") - discount))
    rows = []
    for f in demand_factors:
        actual_demand = money(base_annual_usd * f)
        payg_cost = actual_demand
        overflow = max(Decimal("0.00"), actual_demand - committed_base)
        commit_cost = money(committed_fee + overflow)
        savings = money(payg_cost - commit_cost)
        rows.append(
            dict(
                demand_factor=float(f),
                payg_usd=payg_cost,
                commit_usd=commit_cost,
                savings_usd=savings,
                commit_wins=(savings > Decimal("0.00")),
            )
        )
    return rows


def cfo_review_pack():
    rows = R.ledger()
    payback_q = R.payback_quarter(rows, include_capacity=False)
    q_names = [r["quarter"] for r in rows]
    payback_idx = (q_names.index(payback_q) + 1) if payback_q in q_names else 99
    scs = {s["name"]: s for s in R.scenario_table()}
    base_roi = scs["base"]["roi"]
    downside_net = scs["downside"]["net_hard"]
    unit_costs = [r["unit_usd"] for r in rows]
    l3_units = [r["unit_usd"] for r in rows if "L3" in r["stage"]]
    checks = {
        "allocation_ge_90pct": ALLOCATED_COST_SHARE >= CFO_MIN_ALLOCATED_SHARE,
        "hard_payback_le_5q": payback_idx <= CFO_MAX_PAYBACK_QUARTERS,
        "base_hard_roi_ge_025": base_roi >= CFO_MIN_BASE_HARD_ROI,
    }
    return dict(
        cum_tca_usd=rows[-1]["cum_tca"],
        cum_hard_usd=rows[-1]["cum_hard"],
        cum_net_hard_usd=rows[-1]["cum_net_hard"],
        hard_payback_quarter=payback_q,
        hard_payback_quarters=payback_idx,
        base_hard_roi=base_roi,
        downside_net_hard_usd=downside_net,
        allocated_share=ALLOCATED_COST_SHARE,
        unit_cost_range_all=(min(unit_costs), max(unit_costs)),
        unit_cost_range_l3=(min(l3_units), max(l3_units)),
        checks=checks,
        passed=all(checks.values()),
    )


# ---------------------------------------------------------------------------
# 3. External audit evidence matrix (Audited team vs Auditor side)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AuditControl:
    control_id: str
    area: str
    access_tier: str
    tamper_evident: bool
    independent_verify: bool
    evidence_fresh_days: int
    max_fresh_days: int
    finding: str


AUDIT_CONTROLS = (
    AuditControl("AUD-01", "Tamper-evident decision register (hash chain)", "outside_the_box", True, True, 7, 30, "pass"),
    AuditControl("AUD-02", "Model, prompt and tool version pinning", "outside_the_box", True, True, 14, 30, "pass"),
    AuditControl("AUD-03", "Retrieval corpus snapshot and lineage", "grey_box", True, True, 21, 30, "pass"),
    AuditControl("AUD-04", "Observed-traffic shadow match (L4 gate)", "grey_box", True, True, 7, 14, "minor"),
    AuditControl("AUD-05", "Third-party model substitution & API audit", "black_box", False, False, 45, 30, "major"),
    AuditControl("AUD-06", "Human override, refusal and rollback drill", "outside_the_box", True, True, 12, 30, "pass"),
)

SEVERITY_DEDUCTIONS = {"pass": 0, "minor": 5, "major": 20, "critical": 40}


def evaluate_audit(controls=AUDIT_CONTROLS):
    counts = {"pass": 0, "minor": 0, "major": 0, "critical": 0}
    deduction = 0
    black_box_only = []
    stale = []
    for c in controls:
        counts[c.finding] += 1
        deduction += SEVERITY_DEDUCTIONS[c.finding]
        if c.access_tier == "black_box":
            black_box_only.append(c.control_id)
        if c.evidence_fresh_days > c.max_fresh_days:
            stale.append(c.control_id)
    score = max(0, 100 - deduction)
    if counts["critical"] > 0:
        opinion = "adverse"
    elif counts["major"] > 0:
        opinion = "qualified"
    else:
        opinion = "unqualified"
    return dict(
        total=len(controls),
        counts=counts,
        score=score,
        black_box_only=black_box_only,
        stale=stale,
        opinion=opinion,
    )


# ---------------------------------------------------------------------------
# 4. Customer SLA & incident dossier (Customer vs Provider side)
# ---------------------------------------------------------------------------
MONTH_INTERVALS = 8640
MONTHLY_CUSTOMER_FEE_USD = Decimal("18000.00")


@dataclass(frozen=True)
class SlaIncident:
    incident_id: str
    kind: str
    duration_min: int
    http_500_intervals: int
    affected_outputs: int
    wrong_outputs: int
    max_freshness_lag_min: int


MONTH_INCIDENTS = (
    SlaIncident("INC-2908-01", "http_500_outage", 15, 3, 180, 0, 15),
    SlaIncident("INC-2908-02", "silent_freshness_lag", 240, 0, 1420, 198, 240),
)

MONTHLY_TOTAL_OUTPUTS = 14800
WESTBROOK_FRESHNESS_LIMIT_MIN = 60
WESTBROOK_MAX_WRONG_SHARE = 0.012


def cloud_sla_credit_pct(uptime_pct: float) -> Decimal:
    if uptime_pct < 95.0:
        return Decimal("1.00")
    if uptime_pct < 99.0:
        return Decimal("0.25")
    if uptime_pct < 99.9:
        return Decimal("0.10")
    return Decimal("0.00")


def evaluate_customer_sla(
    incidents=MONTH_INCIDENTS,
    total_outputs: int = MONTHLY_TOTAL_OUTPUTS,
    monthly_fee: Decimal = MONTHLY_CUSTOMER_FEE_USD,
):
    failed_intervals = sum(i.http_500_intervals for i in incidents)
    uptime_pct = round(((MONTH_INTERVALS - failed_intervals) / MONTH_INTERVALS) * 100.0, 4)
    cloud_pct = cloud_sla_credit_pct(uptime_pct)
    cloud_credit = money(monthly_fee * cloud_pct)

    total_wrong = sum(i.wrong_outputs for i in incidents)
    wrong_share = round(total_wrong / total_outputs, 4)
    max_lag = max((i.max_freshness_lag_min for i in incidents), default=0)

    breaches = []
    if uptime_pct < 99.9:
        breaches.append(f"uptime {uptime_pct:.4f}% < 99.9%")
    if max_lag > WESTBROOK_FRESHNESS_LIMIT_MIN:
        breaches.append(f"freshness_lag {max_lag}m > {WESTBROOK_FRESHNESS_LIMIT_MIN}m")
    if wrong_share > WESTBROOK_MAX_WRONG_SHARE:
        breaches.append(f"wrong_share {wrong_share:.4f} > {WESTBROOK_MAX_WRONG_SHARE:.3f}")

    op_pct = min(Decimal("0.30"), Decimal("0.10") * len(breaches))
    op_credit = money(monthly_fee * op_pct)
    return dict(
        uptime_pct=uptime_pct,
        cloud_credit_pct=cloud_pct,
        cloud_credit_usd=cloud_credit,
        total_wrong=total_wrong,
        wrong_share=wrong_share,
        max_freshness_lag_min=max_lag,
        breaches=breaches,
        westbrook_credit_pct=op_pct,
        westbrook_credit_usd=op_credit,
        silent_breach=(cloud_credit == Decimal("0.00") and len(breaches) > 0),
    )


# ---------------------------------------------------------------------------
# 5. Hiring panel & FDE interview loop (Candidate vs Panel side)
# ---------------------------------------------------------------------------
FDE_STATIONS = (
    ("decomposition_case", 0.30),
    ("customer_roleplay", 0.25),
    ("live_data_debugging", 0.30),
    ("system_governance_debrief", 0.15),
)

MIN_STATION_AVG = 2.50
MIN_COMPOSITE = 3.00
MAX_RATER_SPREAD = 1


@dataclass(frozen=True)
class CandidatePanel:
    candidate_id: str
    role_track: str
    scores: dict


CANDIDATES = (
    CandidatePanel(
        candidate_id="CAND-01",
        role_track="Delta (FDE)",
        scores={
            "decomposition_case": (3, 4, 3),
            "customer_roleplay": (3, 3, 3),
            "live_data_debugging": (4, 4, 3),
            "system_governance_debrief": (3, 3, 4),
        },
    ),
    CandidatePanel(
        candidate_id="CAND-02",
        role_track="Delta (FDE)",
        scores={
            "decomposition_case": (4, 4, 4),
            "customer_roleplay": (2, 2, 2),
            "live_data_debugging": (4, 4, 3),
            "system_governance_debrief": (3, 3, 3),
        },
    ),
    CandidatePanel(
        candidate_id="CAND-03",
        role_track="Echo (Deployment Strategist)",
        scores={
            "decomposition_case": (4, 3, 4),
            "customer_roleplay": (4, 4, 4),
            "live_data_debugging": (4, 2, 3),
            "system_governance_debrief": (3, 3, 3),
        },
    ),
)


def evaluate_candidate(c: CandidatePanel):
    station_avgs = {}
    spread_flags = []
    floor_fails = []
    composite = 0.0
    for name, weight in FDE_STATIONS:
        vals = c.scores[name]
        avg = round(sum(vals) / len(vals), 3)
        spread = max(vals) - min(vals)
        station_avgs[name] = avg
        composite += weight * avg
        if spread > MAX_RATER_SPREAD:
            spread_flags.append(f"{name} spread={spread} ({vals})")
        if avg < MIN_STATION_AVG:
            floor_fails.append(f"{name} avg={avg:.2f} < {MIN_STATION_AVG:.2f}")
    composite = round(composite, 3)
    if spread_flags:
        decision = "recalibrate"
    elif floor_fails or composite < MIN_COMPOSITE:
        decision = "no_hire"
    else:
        decision = "hire"
    return dict(
        candidate_id=c.candidate_id,
        role_track=c.role_track,
        station_avgs=station_avgs,
        composite=composite,
        spread_flags=spread_flags,
        floor_fails=floor_fails,
        decision=decision,
    )


# ---------------------------------------------------------------------------
# 6. Five-table gate summary & Register line 78
# ---------------------------------------------------------------------------
def five_table_summary():
    bake = bakeoff_table()
    winner = next((r for r in bake if r["eligible"]), None)
    cfo = cfo_review_pack()
    aud = evaluate_audit()
    sla = evaluate_customer_sla()
    hire = [evaluate_candidate(c) for c in CANDIDATES]
    return dict(
        bakeoff_winner=winner["name"] if winner else "none",
        bakeoff_vetoed=[r["name"] for r in bake if not r["eligible"]],
        cfo_passed=cfo["passed"],
        audit_opinion=aud["opinion"],
        audit_score=aud["score"],
        sla_silent_breach=sla["silent_breach"],
        sla_westbrook_credit_usd=sla["westbrook_credit_usd"],
        hires=[h["candidate_id"] for h in hire if h["decision"] == "hire"],
        recalibrates=[h["candidate_id"] for h in hire if h["decision"] == "recalibrate"],
        no_hires=[h["candidate_id"] for h in hire if h["decision"] == "no_hire"],
    )


def table58_digest():
    bake = bakeoff_table()
    cfo = cfo_review_pack()
    aud = evaluate_audit()
    sla = evaluate_customer_sla()
    hire = [evaluate_candidate(c) for c in CANDIDATES]
    payload = dict(
        seed=SEED,
        review=REVIEW_ON,
        bakeoff=[(r["name"], r["eligible"], r["score"], str(r["all_in_usd"])) for r in bake],
        cfo=(str(cfo["cum_tca_usd"]), str(cfo["cum_net_hard_usd"]), cfo["hard_payback_quarter"], cfo["passed"]),
        audit=(aud["opinion"], aud["score"], aud["black_box_only"]),
        sla=(sla["uptime_pct"], str(sla["cloud_credit_usd"]), str(sla["westbrook_credit_usd"]), sla["silent_breach"]),
        hiring=[(h["candidate_id"], h["composite"], h["decision"]) for h in hire],
    )
    return P.digest(payload)


def register58():
    es = R.register57()
    s = five_table_summary()
    body = dict(
        gate=GATE,
        recorded=REVIEW_ON,
        kind=(
            f"five-table review: bakeoff={s['bakeoff_winner']} "
            f"(vetoed={len(s['bakeoff_vetoed'])}); cfo_ok={s['cfo_passed']}; "
            f"audit={s['audit_opinion']}({s['audit_score']}); "
            f"sla_silent_breach={s['sla_silent_breach']}; "
            f"hiring=hire:{len(s['hires'])},recal:{len(s['recalibrates'])},no:{len(s['no_hires'])}"
        ),
        digest=table58_digest(),
    )
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]
