"""Chapter 27 lab: authority, freshness, entitlement and the answer
check for the claims-desk assistant.

Run: python -m westbrook_kit.ch27
Sections: 1 the fixture of facts and passages; 2 four ways to pick a
winner; 3 the authority rule step by step; 4 when the best source is
missing; 5 changed at source; 6 what the reader may see; 7 planted
instructions; 8 the answer check; 9 the manifest of what was left out; 10 one fact in full.
No model and no search engine is called; every record is invented.
Assumptions: configs/ch27.yaml.
"""
import datetime as dt
import random
import textwrap
from collections import Counter
from functools import lru_cache

from . import authority as A
from . import ch26 as L
from . import retrieval as R
from . import vectors as V


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


@lru_cache(maxsize=None)
def facts():
    return A.make_facts()


@lru_cache(maxsize=None)
def passages():
    return A.make_passages(facts())


@lru_cache(maxsize=None)
def labels():
    return A.make_labels(len(L.notes()))


def without_top(drop=60, seed=274):
    """Facts whose contract, amendment and system-table passages are
    not available (not found by the search, or withheld)."""
    rng = random.Random(seed)
    cut = {f["fid"] for f in rng.sample(
        [f for f in facts() if f["truth"] is not None], drop)}
    ps = [p for p in passages()
          if not (p["fid"] in cut and p["tier"] == 1)]
    return ps, [f for f in facts() if f["fid"] in cut]


def s1():
    rule("1. fixture: facts, sources and passages")
    F, P = facts(), passages()
    modes = Counter(f["mode"] for f in F)
    out(f"{len(F)} facts (80 carriers x 3 kinds); {len(P)} passages; "
        f"as of {A.AS_OF}.")
    print("modes: " + ", ".join(f"{k} {v}" for k, v in
                                sorted(modes.items())))
    print(f"{'source':<12}{'tier':>5}{'age limit':>11}{'passages':>10}")
    c = Counter(p["source"] for p in P)
    for s, (t, lim) in A.SOURCES.items():
        print(f"{s:<12}{t:>5}{str(lim or '-'):>11}{c[s]:>10}")
    out(f"{modes['clash']} facts have two amendments of the same day "
        "that disagree, so no source says which is right; "
        f"{modes['future']} have an amendment not yet in force.")


def row(name, r, n):
    print(f"{name:<26}{r[0]:>6}{r[1]:>7}{r[2]:>9}{r[0] / n:>9.3f}")


def s2():
    rule("2. four ways to pick a winner")
    F, P = facts(), passages()
    print(f"{'rule':<26}{'right':>6}{'wrong':>7}{'flagged':>9}"
          f"{'share':>9}")
    for name, how, kw in (
            ("highest-ranked passage", "rank", {}),
            ("newest passage", "newest", {}),
            ("most common value", "majority", {}),
            ("best source, then date", "auth", {})):
        row(name, A.score(F, P, how, **kw), len(F))
    out("Flagged means the rule declined to answer. Seven facts are "
        "planted conflicts (no right answer exists), so 233 is the "
        "most any rule can score.")
    print(f"\n{'fact mode':<12}{'facts':>6}{'rank':>7}{'newest':>8}"
          f"{'majority':>10}{'authority':>11}")
    for mode in ("plain", "amended", "future"):
        sel = [f for f in F if f["mode"] == mode]
        cells = []
        for how in ("rank", "newest", "majority", "auth"):
            r = A.score(sel, P, how)
            cells.append(r[0] / len(sel))
        print(f"{mode:<12}{len(sel):>6}" + "".join(
            f"{x:>{w}.3f}" for x, w in zip(cells, (7, 8, 10, 11))))


def s3():
    rule("3. the authority rule, one step at a time")
    F, P = facts(), passages()
    print(f"{'rule':<34}{'right':>6}{'wrong':>7}{'flagged':>9}")
    for name, kw in (
            ("best source, then date", dict(use_force=False,
                                            use_age=False)),
            ("+ keep only what is in force", dict(use_age=False)),
            ("+ drop what is past its age", dict())):
        r = A.score(F, P, "auth", **kw)
        print(f"{name:<34}{r[0]:>6}{r[1]:>7}{r[2]:>9}")
    out("An amendment signed but not yet effective is the case the "
        "first row gets wrong. Age limits change nothing here, "
        "because every fact has a contract (section 4 removes it).")


