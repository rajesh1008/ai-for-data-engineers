"""Chapter 18 lab: unstructured quality, versions and provenance.

Run: python -m westbrook_kit.ch18
Sections: 1 what a scrub changes; 2 the quality of text as a thing;
3 the month as a provenance graph; 4 which version an answer read;
5 which policy drew the boxes; 6 a reader upgrade; 7 what an erasure
must reach; 8 what it costs. No model is called. Pages, words, values,
redactions and leak verdicts are the kit's; the timeline, the two
policies, the answer log and the constructed drifts are invented.
"""
import random
import statistics
import textwrap
from collections import Counter

from . import ch15 as C15
from . import ch17 as L
from . import pagecorpus as P
from . import provlab as G
from . import textquality as Q
from . import versions as V

MONTH_DOCS = 120_000           # Chapter 1 (assumed)
WEEK = 158                     # arrivals a week in the lab (assumed)
_C = {}


def say(s=""):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_long_words=False) if len(s) > 72 else s)


def weeks():
    if "w" not in _C:
        arr = P.make_arrivals(C15.corpus())
        _C["w"] = [[f for f, _ in arr[i * WEEK:(i + 1) * WEEK]]
                   for i in range(4)]
    return _C["w"]


def lex():
    if "lex" not in _C:
        ref = [p for w in weeks()[:2] for f in w for p in f.pages]
        _C["lex"] = Q.lexicon(ref)
    return _C["lex"]


def scores(files):
    out = []
    for f in files:
        for p in f.pages:
            if p.kind != "born_digital":
                s = Q.readability(p, lex())
                if s is not None:
                    out.append(s)
    return out


def week_row(files, prior, ref):
    sc = scores(files)
    whole, docs = Q.completeness(files)
    ex, near = Q.repeats(files, prior)
    blank = sum(1 for f in files for p in f.pages
                if p.kind != "born_digital" and
                Q.readability(p, lex()) is None)
    return dict(files=len(files), read=len(sc),
                mean=statistics.mean(sc),
                low=sum(s < 0.85 for s in sc) / len(sc),
                psi=Q.psi(ref, sc), whole=whole, docs=docs,
                exact=ex, near=near, blank=blank)


def null_psi(reps=200, seed=182):
    """PSI of weeks drawn at random from the four real weeks against
    the reference: what a week with no change looks like."""
    pool = [f for w in weeks() for f in w]
    ref = scores([f for w in weeks()[:2] for f in w])
    r = random.Random(seed)
    vals = sorted(Q.psi(ref, scores(r.sample(pool, WEEK)))
                  for _ in range(reps))
    return vals[int(0.95 * reps)], vals[-1]


def err_rate(files):
    """The stand-in's own misread probability: the answer key's view
    of scan quality, which a real pipeline does not have."""
    return statistics.mean(P.page_error_rate(p) for f in files
                           for p in f.pages if p.kind != "born_digital")


def drift_weeks():
    w4 = weeks()[3]
    scan = [Q.degrade(f) if f.channel in ("scanner", "fax") else f
            for f in w4]
    trunc = [Q.truncate(f) if f.channel in ("portal", "email") else f
             for f in w4]
    r = random.Random(183)
    again = []
    for f in w4:
        again.append(f)
        if r.random() < 0.25:
            again.append(f if r.random() < 0.5 else
                         P.rescan(f, r.randint(1, 5)))
    return [("scanner replaced", scan), ("portal sends page 1", trunc),
            ("resends, 25%", again)]


