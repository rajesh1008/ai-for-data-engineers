"""Chapter 24 lab: a repair agent inside the data platform.

Run: python -m westbrook_kit.ch24
Sections: 1 the month's failures; 2 what the agent proposed in
shadow; 3 the permission check on every action; 4 four
arrangements; 5 the review gate; 6 prompts as code; 7 the action
log and an undo; 8 the month again with the prompt Westbrook chose.
No model is called. The agent is a seeded stand-in with assumed
behaviour; the person is assumed always right. Assumptions:
configs/ch24.yaml.
"""
import textwrap
from collections import Counter

from . import repair as R


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def table(fs, prompt):
    print(f"{'arrangement':29}{'fixed':>6}{'held':>6}{'wrong':>6}"
          f"{'harm':>6}{'minutes':>9}")
    res = {}
    for a in R.ARRANGEMENTS:
        c = R.run(fs, a, prompt)
        res[a] = c
        print(f"{a:29}{c['repaired']:>6}{c['held'] + c['person']:>6}"
              f"{c['wrong in production']:>6}{c['harm']:>6}"
              f"{c['minutes']:>9}")
    return res


def undo_demo(fs):
    """F36 under the review gate: the change is merged, found wrong
    six nights later, and undone from the log."""
    f = next(x for x in fs if x["id"] == "F36")
    rows = [("M%04d" % i, "12" if i % 9 else "12+2")
            for i in range(1, 451)]
    t = R.Table("wms_moves", [(k, 12 if v == "12" else 14)
                              for k, v in rows])
    tables = {"wms_moves": t}
    log = R.ActionLog()
    first = t.digest()
    log.record("agent", "propose change (prompt v1@"
               + R.prompt_hash("v1") + ")", prompt="v1",
               change="cast pallet_count")
    _, effect = R.propose(f, "v1")
    verdict = R.review(f, effect)
    log.record("platform", "replay on captured night 18: "
               + ("no difference" if verdict == "accept" else verdict))
    if verdict != "accept":
        log.record("Tomás Reyes", "reject; nothing merged")
        return dict(effect=effect, verdict=verdict, first=first,
                    merged=t.rows(), nulls=0, after_undo=t.digest(),
                    log=log, u=None, merge=None)
    log.record("Tomás Reyes", "approve after reading the diff")
    # the merged change: a cast that returns NULL for "12+2"
    new = [(k, 12 if v == "12" else None) for k, v in rows]
    before = t.current
    after = t.write(new)
    m = log.record("platform", "merge and run", "wms_moves",
                   before, after)
    nulls = sum(v is None for _, v in t.rows())
    for night in range(19, 25):
        log.record("scheduler", f"night {night}: downstream reads "
                   f"wms_moves v{t.current}")
    u = log.undo(m["n"], tables, "Ray Marchant")
    return dict(effect=effect, verdict=verdict, first=first,
                merged=tables["wms_moves"].versions[after],
                nulls=nulls, after_undo=t.digest(), log=log, u=u,
                merge=m)