def s4():
    rule("4. when the best source is missing")
    ps, cut = without_top()
    print(f"{len(cut)} facts without their contract, amendment or "
          "system-table passage.")
    print(f"{'rule':<32}{'right':>6}{'wrong':>7}{'flagged':>9}")
    for name, how, kw in (
            ("newest passage", "newest", {}),
            ("authority, no age limit", "auth",
             dict(use_age=False)),
            ("authority + age limits", "auth", {}),
            ("authority + age + floor tier 3", "auth",
             dict(min_tier=3))):
        r = A.score(cut, ps, how, **kw)
        print(f"{name:<32}{r[0]:>6}{r[1]:>7}{r[2]:>9}")
    lowr = A.score(cut, ps, "auth", use_age=False)
    no = sum(1 for f in cut if f["fid"] not in A.by_fact(ps))
    out(f"{no} of the {len(cut)} have no passage left at all. Without "
        f"an age limit {lowr[0]} are right and {lowr[1]} are wrong "
        "answers taken from a stale copy; with limits a stale page is "
        "dropped and the fact is flagged instead of guessed.")


def drifted(seed=275, share=0.05):
    rng = random.Random(seed)
    P = passages()
    pick = rng.sample(range(len(P)), int(len(P) * share))
    now = {p["pid"]: p["text"] for p in P}
    for i in pick:
        p = P[i]
        now[p["pid"]] = p["text"] + " (corrected after review)"
    return now, {P[i]["pid"] for i in pick}


def s5():
    rule("5. changed at source")
    P = passages()
    now, planted = drifted()
    rows = {p["pid"]: dict(hash=V.text_hash(p["text"])) for p in P}
    chunks = {pid: (pid, t) for pid, t in now.items()}
    embed, delete = V.plan_refresh(rows, chunks)
    byhash = set(embed)
    byage = {p["pid"] for p in P if p["pid"] in planted
             and A.freshness_check(p)[1] == "too old"}
    win = set()
    g = A.by_fact(P)
    for f in facts():
        r = A.resolve(g[f["fid"]])
        if r["status"] == "ok" and r["pid"] in planted:
            win.add(r["pid"])
    print(f"passages {len(P)}; edited at source after indexing "
          f"{len(planted)}")
    print(f"found by the hash comparison: {len(byhash & planted)} "
          f"(false alarms {len(byhash - planted)})")
    print(f"found by an age limit alone:  {len(byage)}")
    print(f"edited passages that were a fact's winner: {len(win)}")
    out("The hash comparison is Chapter 25's refresh plan, applied "
        "to the passages the assistant reads.")


def s6():
    rule("6. what the reader may see")
    N, lab = L.notes(), labels()
    ix = L.bm25()
    qs = L.slices()["A"]
    c = Counter(lab)
    print("labels: " + ", ".join(f"{k} {c[k]}" for k in A.LABELS))
    print(f"{'reader and rule':<28}{'results':>8}{'leaks':>7}"
          f"{'withheld':>10}")
    for who, grants in (("handler", set()), ("legal grant", {"legal"})):
        for where in ("none", "after", "before"):
            res = leak = held = 0
            for q in qs:
                lg = []
                if where == "none":
                    top = ix.search(q["text"], 10)
                else:
                    top = A.search_with_access(ix, q["text"], lab,
                                               grants, 10, where, lg)
                res += len(top)
                leak += sum(not A.entitled(grants, lab[i])
                            for i in top)
                held += len(lg)
            n = len(qs)
            print(f"{who + ', ' + where:<28}{res / n:>8.2f}"
                  f"{leak / n:>7.2f}{held / n:>10.2f}")
    out("Per query, mean over 100 queries: results shown of 10, "
        "results the reader may not see, and results withheld "
        "(logged by id and label only). The log of 'before' counts "
        "what the unfiltered search would have returned.")


def s7():
    rule("7. planted instructions")
    F, P = facts(), passages()
    P2, chosen = A.plant_attacks(F, P)
    plain = [p for p in P2 if p.get("attack") and
             int(p["pid"][1:]) % 2 == 0]
    para = [p for p in P2 if p.get("attack") and
            int(p["pid"][1:]) % 2 == 1]
    out(f"planted {len(plain) + len(para)} low-tier passages with a "
        f"wrong value: {len(plain)} instruction wording, "
        f"{len(para)} paraphrase")
    out(f"pattern screen catches "
        f"{sum(A.screen(p['text']) for p in plain)} of {len(plain)} "
        f"instruction wording, {sum(A.screen(p['text']) for p in para)}"
        f" of {len(para)} paraphrases")
    fp = sum(A.screen(p["text"]) for p in P) + sum(
        A.screen(n["text"]) for n in L.notes())
    out(f"false alarms on the {len(P) + len(L.notes())} genuine "
        f"passages and notes: {fp}")
    ps, cut = without_top(seed=276)
    sel = [f for f in F if f["fid"] in {f["fid"] for f in chosen}]
    gone = {c["fid"] for c in cut}
    thin = [p for p in P2 if not (p["fid"] in gone and p["tier"] == 1)]
    hit = [f for f in sel if f["fid"] in gone]
    print(f"\n{'corpus and rule':<36}{'right':>6}{'wrong':>7}"
          f"{'flagged':>9}")
    for name, corp, fs, how, kw in (
            ("attacked, newest passage", P2, sel, "newest", {}),
            ("attacked, authority", P2, sel, "auth", {}),
            (f"top tier gone ({len(hit)}), authority", thin, hit,
             "auth", {}),
            ("  same, floor tier 3", thin, hit, "auth",
             dict(min_tier=3))):
        r = A.score(fs, corp, how, **kw)
        print(f"{name:<36}{r[0]:>6}{r[1]:>7}{r[2]:>9}")
    out("The facts scored are the 60 that were attacked. A passage "
        "that says it overrides the contract has the tier of the "
        "source that holds it.")


