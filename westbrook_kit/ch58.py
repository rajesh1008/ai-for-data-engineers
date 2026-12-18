"""Chapter 58 lab: Westbrook from both sides of the table —
vendor bake-off, CFO review, external audit, customer SLA dossier,
and structured FDE hiring panel.

Run: python -m westbrook_kit.ch58
Sections: s1 vendor bake-off scorecard; s2 CFO review & commitment
sensitivity; s3 external audit access & findings; s4 customer SLA
vs upstream cloud SLA; s5 FDE hiring panel & calibration; s6 five-table
gate summary; s7 register line 78.
Nothing is called; no model, network or vendor.
"""

from . import table58 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def s1():
    rule("1. vendor bake-off scorecard (verified: fixture)")
    print("vendor           pub%   gold%  p95ms  all_in  port  prov   score  eligible")
    for r in T.bakeoff_table(include_rework=True):
        print(
            f"{r['name']:<16} {r['public_bench_pct']:>4.1f}  "
            f"{r['golden_pass_rate']*100:>5.1f}  {r['p95_ms']:>5}  "
            f"${r['all_in_usd']:>5}  {r['portability']:>4.2f}  "
            f"{r['provenance']:>4.2f}  {r['score']:>6.4f}  {r['eligible']}"
        )
        for v in r["vetoes"]:
            print(f"   veto: {v}")


def s2():
    rule("2. CFO review pack and commitment sensitivity (verified)")
    cfo = T.cfo_review_pack()
    print(
        f"6Q TCA=${cfo['cum_tca_usd']:,.2f} | hard=${cfo['cum_hard_usd']:,.2f} | "
        f"net_hard=${cfo['cum_net_hard_usd']:,.2f} | payback={cfo['hard_payback_quarter']} "
        f"({cfo['hard_payback_quarters']}Q)"
    )
    print(
        f"base hard ROI={cfo['base_hard_roi']:.3f} | downside net=${cfo['downside_net_hard_usd']:,.2f} | "
        f"allocated={cfo['allocated_share']*100:.0f}% | passed={cfo['passed']}"
    )
    lo, hi = cfo["unit_cost_range_l3"]
    print(f"steady-state L3 cost per verified output range: ${lo} to ${hi}")
    print("demand   payg_usd  commit_usd  savings_usd  commit_wins")
    for row in T.commitment_sensitivity():
        print(
            f"{row['demand_factor']:>5.2f}x  {row['payg_usd']:>9,.2f}  "
            f"{row['commit_usd']:>10,.2f}  {row['savings_usd']:>11,.2f}  {row['commit_wins']}"
        )


def s3():
    rule("3. external audit access tiers and findings (verified)")
    aud = T.evaluate_audit()
    for c in T.AUDIT_CONTROLS:
        print(
            f"{c.control_id} [{c.access_tier:<15}] fresh={c.evidence_fresh_days:>2}d/"
            f"{c.max_fresh_days}d  finding={c.finding:<8} | {c.area}"
        )
    print(
        f"audit opinion: {aud['opinion']} | score={aud['score']}/100 | "
        f"counts={aud['counts']} | black_box_only={aud['black_box_only']} | stale={aud['stale']}"
    )


def s4():
    rule("4. customer SLA vs upstream cloud SLA (verified)")
    sla = T.evaluate_customer_sla()
    print(
        f"upstream cloud SLA (HTTP 500 only): uptime={sla['uptime_pct']:.4f}% | "
        f"credit={sla['cloud_credit_pct']*100:.0f}% (${sla['cloud_credit_usd']:,.2f})"
    )
    print(
        f"Westbrook operational SLO: wrong={sla['total_wrong']}/{T.MONTHLY_TOTAL_OUTPUTS} "
        f"({sla['wrong_share']*100:.2f}%) | max_lag={sla['max_freshness_lag_min']}m | "
        f"credit={sla['westbrook_credit_pct']*100:.0f}% (${sla['westbrook_credit_usd']:,.2f})"
    )
    print(f"silent breach (cloud green, customer breached): {sla['silent_breach']}")
    for b in sla["breaches"]:
        print(f"   breach: {b}")


def s5():
    rule("5. FDE hiring panel and rater calibration (verified)")
    print("cand     track                         comp   decision     flags")
    for c in T.CANDIDATES:
        h = T.evaluate_candidate(c)
        flags = "; ".join(h["spread_flags"] + h["floor_fails"]) or "none"
        print(
            f"{h['candidate_id']:<8} {h['role_track']:<28} {h['composite']:>5.3f}  "
            f"{h['decision']:<11}  {flags}"
        )


def s6():
    rule("6. five-table gate summary (verified)")
    s = T.five_table_summary()
    print(f"bake-off winner: {s['bakeoff_winner']} (vetoed: {s['bakeoff_vetoed']})")
    print(f"CFO review passed: {s['cfo_passed']}")
    print(f"external audit: {s['audit_opinion']} (score {s['audit_score']}/100)")
    print(f"customer SLA: silent_breach={s['sla_silent_breach']} (credit ${s['sla_westbrook_credit_usd']:,.2f})")
    print(f"hiring panel: hire={s['hires']} recalibrate={s['recalibrates']} no_hire={s['no_hires']}")


def s7():
    rule("7. the register")
    es = T.register58()
    print(
        f"{len(es)} lines; head {es[-1]['chain']}; "
        f"digest {es[-1]['digest']}"
    )
    print(f"prev line 77 head: {es[-2]['chain']}")


def main():
    s1()
    s2()
    s3()
    s4()
    s5()
    s6()
    s7()


if __name__ == "__main__":
    main()
