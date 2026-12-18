"""Chapter 18: the lab month as a provenance graph.

Builds, for Chapter 17's 1,100 pages, the versions a page goes through
(arrived, read, scrubbed), the values Chapter 16 extracted, the index
chunks, a summary table and an assistant's answers, with dates, and
records each step in a `ProvStore`. The timeline, the two scrub
policies and the answer log are invented; the pages, words, values,
redactions and leak verdicts are the kit's own, computed.
"""
import datetime as dt
import random
from collections import Counter

from . import ch17 as L
from . import intake as I
from . import pagecorpus as P
from . import personal as PE
from . import redact as R
from . import rights as RT
from . import versions as V

START = dt.date(2026, 11, 2)          # first page read (assumed)
SCRUB_A = dt.date(2026, 12, 1)        # emergency scrub begins
SCRUB_B = dt.date(2026, 12, 7)        # final policy, after the gate
N_ANSWERS = 400
POLICY_A = dict(detectors=["patterns", "list", "tagger"],
                mode="raster", pad=2.0, seen=R.SEEN, meta="blank")
POLICY_B = dict(detectors=["patterns", "list", "tagger", "lm"],
                mode="raster", pad=5.0, seen=R.SEEN, meta="blank")
READER = {"standin-v1": "reader@standin-v1",
          "standin-v2": "reader@standin-v2"}

_C = {}


def arrived_text(pd):
    t = " ".join(w.text for w in P.truth_words(pd.page))
    m = "|".join(f"{k}={v}" for k, v in sorted(pd.meta.items()))
    return f"{pd.page.file_id}|{pd.page.page_no}|{t}|{m}"


def read_words(pd, engine="standin-v1"):
    if engine == "standin-v1":
        return L.words(pd)
    return P.ocr_page(pd.page, engine).words


def text_of(ws):
    return " ".join(w.text for w in ws)