def main():
    pds = L.pds()
    st, pages, answers = G.build()

    say("== 1. What a scrub changes")
    rem = kept = same = 0
    for d, pg in pages.items():
        pd = pg["pd"]
        a = G.text_of(L.words(pd))
        b = " ".join(w.text for i, w in enumerate(L.words(pd))
                     if i in pg["red"].visible)
        dd = V.word_diff(a, b)
        rem += dd.get("removed", 0) + dd.get("replaced", 0)
        kept += dd.get("kept", 0)
        same += a == b
    layers = sum(pd.page.kind != "image_only" for pd in pds)
    say(f"pages {len(pds)}; words kept {kept}, removed {rem}; "
        f"pages unchanged by the scrub {same}")
    say(f"text layers removed by raster: {layers}; properties blanked: "
        f"{sum(bool(pd.meta.get('Author')) for pd in pds)} files")
    one = next(iter(pages.values()))
    say(f"one page, three ids: {one['arrived']} {one['read']}")
    say(f"    {one['scrubbed']}")

    say("== 2. The quality of the text as a thing")
    ref = scores([f for w in weeks()[:2] for f in w])
    say(f"lexicon from weeks 1-2: {len(lex())} words; "
        f"reference pages read {len(ref)}")
    say(f"{'week':<21}{'files':>6}{'read':>6}{'mean':>6}{'<0.85':>7}"
        f"{'PSI':>7}{'whole':>9}{'rep':>6}")
    rows = []
    for i, w in enumerate(weeks()):
        prior = [f for x in weeks()[:i] for f in x]
        rows.append((f"week {i + 1}", week_row(w, prior, ref)))
    prior = [f for x in weeks()[:3] for f in x]
    for name, files in drift_weeks():
        rows.append((name, week_row(files, prior, ref)))
    for name, r in rows:
        say(f"{name:<21}{r['files']:>6}{r['read']:>6}{r['mean']:>6.3f}"
            f"{r['low']:>7.1%}{r['psi']:>7.3f}"
            f"{r['whole']:>5}/{r['docs']:<3}{r['exact']:>3}+{r['near']}")
    p95, pmax = null_psi()
    say(f"PSI of 200 random weeks with no change: 95th percentile "
        f"{p95:.3f}, largest {pmax:.3f}")
    say("modelled misread rate by week (answer key): " + ", ".join(
        f"{err_rate(w):.1%}" for w in weeks()))
    bl = sum(1 for w in weeks() for f in w for p in f.pages
             if p.kind != "born_digital" and
             Q.readability(p, lex()) is None)
    say(f"scanned pages too short to score (blank or nearly): {bl}")

    say("== 3. The month as a provenance graph")
    kinds = st.by_kind(st.ent)
    say("entities: " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
    nrel = sum(len(v) for v in st.src.values())
    say(f"activities {len(st.act)}, derivation links {nrel}")
    dup = sum(1 for pg in pages.values()
              if pg["chunks"][0] == pg["chunks"][1])
    say(f"pages whose chunk kept its id through the scrub: {dup}")

    say("== 4. Which version did an answer read?")
    doc_only, by_ver, before, after_p = G.version_question(answers,
                                                           pages)
    say(f"answers {len(answers)}: before the page's scrub {before}, "
        f"after {len(answers) - before}")
    say(f"doc-id log: answers that may have quoted personal data "
        f"{doc_only}")
    say(f"version log: answers that did {by_ver} (after the scrub "
        f"{after_p})")

    say("== 5. Which policy drew the boxes?")
    pq = G.policy_question(st, pages)
    for pol in ("A", "B"):
        say(f"policy {pol} ({V.policy_hash(getattr(G, 'POLICY_' + pol))})"
            f": {pq[(pol, 'pages')]} pages, {pq[(pol, 'leak')]} leak")
    b0, b1 = G.rescrub_A(pages)
    say(f"re-scrub policy A's pages under B: leaking {b0} -> {b1}")
    say(f"pages to re-scrub found by provenance {pq[('A', 'pages')]}; "
        f"without it {len(pages)}")

    say("== 6. A reader upgrade (standin-v1 -> standin-v2)")
    pch, vtot, vch, hit = G.changed_values()
    ocr = sum(pd.page.kind != "born_digital" for pd in pds)
    say(f"pages read by OCR {ocr}; read differently {pch}")
    say(f"OCR-read values {vtot}; words under the value's box changed "
        f"{vch} ({vch / vtot:.1%})")
    say(f"answers descending from a page read differently: {hit} of "
        f"{len(answers)}")
    v = next(v for pg in pages.values() for n, f, v in pg["values"]
             if n == "shipment" and pg["pd"].page.kind == "image_only")
    a = next(a for a in answers if a["after"] and a["pol"] == "B")
    for x in (v, a["eid"]):
        say(f"explain {x}:")
        for e, code, conf, src in st.explain(x):
            say(f"  {e:<26} {code:<18} {conf or '-'}")

    say("== 7. What an erasure must reach")
    pid = 98
    hit_docs, walk, search, _ = G.erasure_reach(pid)
    hold = {e for e in walk if G.holds(st, pages, e, pid)}
    say(f"subject {pid}: printed on {len(hit_docs)} pages")
    say("graph walk, descendants: " + ", ".join(
        f"{k} {n}" for k, n in sorted(st.by_kind(walk).items())))
    say("of which still hold the person's data: " + ", ".join(
        f"{k} {n}" for k, n in sorted(st.by_kind(hold).items())))
    say(f"text search finds {len(search)} of the {len(hold)}; the walk "
        f"finds {len(hold & walk)}")
    say(f"missed by the search: " + ", ".join(
        f"{k} {n}" for k, n in sorted(st.by_kind(hold - search)
                                      .items())))
    say(f"to rebuild or review: {len(walk)}; to wait for, copies "
        f"outside the graph: backups (Chapter 17)")

    say("== 8. What it costs")
    n, b = st.size()
    say(f"records {n}, bytes {b:,} as JSON lines")
    say(f"per page {n / len(pds):.1f} records, {b / len(pds):,.0f} bytes")
    say(f"a month of {MONTH_DOCS:,} documents: about "
        f"{b / len(pds) * MONTH_DOCS / 1e6:,.0f} MB")


if __name__ == "__main__":
    main()