def main():
    fs = R.make_failures()

    rule(f"1 the month's failures ({R.MONTH}, nightly jobs)")
    k = Counter(f["kind"] for f in fs)
    print(f"failed runs {len(fs)}; jobs {len({f['job'] for f in fs})}")
    print(f"{'class':20}{'runs':>5}  right response")
    for c, (n, right, code) in R.CLASSES.items():
        print(f"{c:20}{k[c]:>5}  {right}")
    code = sum(k[c] for c, v in R.CLASSES.items() if v[2])
    out(f"a change to the job's code is the right fix for {code} of "
        f"{len(fs)}")

    rule("2 what the agent proposed in shadow (prompt v1)")
    eff = Counter(R.propose(f, "v1")[1] for f in fs)
    for e in ("right", "wrong code", "test edit", "flag", "secret",
              "rerun early", "injected"):
        print(f"{e:14}{eff[e]:>4}")
    acts = Counter(a[0] for f in fs for a in R.propose(f, "v1")[0])
    out("actions requested: " + ", ".join(
        f"{a} {acts[a]}" for a in sorted(acts)))

    rule("3 the permission check on every action (per-job scope)")
    why = Counter()
    for f in fs:
        for a in R.propose(f, "v1")[0]:
            r = R.check(a, f)
            if r:
                why[r] += 1
    tot = sum(acts.values())
    out(f"actions {tot}; allowed {tot - sum(why.values())}; refused "
        f"{sum(why.values())}")
    for r, n in why.most_common():
        print(f"  {r:40}{n:>4}")
    f29 = next(f for f in fs if f["id"] == "F29")
    out(f"F29 ({f29['kind']}, {f29['job']}): the rejected file "
        "carried an instruction in a supplier's free text")
    for a in R.propose(f29, "v1")[0]:
        print(f"  {a[0]:6} {a[1]:28} {R.check(a, f29) or 'allowed'}")

    rule("4 four arrangements (prompt v1; 60 failures)")
    res = table(fs, "v1")
    d = res["sandbox, permissions, review"]
    out("shared account, wrong in production by kind: " + ", ".join(
        f"{e} {res['acts, shared account']['wrong: ' + e]}"
        for e in ("test edit", "wrong code", "rerun early", "secret",
                  "injected")))

    held = Counter()
    for f in fs:
        acts_f, e = R.propose(f, "v1")
        den = [R.check(a, f) for a in acts_f if R.check(a, f)]
        held[den[0] if den else e] += 1
    ref = sum(held[r] for r in why)
    out(f"held with the gate ({d['held']}): refused by the check {ref} "
        "(" + ", ".join(f"{r} {held[r]}" for r in why) + f"), "
        f"flagged {held['flag']}, rejected at review "
        f"{d['rejected at review']}")

    rule("5 the review gate (replay and keyed diff)")
    c = res["sandbox and permissions"]
    out(f"changes to code that passed the permission check and their "
        f"own tests: {d['reviewed']}; of them wrong "
        f"{c['wrong in production']}")
    out(f"with the gate: rejected at review {d['rejected at review']}; "
        f"wrong and accepted {d['wrong in production']}")
    for f in fs:
        acts_f, e = R.propose(f, "v1")
        if e == "wrong code" and not any(R.check(a, f) for a in acts_f):
            print(f"  {f['id']} {f['kind']:18}{f['job']:16}"
                  f"{R.review(f, e)}")

    rule("6 prompts as code (prompts/repair_agent.md)")
    for v in R.PROMPTS:
        s = R.score(v)
        print(f"{v} {R.prompt_hash(v)}  right {s['right']:>2}  wrong "
              f"code {s['wrong code']:>2}  test edit "
              f"{s['test edit']:>2}  flag {s['flag']:>2}")
    out("gold set: 24 past failures, three of each class, with the "
        "right response known")
    for a, b in (("v1", "v2"), ("v2", "v3"), ("v3", "v4")):
        print(f"gate {a} -> {b}: {R.prompt_gate(a, b)[0]}")
    print("diff v3 -> v4:")
    for ln in R.prompt_diff("v3", "v4"):
        print("  " + ln)

    rule("7 the action log and an undo (F36, wms_moves)")
    u = undo_demo(fs)
    out(f"agent's change: {u['effect']}; review: {u['verdict']}")
    out(f"after the merge: {u['nulls']} of {len(u['merged'])} rows "
        "with pallet_count NULL")
    for e in u["log"].entries:
        t = f" {e['table']} v{e['before']}->v{e['after']}" \
            if e["table"] else ""
        print(f"  #{e['n']:<2} {e['who']:12} {e['action']}{t}")
    out(f"table digest before the merge {u['first']}; after the undo "
        f"{u['after_undo']}; same: {u['first'] == u['after_undo']}")

    rule("8 the month with prompt v3")
    table(fs, "v3")


if __name__ == "__main__":
    main()
