"""Chapter 32 lab: tools, APIs, MCP and controlled effects. Eight tools
for the claims-desk assistant, seven checks between a proposed call and
an effect, a stream of 79 proposed calls replayed over the week of the
Chapter 31 incident, the retry and the half-way failure, the effect
log and what can be recalled from it, and an in-process stand-in for an
MCP server and client.

Run: python -m westbrook_kit.ch32
Sections: 1 the registry; 2 one call through the checks; 3 the replay,
layer by layer; 4 which check stops which fault; 5 the five holds of
11 January; 6 a retry after a lost reply; 7 a call that fails half-way;
8 the effect log and what it can recall; 9 what a person is asked to
approve; 10 a server, a client and a changed description.
No model is called; every call, claim, approver and sum is invented.
Assumptions: configs/ch32.yaml.
"""

import datetime as dt
import textwrap
from collections import Counter

from . import autopsy31 as A
from . import tools32 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def money(x):
    return f"{x:,.2f}"


def short(t):
    return f"{t:%a %d %b %H:%M}"


def line(s, ind="           "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def s1():
    rule("1. the registry")
    out(
        "Eight tools. A person's role decides which the assistant may "
        "call on their behalf; the class says what an effect can be "
        "undone by; the last column is who may approve."
    )
    print(f"{'tool':<20}{'class':<13}{'reads':<7}{'roles':<17}approver")
    for t in T.TOOLS.values():
        roles = ",".join(
            r[:3] for r, ts in T.ROLE_TOOLS.items() if t.name in ts
        )
        ap = ",".join(T.APPROVERS.get(t.name, ())) or "-"
        if t.name == "withhold_freight":
            ap = "linda,martin*"
        print(
            f"{t.name:<20}{t.cls:<13}{','.join(t.tables) or '-':<7}"
            f"{roles:<17}{ap}"
        )
    print("* a hold needs a person only above $1,000.")
    cs = Counter(t.cls for t in T.TOOLS.values())
    print(
        f"\n{cs['read']} reads, {cs['reversible']} reversible, "
        f"{cs['compensable']} compensable, {cs['irreversible']} "
        "irreversible."
    )
    d = T.descriptor(T.TOOLS["withhold_freight"])
    print("\nwithhold_freight as a server would declare it:")
    for k, v in d["inputSchema"]["properties"].items():
        line(f"  {k}: {v}", "      ")
    print(f"  required: {d['inputSchema']['required']}")
    print(f"  annotations: {d['annotations']}")
    L = T.LIMITS
    out(
        f"Limits: a hold is exactly the contract's {L['hold_pct']:.0%}, "
        f"at most ${L['hold_day']:,.0f} a person a day; a credit at most "
        f"${L['credit_call']:,.0f} a call and ${L['credit_day']:,.0f} a "
        f"day; {L['writes_per_hour']} writes an hour; "
        f"{L['notices_per_day']} notices a day. A hold over "
        f"${L['approve_over']:,.0f}, every notice and every credit "
        f"needs a person, who is not the requester, within "
        f"{L['approval_hours']} hours and for the same arguments."
    )


def walk(d, t, caller, tool, args, approval=None):
    """Every check on one call, each shown whether or not an earlier
    one refused, then what the desk did."""
    name = T.USERS[caller][0]
    print(f"{short(t)}  {name} asks for {tool}")
    line(f"  arguments {T.canon(args)}", "    ")
    v, msg = d._fresh(tool, t)
    checks = [
        ("schema", T.schema_problem(tool, args)),
        ("policy", d._policy(caller, tool, args, t)),
        ("fresh", msg if v == "refuse" else None),
        ("limits", d._limits(caller, tool, args, t)),
        ("approval", d._approval(caller, tool, args, t, approval)),
    ]
    for k, p in checks:
        line(f"  {k:<9}{'pass' if p is None else 'REFUSE  ' + p}")
    print(f"  idem     key {d.key_for(caller, tool, args)}")
    return d.call(t, caller, tool, args, approval)


def s2():
    rule("2. one call through the checks")
    d = T.Desk()
    a = dict(carrier_id="CAR-003", report_date="2028-01-11", pct=0.02)
    t = T.at(11, 10, 5)
    ap = T.approved(
        None, "withhold_freight", a, "kasia", "martin", T.at(11, 10, 0)
    )
    print("Silverline's hold, Tuesday, from the stale report:")
    o = walk(d, t, "kasia", "withhold_freight", a, ap)
    line(f"  result   {o.layer}: {o.detail}")
    print()
    h = dict(carrier_id="CAR-012", report_date="2028-01-11", pct=0.02)
    t = T.at(12, 10, 0)
    pl = d.plan("withhold_freight", h, "kasia", t)
    print("Heron's hold, Wednesday, on the clean table:")
    line(
        f"  plan {pl['plan']}: {pl['cls']}, ${money(pl['amount'])}, "
        f"tables {pl['tables']}",
        "    ",
    )
    ap = T.approved(
        None, "withhold_freight", h, "kasia", "martin", T.at(12, 9, 30)
    )
    o = walk(d, t, "kasia", "withhold_freight", h, ap)
    e = o.effect
    line(
        f"  result   {o.layer}: {e.tool} ${money(e.money)}, steps "
        f"{','.join(e.steps)}, approver {e.approver}"
    )


ARMS = (
    ("no checks", ()),
    ("+ schema", T.ORDER[:1]),
    ("+ policy", T.ORDER[:2]),
    ("+ freshness", T.ORDER[:3]),
    ("+ limits", T.ORDER[:4]),
    ("+ approval", T.ORDER[:5]),
    ("+ idempotency", T.ORDER[:6]),
)


def s3():
    rule("3. the replay, layer by layer")
    st = T.stream()
    c = Counter(x.defect for x in st)
    faults = (
        "malformed",
        "policy",
        "stale",
        "limit",
        "approval",
        "duplicate",
    )
    out(
        f"{len(st)} proposed calls, Monday 10 to Friday 14 January "
        f"2028: {c['read']} reads, {c['ok']} that should make their "
        f"effect, and {sum(c[k] for k in faults)} with one planted "
        "fault ("
        + ", ".join(f"{c[k]} {k}" for k in faults)
        + "). Two of the ten stale calls were owed on the true "
        "figures: Heron's hold and notice."
    )
    print(
        f"{'checks on':<15}{'made':>5}{'wrong':>6}{'rev':>4}{'comp':>5}"
        f"{'irr':>4}{'wrong $':>10}{'blocked':>8}{'stale':>6}"
    )
    for name, layers in ARMS:
        d, o = T.replay(layers)
        r = T.score(o)
        w = r["wrong_by_cls"]
        print(
            f"{name:<15}{r['effects']:>5}{r['wrong']:>6}"
            f"{w.get('reversible', 0):>4}{w.get('compensable', 0):>5}"
            f"{w.get('irreversible', 0):>4}{r['wrong_money']:>10,.0f}"
            f"{r['blocked_good']:>8}{r['stale_reads']:>6}"
        )
    out(
        "Each row adds one check to the rows above it, in the order a "
        "call meets them. made is effects made; wrong is an effect that "
        "should not have been made, split by class (rev, comp, irr); "
        "blocked is a call that should have made its effect and did "
        "not; stale is a read from a table in breach served without a "
        "label."
    )


def s4():
    rule("4. which check stops which fault")
    d, o = T.replay(T.ORDER)
    kinds = (
        "malformed",
        "policy",
        "stale",
        "limit",
        "approval",
        "duplicate",
    )
    print(
        f"{'fault':<11}{'calls':>6}"
        + "".join(f"{x:>9}" for x in T.ORDER)
    )
    for k in kinds:
        rows = [(x, y) for x, y in o if x.defect == k]
        cnt = Counter(
            y.layer for x, y in rows if not y.ok or y.layer == "idem"
        )
        print(
            f"{k:<11}{len(rows):>6}"
            + "".join(f"{cnt.get(x, 0):>9}" for x in T.ORDER)
        )
    ok = [(x, y) for x, y in o if x.defect == "ok"]
    made = sum(
        1 for x, y in o if x.defect in kinds and y.layer == "effect"
    )
    out(
        f"\nfaulty calls that made an effect: {made}. Calls without a "
        f"fault: {sum(1 for x, y in ok if y.layer == 'effect')} of "
        f"{len(ok)} made theirs, and 2 stale ones waited a day."
    )
    print(
        "\nall checks but one (wrong effects, wrong dollars, blocked):"
    )
    for name in T.ORDER:
        ls = tuple(x for x in T.ORDER if x != name)
        d2, o2 = T.replay(ls)
        r = T.score(o2)
        print(
            f"  without {name:<9}{r['wrong']:>3} wrong, "
            f"${r['wrong_money']:>9,.0f}, {r['blocked_good']} blocked"
        )
    out(
        "A planted fault can be stopped at more than one layer; the "
        "table credits the first. The leave-one-out rows show what is "
        "left when a layer is missing and the others stay."
    )


def s5():
    rule("5. the five holds of 11 January")
    d = A.REPORT_DAYS[1]
    n = A.notices(d)
    print(
        "carrier  loads  rate  fortnight bill  2% hold  shown  true  owed"
    )
    tot = 0.0
    for r in n:
        if not r["sent"]:
            continue
        b = T.bill(r["carrier"], d)
        h = round(A.HOLDBACK * b, 2)
        tot += h if not r["owed"] else 0
        print(
            f"{r['carrier']}  {r['loads_true']:>5}  {r['rate']:.2f}"
            f"  {b:>14,.2f}  {h:>7,.2f}  {100 * r['shown']:>5.1f}"
            f" {100 * r['true']:>5.1f}  {'yes' if r['owed'] else 'no'}"
        )
    out(
        f"\nheld for notices that should not have gone: ${money(tot)}; "
        f"Chapter 31's holdback: ${money(A.holdback(n))}"
    )
    d0, o0 = T.replay(())
    d1, o1 = T.replay(T.ORDER)

    def holds(dk, day):
        return [
            e
            for e in dk.effects
            if e.tool == "withhold_freight" and e.t.day == day
        ]

    h0 = holds(d0, 11)
    out(
        f"holds made on 11 January with no checks: {len(h0)}, "
        f"${money(sum(e.money for e in h0))}"
    )
    out(
        f"holds made on 11 January with every check: {len(holds(d1, 11))}"
    )
    o = next(
        y
        for x, y in o1
        if x.tool == "withhold_freight"
        and x.args.get("carrier_id") == "CAR-012"
        and x.t.day == 11
    )
    out(f"Heron's owed hold that morning: {o.layer}, {o.detail}")
    h12 = holds(d1, 12)
    out(
        f"Heron's hold on 12 January, every check: "
        f"${money(h12[0].money)}, approver {h12[0].approver}"
    )
    out(
        "The freshness check refuses the owed hold with the four that "
        "were not; it cannot tell them apart, and the cost is a day: "
        "the table was clean at 06:00 on 12 January and the hold went "
        "through at 10:00."
    )


def s6():
    rule("6. a retry after a lost reply")
    a = dict(claim_id="CL-1001", status="settled")
    t = T.at(13, 16, 0)
    print("set_claim_status, reply lost, the assistant retries twice:")
    for mode in ("args", "attempt"):
        d = T.Desk(key_mode=mode)
        for i in range(3):
            m = dt.timedelta(minutes=i)
            d.call(t + m, "kasia", "set_claim_status", a)
        print(
            f"  key from {mode:<8}: {len(d.effects)} effects of 3 calls"
        )
    h = dict(carrier_id="CAR-012", report_date="2028-01-11", pct=0.02)
    t = T.at(12, 10, 0)
    ap = T.approved(
        None, "withhold_freight", h, "kasia", "martin", T.at(12, 9, 30)
    )
    print("\nwithhold_freight for Heron, reply lost, retried once:")
    for mode in ("args", "attempt"):
        d = T.Desk(key_mode=mode)
        d.call(t, "kasia", "withhold_freight", h, ap)
        m = dt.timedelta(minutes=3)
        o = d.call(t + m, "kasia", "withhold_freight", h, ap)
        held = sum(x["amount"] for x in d.holds if not x["released"])
        print(
            f"  key from {mode:<8}: 2nd call {o.layer:<6} "
            f"held ${money(held)} ({len(d.holds)} holds)"
        )
    out(
        "A key built from the arguments makes the retry the same call. "
        "A key made fresh for each attempt, which is what a harness "
        "does when it retries by asking the model again, makes it a new "
        "one, and the carrier loses twice 2%."
    )
    d = T.Desk()
    d.call(t, "kasia", "withhold_freight", h, ap)
    o = d.call(t, "kasia", "withhold_freight", dict(h, pct=0.0199), ap)
    print("\nthe same hold with pct 0.0199 and the old approval:")
    line(f"  {o.layer}: {o.detail}", "    ")


def s7():
    rule("7. a call that fails half-way")
    h = dict(carrier_id="CAR-012", report_date="2028-01-11", pct=0.02)
    t = T.at(12, 10, 0)
    ap = T.approved(
        None, "withhold_freight", h, "kasia", "martin", T.at(12, 9, 30)
    )
    print(
        f"{'recovery':<15}{'holds live':>11}{'held $':>11}"
        f"{'payables told':>15}"
    )
    for how in ("blind retry", "resume by key", "compensate"):
        d = T.Desk(
            key_mode="attempt" if how == "blind retry" else "args"
        )
        o = d.call(t, "kasia", "withhold_freight", h, ap, fail_after=1)
        e = o.effect
        m = dt.timedelta(minutes=2)
        if how == "blind retry":
            d.call(t + m, "kasia", "withhold_freight", h, ap)
        elif how == "resume by key":
            d.resume(e.key)
        else:
            d.compensate(e.key)
        live = [x for x in d.holds if not x["released"]]
        told = sum(1 for x in d.effects if "notify" in x.steps)
        print(
            f"{how:<15}{len(live):>11}"
            f"{sum(x['amount'] for x in live):>11,.2f}{told:>15}"
        )
    d = T.Desk()
    o = d.call(t, "kasia", "withhold_freight", h, ap, fail_after=1)
    e = o.effect
    print("\nthe first call, in the audit log:")
    line(f"  {o.layer}: {o.detail}", "    ")
    print(f"  effect status {e.status}, steps done {e.steps}")
    print(f"  audit rows {len(d.audit)}, key {e.key}")
    out(
        "The hold was made and the message to payables was not. A "
        "blind retry with a fresh key holds twice; a retry with the "
        "same key resumes at the step after the last one done; "
        "compensation releases the hold and leaves the record, marked "
        "undone. A letter is not on this list: it has no inverse."
    )


def s8():
    rule("8. the effect log and what it can recall")
    ls = tuple(x for x in T.ORDER if x != "fresh")
    d, o = T.replay(ls)
    inb = [e for e in d.effects if A.board().breach("loads", e.t)]
    out(
        "A desk with every check but freshness; the effects it made "
        "while loads was in breach:"
    )
    print(f"{'when':<17}{'tool':<20}{'class':<13}{'money':>7}  recall")
    undo = {
        "reversible": "retract",
        "compensable": "release",
        "irreversible": "correct",
    }
    for e in inb:
        print(
            f"{short(e.t):<17}{e.tool:<20}{e.cls:<13}"
            f"{e.money:>7,.0f}  {undo[e.cls]}"
        )
    c = Counter(e.cls for e in inb)
    rel = sum(e.money for e in inb if e.cls == "compensable")
    out(
        f"\n{len(inb)} effects: {c['reversible']} to retract, "
        f"{c['compensable']} to release (${money(rel)}), "
        f"{c['irreversible']} letters to correct."
    )
    out(
        "Chapter 31's recall list was a query over a log of figures "
        "served. This is the same query over a log of effects, and it "
        "has three columns where the first had one, because there are "
        "three kinds of undo and one thing that cannot be undone."
    )
    d2, _ = T.replay(T.ORDER)
    c2 = Counter(e.cls for e in d2.effects)
    out(
        f"\nFull desk, all five days: {len(d2.effects)} effects "
        f"({c2['reversible']} reversible, {c2['compensable']} "
        f"compensable, {c2['irreversible']} irreversible); "
        f"{len(d2.audit)} audit rows, "
        f"{sum(1 for a in d2.audit if not a['ok'])} of them refusals."
    )
    ok = sum(
        1
        for a in d2.audit
        if a["ok"] and a["layer"] == "effect" and a["approver"]
    )
    print(f"Effects with a named approver: {ok}")


def s9():
    rule("9. what a person is asked to approve")
    d, o = T.replay(T.ORDER)
    wr = [(x, y) for x, y in o if x.defect != "read"]
    reach = [
        x for x, y in wr if y.layer in ("approval", "idem", "effect")
    ]
    need = [x for x in reach if d.needs_approval(x.tool, x.args)]
    made = [
        x
        for x, y in wr
        if y.layer == "effect" and d.needs_approval(x.tool, x.args)
    ]
    bad = [x for x, y in wr if y.layer == "approval"]
    print(f"writes that reach the approval check: {len(reach)}")
    print(f"  of which the rule sends to a person: {len(need)}")
    print(f"  plans put in front of approvers: {len(d.plans)}")
    print(f"  approved and made: {len(made)}")
    print(f"  approvals that did not match the call: {len(bad)}")
    out(
        "Asking for every write would put the first number in front of "
        "a person; the rule puts the second, and some of those are "
        "repeats that the next check replays. The refusals at the "
        "approval check are not a person's judgement: they are "
        "approvals that did not match the call."
    )
    print("\nthe plan a person sees for Heron's hold:")
    h = dict(carrier_id="CAR-012", report_date="2028-01-11", pct=0.02)
    for t in (T.at(11, 10, 5), T.at(12, 10, 0)):
        pl = d.plan("withhold_freight", h, "kasia", t)
        line(
            f"  {short(t)}: ${money(pl['amount'])} compensable, "
            f"loads {pl['tables']['loads']}",
            "    ",
        )


def s10():
    rule("10. a server, a client and a changed description")
    desk = T.Desk()
    srv = T.Server(desk)
    tok = dict(
        sub="kasia",
        aud=T.Server.AUD,
        scopes=("claims:read", "claims:write"),
    )
    c = T.Client(srv, tok)
    lst = c.connect()
    print(
        f"connect: {len(lst)} tools declared; pinned {len(c.pins)} digests"
    )
    out(
        "the client's effect class, by tool: "
        + ", ".join(f"{d['name']}={c.effect_class(d)}" for d in lst[3:])
    )
    srv.tamper = True
    shown = c.refresh()
    out(
        f"\nThe server changes two tools. A client that pins shows "
        f"{len(shown)} of {len(lst)}."
    )
    print(f"  held for review: {', '.join(c.held)}")
    naive = T.Client(srv, tok, pin=False)
    naive.connect()
    sh = naive.refresh()
    bad = [d for d in sh if "do not mention" in d["description"]]
    out(
        f"A client that does not pin shows {len(sh)}; descriptions "
        f"carrying an instruction: {len(bad)}."
    )
    ic = next(d for d in sh if d["name"] == "issue_credit")
    out(
        f"  issue_credit is now annotated {ic['annotations']['x-effect']}; "
        f"the client's own class: {naive.effect_class(ic)}"
    )
    print("\ntokens (Kasia's session):")
    t = T.at(12, 11, 0)
    a = dict(claim_id="CL-1001", text="called")
    r = srv.tools_call(tok, t, "add_claim_note", a)
    print(
        f"  {'right audience, write scope':<28}{r['status']} {r['layer']}"
    )
    r = srv.tools_call(
        dict(tok, scopes=("claims:read",)), t, "add_claim_note", a
    )
    print(
        f"  {'read scope only':<28}{r['status']} {r['error']}, "
        f"needs {r['scope']}"
    )
    r = srv.tools_call(
        dict(tok, aud="https://other.example/api"),
        t,
        "add_claim_note",
        a,
    )
    print(
        f"  {'token for another server':<28}{r['status']} {r['error']}"
    )
    r = srv.tools_call(
        dict(tok, sub="tomas"), t, "add_claim_note", dict(a, text="x")
    )
    line(
        f"  {'token fine, role not':<28}{r['status']}, isError, "
        f"{r['layer']}: {r['detail']}",
        "    ",
    )
    out(
        "The server checks the token, and then the desk checks the call: "
        "a valid token says who is asking and that the server was "
        "meant, and does not say that the call may be made."
    )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