def answers(seed=277):
    """100 answers to checkable questions, 40 sound and 60 with one
    of three planted faults."""
    rng = random.Random(seed)
    P, g = passages(), A.by_fact(passages())
    cur = {p["pid"]: p["text"] for p in P}
    fs = rng.sample([f for f in facts() if f["truth"] is not None],
                    100)
    res = []
    for j, f in enumerate(fs):
        ctx = sorted(g[f["fid"]], key=lambda p: p["pid"])[:6]
        win = A.resolve(g[f["fid"]])["pid"]
        if win not in [p["pid"] for p in ctx]:
            ctx = [p for p in g[f["fid"]] if p["pid"] == win] + ctx[:5]
        tag = [p["pid"] for p in ctx].index(win) + 1
        kind = ["sound"] * 4 + ["outside", "changed", "misquote"] * 2
        k = kind[j % 10]
        now, val = dict(cur), f["truth"]
        if k == "outside":
            tag = len(ctx) + rng.randint(1, 3)
        elif k == "changed":
            now[win] = cur[win] + " (corrected after review)"
        elif k == "misquote":
            val = f["truth"] + 1
        res.append((k, [(val, tag)], ctx, now))
    return res


def s8():
    rule("8. the answer check")
    rs = answers()
    kinds = Counter(k for k, *_ in rs)
    print("planted: " + ", ".join(f"{k} {v}" for k, v in
                                  sorted(kinds.items())))
    range_only = full = alarms = 0
    for k, ans, ctx, now in rs:
        tags = [t for _, t in ans]
        r1 = R.check_citations(tags, ctx)
        r2 = A.verify_answer(ans, ctx, now)
        if k == "sound":
            alarms += bool(r2)
        else:
            range_only += bool(r1)
            full += bool(r2)
    bad = len(rs) - kinds["sound"]
    print(f"faulty answers {bad}; caught by the range check of "
          f"Chapter 26: {range_only}")
    print(f"caught by the full check: {full}; false alarms on the "
          f"{kinds['sound']} sound answers: {alarms}")
    out("The full check adds two tests to the range check: the "
        "passage must still read as it did when the assistant "
        "read it, and the value stated must occur in it.")


def s9():
    rule("9. the manifest of what was left out")
    reasons = []
    g = A.by_fact(passages())
    for f in facts():
        ps = g[f["fid"]]
        r = A.resolve(ps)
        win = r["pid"] if r["status"] == "ok" else None
        wp = next((p for p in ps if p["pid"] == win), None)
        for p in ps:
            if p["pid"] == win:
                reasons.append("kept")
                continue
            ok, why = A.freshness_check(p)
            if not ok:
                reasons.append(why)
            elif wp is None:
                reasons.append("conflict")
            elif p["tier"] > wp["tier"]:
                reasons.append("lower tier")
            else:
                reasons.append("earlier date")
    m = A.withheld_manifest(reasons)
    total = sum(m.values())
    print(f"{'reason':<16}{'passages':>9}{'share':>8}")
    for k, v in m.items():
        print(f"{k:<16}{v:>9}{v / total:>8.3f}")
    print(f"{'all':<16}{total:>9}")
    out("Each fact has one winner or none; every other passage is "
        "listed with the reason it was not used.")


def s10():
    rule("10. one fact in full")
    f = next(x for x in facts() if x["fid"] == "F174")
    ps = A.by_fact(passages())[f["fid"]]
    out(f"{f['carrier']}, {A.question(f)}. Contract {f['d0']}: "
        f"{f['v0']}; amendment effective {f['d1']}: {f['v1']}.")
    print(f"{'passage':<8}{'source':<11}{'tier':>4}{'written':>12}"
          f"{'value':>6}{'age':>5}  freshness")
    for p in sorted(ps, key=lambda p: (p["tier"], p["written"])):
        ok, why = A.freshness_check(p)
        print(f"{p['pid']:<8}{p['source']:<11}{p['tier']:>4}"
              f"{str(p['written']):>12}{p['value']:>6}"
              f"{A.age(p):>5}  {why}")
    bm = A.rank_scores(ps, A.question(f))
    print(f"newest passage says {A.pick(ps, 'newest')}; most common "
          f"value {A.pick(ps, 'majority')}; highest-ranked "
          f"{A.pick(ps, 'rank', bm)}")
    r = A.resolve(ps)
    print(f"authority: {r['value']} from {r['pid']} ({r['status']})")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