def plan():
    """Dates: when each page arrived and under which policy and on
    which day it was scrubbed. The first 550 pages are scrubbed in
    the emergency (policy A), the rest after the gate (policy B)."""
    pds = L.pds()
    out = []
    for i, pd in enumerate(pds):
        arr = START + dt.timedelta(days=i * 26 // len(pds))
        if i < 550:
            pol, day = "A", SCRUB_A + dt.timedelta(days=i * 3 // 550)
        else:
            pol, day = "B", SCRUB_B + dt.timedelta(
                days=(i - 550) * 2 // 550)
        out.append((pd, arr, pol, day))
    return out


def scrub(pd, pol):
    fl = L.stack(pd) if pol == "A" else L.stack_lm(pd)
    pad = POLICY_A["pad"] if pol == "A" else POLICY_B["pad"]
    return R.redact(pd, L.words(pd), fl, "raster", pad, True)


def build(engine="standin-v1"):
    """The month as a graph. Returns the store and an index of what
    was made for each page."""
    key = ("g", engine)
    if key in _C:
        return _C[key]
    st = V.ProvStore()
    pages = {}
    hA, hB = V.policy_hash(POLICY_A), V.policy_hash(POLICY_B)
    rows = {}
    for pd, arr, pol, day in plan():
        doc = pd.page.doc_id
        a0 = st.entity("arrived", arrived_text(pd), doc,
                       file=pd.page.file_id, page=pd.page.page_no)
        rx = st.activity("read", READER[engine], V.policy_hash(
            dict(engine=engine, floor=0.45)), arr.isoformat())
        ws = read_words(pd, engine)
        r1 = st.entity("read", text_of(ws), doc)
        st.record(rx, [a0], [r1])
        vals = []
        for name, f in sorted(pd.doc.fields.items()):
            if pd.attachment and pd.kind == "licence_copy":
                break
            v = st.entity("value", f"{doc}|{name}|{f.value}", doc,
                          key=V.KEY, field=name)
            ex = st.activity("extract", "extract@x16", V.policy_hash(
                dict(spec="x16", conf_min=0.90)), arr.isoformat())
            st.record(ex, [r1], [v])
            vals.append((name, f, v))
        ix = st.activity("index", "index@v1", "", arr.isoformat())
        c1 = st.entity("chunk", f"c|{doc}|" + text_of(ws), doc)
        st.record(ix, [r1], [c1])
        red = scrub(pd, pol)
        vis = [w.text for i, w in enumerate(L.words(pd))
               if i in red.visible]
        sx = st.activity("scrub", "scrub@k17",
                         hA if pol == "A" else hB, day.isoformat())
        s1 = st.entity("scrubbed", f"{doc}|{pol}|" + " ".join(vis), doc)
        st.record(sx, [a0, r1], [s1])
        ix2 = st.activity("index", "index@v1", "", day.isoformat())
        c2 = st.entity("chunk", f"c|{doc}|" + " ".join(vis), doc)
        st.record(ix2, [s1], [c2])
        for name, f, v in vals:
            if name in ("shipment", "customer", "delivery_date",
                        "pieces"):
                rows.setdefault(f"{doc}", []).append(v)
        pages[doc] = dict(pd=pd, arr=arr, pol=pol, day=day, arrived=a0,
                          read=r1, scrubbed=s1, chunks=(c1, c2),
                          values=vals, red=red)
    sm = st.activity("summarise", "summary@v3", "", "2026-12-01")
    for doc, vs in rows.items():
        row = st.entity("summary_row", "row|" + doc, doc)
        st.record(sm, vs, [row])
        pages[doc]["row"] = row
    answers = answer_log(st, pages)
    _C[key] = (st, pages, answers)
    return _C[key]


def _line_words(pd, k):
    j = 0
    for n_, l in enumerate(pd.page.lines):
        n = len([t for t in l.text.split(" ") if t])
        if n_ == k:
            return list(range(j, j + n))
        j += n
    return []


def answer_log(st, pages, n=N_ANSWERS, seed=181):
    """An assistant answers questions over the index from 2 November
    to 10 December; each answer quotes one line of one chunk, the
    chunk the index held for that page on that day."""
    r = random.Random(seed)
    docs = sorted(pages, key=lambda d: pages[d]["arr"])
    out = []
    for k in range(n):
        day = START + dt.timedelta(days=r.randrange(39))
        avail = [d for d in docs if pages[d]["arr"] <= day]
        d = r.choice(avail)
        pg = pages[d]
        after = pg["day"] <= day
        chunk = pg["chunks"][1] if after else pg["chunks"][0]
        line = r.randrange(len(pg["pd"].page.lines))
        ix = _line_words(pg["pd"], line)
        lab = [i for i in ix if pg["pd"].labels[i]]
        seen = [i for i in lab if not after or i in pg["red"].visible]
        ans = st.entity("answer", f"a{k}|{chunk}|{line}", d)
        ax = st.activity("answer", "assistant@2026-11",
                         "", day.isoformat())
        st.record(ax, [chunk], [ans])
        out.append(dict(eid=ans, doc=d, day=day, chunk=chunk,
                        after=after, personal=bool(seen),
                        pol=pg["pol"]))
    return out


def version_question(answers, pages):
    """What a doc-id log can say against what a version log can."""
    doc_only = len(answers)        # every doc had an unscrubbed version
    by_ver = sum(a["personal"] for a in answers)
    before = sum(not a["after"] for a in answers)
    after_pers = sum(a["personal"] and a["after"] for a in answers)
    return doc_only, by_ver, before, after_pers


def policy_question(st, pages):
    """Which pages carry policy A's boxes, and how many of them leak,
    against policy B's pages."""
    hA = V.policy_hash(POLICY_A)
    out = Counter()
    for d, pg in pages.items():
        act = st.act[st.gen[pg["scrubbed"]]]
        pol = "A" if act.config == hA else "B"
        out[(pol, "pages")] += 1
        out[(pol, "leak")] += bool(R.true_leaks(pg["red"]))
    return out


def rescrub_A(pages):
    """Re-scrub policy A's pages under policy B: leaks before, after."""
    before = after = 0
    for d, pg in pages.items():
        if pg["pol"] != "A":
            continue
        before += bool(R.true_leaks(pg["red"]))
        after += bool(R.true_leaks(scrub(pg["pd"], "B")))
    return before, after


def changed_values(engine="standin-v2"):
    """A reader upgrade: which pages read differently, which values
    sit under words that changed, which answers descend from them."""
    st, pages, answers = build()
    pch = vch = vtot = 0
    changed_reads = set()
    for d, pg in pages.items():
        pd = pg["pd"]
        if pd.page.kind == "born_digital":
            continue
        a, b = text_of(L.words(pd)), text_of(read_words(pd, engine))
        if a != b:
            pch += 1
            changed_reads.add(pg["read"])
        for name, f, v in pg["values"]:
            if f.ref.engine == "text-layer" or f.ref.box is None:
                continue
            vtot += 1
            o1 = P.ocr_page(pd.doc.page)
            o2 = P.ocr_page(pd.doc.page, engine)
            w1 = text_of(I.words_in_box(o1, f.ref.box))
            w2 = text_of(I.words_in_box(o2, f.ref.box))
            vch += w1 != w2
    hit = sum(1 for a in answers
              if changed_reads & set(st.ancestors(a["eid"])))
    return pch, vtot, vch, hit


def erasure_reach(pid):
    """Two ways to find what an erasure must reach: a text search of
    the stores (Chapter 17) and a walk down the provenance graph from
    the pages the person is printed on."""
    st, pages, answers = build()
    per = PE.PEOPLE[pid]
    hit_docs = [d for d, pg in pages.items()
                if pid in L.printed(pg["pd"])]
    walk = set()
    for d in hit_docs:
        walk.add(pages[d]["arrived"])
        walk |= set(st.descendants(pages[d]["arrived"]))
    walk = {e for e in walk if st.ent[e].kind != "arrived"}
    texts = {}
    for d, pg in pages.items():
        pd = pg["pd"]
        texts[pg["read"]] = text_of(L.words(pd))
        texts[pg["chunks"][0]] = texts[pg["read"]]
        vis = [w.text for i, w in enumerate(L.words(pd))
               if i in pg["red"].visible]
        texts[pg["scrubbed"]] = " ".join(vis)
        texts[pg["chunks"][1]] = texts[pg["scrubbed"]]
        for name, f, v in pg["values"]:
            texts[v] = f.value
    search = {e for e, t in texts.items() if RT.Stores.has(per, t)}
    return hit_docs, walk, search, st


def holds(st, pages, eid, pid):
    """The answer key: does this entity still carry the person's
    identifiers?"""
    e = st.ent[eid]
    pg = pages[e.doc]
    pd = pg["pd"]
    mine = {i for i, lab in enumerate(pd.labels)
            if lab and pd.owner.get(lab[1]) == pid}
    if e.kind in ("read",) or eid == pg["chunks"][0]:
        return bool(mine)
    if e.kind == "scrubbed" or eid == pg["chunks"][1]:
        return bool(mine & pg["red"].visible)
    if e.kind == "value":
        per = PE.PEOPLE[pid]
        return any(per.last in f.value or per.phone in f.value
                   for n, f, v in pg["values"] if v == eid)
    return False
