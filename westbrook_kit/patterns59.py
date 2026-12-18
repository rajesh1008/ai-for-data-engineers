"""Chapter 59 fixtures: Patterns, Anti-Patterns and Where This Is Going —
twelve durable patterns, twelve anti-patterns, an estate catalogue linter
with failure injection (passes linter, still serves two revenues), a
60-item golden-set migration two model generations forward (aggregate up,
item-level regressions hidden, contract-caught vs contract-missed drift),
a renaming-cycle evaluator, and register line 79.

Imports Chapter 58's register (78 lines, head 43416c24974b) and
Chapter 37's deterministic hash helpers without editing either.
Money uses Decimal rounded half up to the cent. Nothing is called;
no model, network or vendor. Everything is synthetic (configs/ch59.yaml).
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from . import gates37 as P
from . import table58 as T58

SEED = 590
GATE = 59
CLOSING_ON = "2029-09-14"

CENT = Decimal("0.01")


def money(val):
    return Decimal(str(val)).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 1. Twelve patterns that held & twelve anti-patterns that broke estates
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PatternRule:
    code: str
    name: str
    check_key: str
    enforces: str
    chapter_anchor: int


@dataclass(frozen=True)
class AntiPattern:
    code: str
    name: str
    paired_pattern: str
    exposing_story: str
    failure_class: str


PATTERNS = (
    PatternRule("P01", "Versioned data contract at every boundary", "schema_contracts", "typed schema and breaking-change gate", 11),
    PatternRule("P02", "Single metric owner in the semantic registry", "single_metric_owner", "one governed definition per business metric", 24),
    PatternRule("P03", "Store-enforced least-privilege scopes", "least_privilege_rls", "row- and column-level security in the engine", 29),
    PatternRule("P04", "Immutable golden set with pinned hash", "pinned_golden_set", "tamper-evident regression suite outside repair loop", 34),
    PatternRule("P05", "Typed tool server with bounded parameters", "typed_tool_schemas", "validated input/output types and row limits", 38),
    PatternRule("P06", "Human-gated self-healing with blast-radius cap", "human_gated_repair", "bounded retries and approval before prod writes", 43),
    PatternRule("P07", "Content freshness watermark checked at serve time", "freshness_watermark", "fail-closed serve gate on stale inputs", 30),
    PatternRule("P08", "Item-level migration gate under strict grading", "item_migration_gate", "per-item regression ceiling on every model upgrade", 59),
    PatternRule("P09", "Curated retrieval index with provenance pin", "curated_retrieval_pin", "filtered, licensed, snapshot-pinned corpus", 20),
    PatternRule("P10", "Operational SLO alongside uptime SLA", "operational_slo_monitor", "error-rate and correctness credits beyond HTTP 200", 58),
    PatternRule("P11", "Evidence-backed figure page for leadership", "evidence_figure_page", "lineage, owners, freshness and exceptions on one page", 55),
    PatternRule("P12", "Independent claim verification across agent boundaries", "peer_claim_verification", "never trust an unverified peer-agent assertion", 59),
)

ANTIPATTERNS = (
    AntiPattern("A01", "The document dump", "P09", "Westbrook Q1 pilot indexed uncurated SharePoint folders including superseded rate sheets", "retrieval"),
    AntiPattern("A02", "The revenue that depends on who asked", "P02", "Harrow & Pike regional BI view excluded late credits while finance view kept them", "semantic"),
    AntiPattern("A03", "The agent with read access to everything", "P03", "Analytic agent ran under a warehouse admin role and surfaced HR payroll rows", "security"),
    AntiPattern("A04", "The repair that fixed the test", "P04", "Autonomous pipeline repair rewrote an assertion threshold instead of fixing null keys", "evaluation"),
    AntiPattern("A05", "The tool server with no types", "P05", "Untyped SQL tool accepted free-text date strings and ran full-table scans", "interface"),
    AntiPattern("A06", "The self-healing pipeline nobody watched", "P06", "Silent retry loop replayed 14 duplicate EDI batches over a weekend", "operations"),
    AntiPattern("A07", "The green job with stale content", "P07", "Warehouse accessorials job succeeded on an empty partition before quarterly close", "freshness"),
    AntiPattern("A08", "The aggregate-only model upgrade", "P08", "Successor model raised headline accuracy while regressing billing accrual items", "migration"),
    AntiPattern("A09", "Steering treated as a security boundary", "P03", "Prompt instructions told an agent to ignore restricted tables without engine RLS", "security"),
    AntiPattern("A10", "Uptime SLA covering silent wrong answers", "P10", "Cloud endpoint held 99.97% HTTP availability while serving malformed citations", "reliability"),
    AntiPattern("A11", "The unattributed board slide", "P11", "Quarterly net-billed slide omitted a keyed manual adjustment and open exceptions", "governance"),
    AntiPattern("A12", "Blind trust across peer agents", "P12", "Routing agent accepted a pricing agent's unverified surcharge estimate as fact", "multi-agent"),
)


# ---------------------------------------------------------------------------
# 2. Estate catalogue linter & failure injection (two revenues past linter)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EstateConfig:
    name: str
    flags: dict
    finance_revenue_usd: Decimal
    bi_revenue_usd: Decimal
    late_credit_filter_note: str


WESTBROOK_ESTATE = EstateConfig(
    name="Westbrook Logistics (Sep 2029)",
    flags={r.check_key: True for r in PATTERNS},
    finance_revenue_usd=money("18420500.00"),
    bi_revenue_usd=money("18420500.00"),
    late_credit_filter_note="governed view only; zero downstream overrides",
)

HARROW_PIKE_ESTATE = EstateConfig(
    name="Harrow & Pike (Sep 2029 audit)",
    flags={
        "schema_contracts": True,
        "single_metric_owner": False,       # A02: shadow regional BI view
        "least_privilege_rls": True,
        "pinned_golden_set": True,
        "typed_tool_schemas": True,
        "human_gated_repair": False,        # A06: overnight EDI auto-retry unmonitored
        "freshness_watermark": True,
        "item_migration_gate": True,
        "curated_retrieval_pin": True,
        "operational_slo_monitor": True,
        "evidence_figure_page": True,
        "peer_claim_verification": False,   # A12: pricing -> routing handoff unverified
    },
    finance_revenue_usd=money("6340800.00"),
    bi_revenue_usd=money("6198400.00"),
    late_credit_filter_note="regional BI view drops disputed accessorial credits",
)

SHADOW_TWO_REVENUES_ESTATE = EstateConfig(
    name="Failure Injection: Shadow BI Filter",
    flags={r.check_key: True for r in PATTERNS},  # passes all 12 static linter checks!
    finance_revenue_usd=money("4820400.00"),
    bi_revenue_usd=money("4691150.00"),
    late_credit_filter_note="downstream BI tile strips credits > 30d after governed view",
)


def lint_estate(estate: EstateConfig):
    findings = []
    for rule in PATTERNS:
        if not estate.flags.get(rule.check_key, False):
            findings.append(dict(code=rule.code, check_key=rule.check_key, name=rule.name))
    passed = len(PATTERNS) - len(findings)
    return dict(
        estate=estate.name,
        passed_rules=passed,
        total_rules=len(PATTERNS),
        static_pass=(len(findings) == 0),
        findings=findings,
    )


def reconcile_revenue_views(estate: EstateConfig, tolerance_usd=Decimal("0.01")):
    delta = money(abs(estate.finance_revenue_usd - estate.bi_revenue_usd))
    pct = float((delta / estate.finance_revenue_usd) * Decimal("100")) if estate.finance_revenue_usd else 0.0
    return dict(
        estate=estate.name,
        finance_revenue_usd=estate.finance_revenue_usd,
        bi_revenue_usd=estate.bi_revenue_usd,
        delta_usd=delta,
        delta_pct=round(pct, 2),
        two_revenues_detected=(delta > tolerance_usd),
        note=estate.late_credit_filter_note,
    )


def audit_estate_full(estate: EstateConfig):
    lint = lint_estate(estate)
    recon = reconcile_revenue_views(estate)
    return dict(
        estate=estate.name,
        static_pass=lint["static_pass"],
        passed_rules=lint["passed_rules"],
        total_rules=lint["total_rules"],
        findings=lint["findings"],
        two_revenues_detected=recon["two_revenues_detected"],
        revenue_delta_usd=recon["delta_usd"],
        revenue_delta_pct=recon["delta_pct"],
        overall_clean=(lint["static_pass"] and not recon["two_revenues_detected"]),
    )


# ---------------------------------------------------------------------------
# 3. Golden set on a model two generations newer (aggregate vs item-level)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GoldenItemResult:
    item_id: str
    domain: str
    gen_n_strict: bool
    gen_n2_strict: bool
    gen_n2_loose: bool
    contract_violation: bool
    revenue_shift_usd: Decimal


def build_golden_60():
    """Deterministic 60-item golden set across 4 domains (15 items each):
    billing, lineage, sql_metrics, incident_triage.
    gen_n strict pass: 51/60 (85.0%).
    gen_n2 strict pass: 55/60 (91.7%, +6.7 pp aggregate gain),
    yet 4 items reliably regress (2 caught by contract, 2 silent semantic drift!).
    """
    domains = ("billing", "lineage", "sql_metrics", "incident_triage")
    items = []
    # 8 items improve (fail on gen_n -> pass on gen_n2): indices 0..7
    # 4 items regress (pass on gen_n -> fail on gen_n2):
    #   index 8, 9: billing contract violations (untyped cast / SELECT *) -> caught by contract
    #   index 10, 11: sql_metrics silent accrual-date drift -> missed by contract, passes loose!
    # 1 item stays fail (index 12)
    # 47 items stay pass (indices 13..59)
    for i in range(60):
        dom = domains[i % 4]
        iid = f"G{i+1:02d}"
        if i < 8:
            items.append(GoldenItemResult(iid, dom, False, True, True, False, money("0.00")))
        elif i in (8, 9):
            items.append(GoldenItemResult(iid, "billing", True, False, False, True, money("0.00")))
        elif i in (10, 11):
            shift = money("23400.00") if i == 10 else money("18400.00")
            items.append(GoldenItemResult(iid, "sql_metrics", True, False, True, False, shift))
        elif i == 12:
            items.append(GoldenItemResult(iid, dom, False, False, False, False, money("0.00")))
        else:
            items.append(GoldenItemResult(iid, dom, True, True, True, False, money("0.00")))
    return tuple(items)


GOLDEN_60 = build_golden_60()


def evaluate_migration(items=GOLDEN_60, max_regressed_items=0):
    n = len(items)
    base_pass = sum(1 for x in items if x.gen_n_strict)
    new_strict_pass = sum(1 for x in items if x.gen_n2_strict)
    new_loose_pass = sum(1 for x in items if x.gen_n2_loose)
    improved = [x for x in items if (not x.gen_n_strict) and x.gen_n2_strict]
    regressed = [x for x in items if x.gen_n_strict and (not x.gen_n2_strict)]
    caught_by_contract = [x for x in regressed if x.contract_violation]
    missed_by_contract = [x for x in regressed if not x.contract_violation]
    silent_rev_shift = money(sum((x.revenue_shift_usd for x in missed_by_contract), Decimal("0.00")))
    base_pct = round(100.0 * base_pass / n, 1)
    strict_pct = round(100.0 * new_strict_pass / n, 1)
    loose_pct = round(100.0 * new_loose_pass / n, 1)
    return dict(
        total_items=n,
        gen_n_pass=base_pass,
        gen_n_pct=base_pct,
        gen_n2_strict_pass=new_strict_pass,
        gen_n2_strict_pct=strict_pct,
        gen_n2_loose_pass=new_loose_pass,
        gen_n2_loose_pct=loose_pct,
        aggregate_delta_pp=round(strict_pct - base_pct, 1),
        loose_delta_pp=round(loose_pct - base_pct, 1),
        improved_count=len(improved),
        regressed_count=len(regressed),
        regressed_ids=[x.item_id for x in regressed],
        caught_by_contract_ids=[x.item_id for x in caught_by_contract],
        missed_by_contract_ids=[x.item_id for x in missed_by_contract],
        silent_revenue_shift_usd=silent_rev_shift,
        gate_passed=(len(regressed) <= max_regressed_items),
    )


# ---------------------------------------------------------------------------
# 4. The renaming cycle: evaluating any layer pitch by four durable tests
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class LayerPitch:
    label: str
    era: str
    single_owner: bool
    query_time_enforced: bool
    versioned_provenance: bool
    deterministic_test_gate: bool


RENAMING_PITCHES = (
    LayerPitch("Enterprise Data Dictionary", "2014", False, False, False, False),
    LayerPitch("Semantic Layer (governed metrics)", "2022", True, True, True, False),
    LayerPitch("AI-Ready Data Product", "2025", True, False, True, False),
    LayerPitch("Context Layer / Enterprise Ontology", "2026", True, True, True, True),
    LayerPitch("Agent Data API (untested pitch)", "2027", True, False, False, False),
)


def evaluate_layer_pitch(p: LayerPitch):
    checks = (p.single_owner, p.query_time_enforced, p.versioned_provenance, p.deterministic_test_gate)
    score = sum(1 for c in checks if c)
    verdict = "durable" if score == 4 else ("partial" if score >= 2 else "relabel_only")
    return dict(
        label=p.label,
        era=p.era,
        score=score,
        max_score=4,
        verdict=verdict,
    )


# ---------------------------------------------------------------------------
# 5. Summary, digest & register line 79 (chaining from Ch58 line 78)
# ---------------------------------------------------------------------------
def chapter59_summary():
    wb = audit_estate_full(WESTBROOK_ESTATE)
    hp = audit_estate_full(HARROW_PIKE_ESTATE)
    fi = audit_estate_full(SHADOW_TWO_REVENUES_ESTATE)
    mig = evaluate_migration()
    pitches = [evaluate_layer_pitch(p) for p in RENAMING_PITCHES]
    return dict(
        closing_on=CLOSING_ON,
        patterns_count=len(PATTERNS),
        antipatterns_count=len(ANTIPATTERNS),
        westbrook_clean=wb["overall_clean"],
        westbrook_rules=f"{wb['passed_rules']}/{wb['total_rules']}",
        harrow_pike_rules=f"{hp['passed_rules']}/{hp['total_rules']}",
        harrow_pike_findings=[f["code"] for f in hp["findings"]],
        shadow_static_pass=fi["static_pass"],
        shadow_two_revenues=fi["two_revenues_detected"],
        shadow_delta_usd=fi["revenue_delta_usd"],
        migration_delta_pp=mig["aggregate_delta_pp"],
        migration_regressed=mig["regressed_count"],
        migration_contract_caught=len(mig["caught_by_contract_ids"]),
        migration_contract_missed=len(mig["missed_by_contract_ids"]),
        migration_gate_passed=mig["gate_passed"],
        durable_pitches=sum(1 for x in pitches if x["verdict"] == "durable"),
    )


def patterns59_digest():
    s = chapter59_summary()
    payload = dict(
        seed=SEED,
        gate=GATE,
        closing_on=CLOSING_ON,
        wb_rules=s["westbrook_rules"],
        hp_rules=s["harrow_pike_rules"],
        hp_findings=s["harrow_pike_findings"],
        shadow_delta=str(s["shadow_delta_usd"]),
        mig_regressed=s["migration_regressed"],
        mig_caught=s["migration_contract_caught"],
        mig_missed=s["migration_contract_missed"],
    )
    return P.digest(payload)


def register59():
    es = T58.register58()
    s = chapter59_summary()
    body = dict(
        gate=GATE,
        recorded=CLOSING_ON,
        kind=(
            f"closing audit: westbrook={s['westbrook_rules']}(clean={s['westbrook_clean']}); "
            f"harrow_pike={s['harrow_pike_rules']}(open={','.join(s['harrow_pike_findings'])}); "
            f"shadow_fi=static_pass:{s['shadow_static_pass']},two_rev:{s['shadow_two_revenues']}; "
            f"migration=+{s['migration_delta_pp']}pp,regressed={s['migration_regressed']}"
            f"(contract={s['migration_contract_caught']},silent={s['migration_contract_missed']})"
        ),
        digest=patterns59_digest(),
    )
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]
