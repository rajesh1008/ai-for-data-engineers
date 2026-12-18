"""Chapter 17 lab: scrubbing with measurement.

Run: python -m westbrook_kit.ch17
Sections: 1 the fixture; 2 four detectors on the same words; 3 where
the misses come from; 4 redaction as a step that fails; 5 testing the
claim "scrubbed"; 6 linkage and tokens; 7 rights as procedure;
8 what it costs. No model is called. Every person, number and address
is invented; the lm stand-in reads the answer key and misses at an
assumed rate. The patterns, the list, the tagger, the redaction
geometry, the leak test and the arithmetic are real code.
"""
import datetime as dt
import random
import textwrap
from collections import Counter

from . import ch16 as C16
from . import detect as D
from . import pagecorpus as P
from . import personal as PE
from . import redact as R
from . import rights as RT
from . import validation as V

MONTH_DOCS = 120_000           # Chapter 1 (assumed)
COST = {"patterns": 0.0, "list": 0.0, "tagger": 0.05, "lm": 2.00}
# assumed dollars per 1,000 pages; the numbers say nothing about any
# vendor, they make the comparison one a reader can redo with theirs
TODAY = dt.date(2026, 11, 29)

_C = {}


def say(s=""):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_long_words=False) if len(s) > 72 else s)


def pds():
    if "p" not in _C:
        _C["p"] = PE.corpus(C16.docs())
        _C["w"] = {id(x): PE.ocr_words(x) for x in _C["p"]}
    return _C["p"]


def words(pd):
    pds()
    return _C["w"][id(pd)]


def names():
    if "n" not in _C:
        _C["n"] = D.known_names()
    return _C["n"]


def idents(pd):
    out = {}
    for i, lab in enumerate(pd.labels):
        if lab:
            out.setdefault(lab[1], [lab[0], []])[1].append(i)
    return out


# --- the detectors, each as pd -> {word index: type} ----------------

def _g(fn):
    return lambda pd: fn(PE.line_groups(pd, words(pd)))


DETECTORS = {
    "patterns, strict": _g(lambda L: D.patterns(L, True, False)),
    "patterns, no check digit": _g(lambda L: D.patterns(L, False,
                                                       False)),
    "patterns, OCR-tolerant": _g(lambda L: D.patterns(L, True, True)),
    "list, exact": _g(lambda L: D.listed(L, names())),
    "list, near match": _g(lambda L: D.listed(L, names(), True)),
    "tagger": _g(D.tagger),
    "lm stand-in": lambda pd: D.lm_standin(pd, words(pd)),
}


def stack(pd):
    L = PE.line_groups(pd, words(pd))
    return D.union(D.patterns(L, True, True),
                   D.listed(L, names(), True), D.tagger(L))


def stack_lm(pd, corr=0.0):
    """The stack, then the language-model pass on what the stack
    did not flag. With corr > 0 the pass shares the stack's blind
    spots: for that share of identifiers the stack missed, the pass
    misses too (the independence of Chapter 16's second reader,
    asked of this layer)."""
    s = stack(pd)
    lm = D.lm_standin(pd, words(pd))
    if corr:
        r = random.Random(f"{pd.page.file_id}|{pd.page.page_no}|corr")
        for k, (typ, ix) in sorted(idents(pd).items()):
            if not all(i in s for i in ix) and r.random() < corr:
                for i in ix:
                    lm.pop(i, None)
    return D.union(s, lm)


DETECTORS["stack of three"] = stack
DETECTORS["stack + lm, independent"] = stack_lm
DETECTORS["stack + lm, 60% shared"] = \
    lambda pd: stack_lm(pd, 0.6)


def evaluate(fn, docs=None):
    """Identifier-level and word-level scores of one detector. An
    identifier is removed only when every one of its words is."""
    docs = docs or pds()
    got, tot = Counter(), Counter()
    tp = fp = leaking = 0
    for pd in docs:
        fl = fn(pd)
        leak = False
        for i in fl:
            if pd.labels[i]:
                tp += 1
            else:
                fp += 1
        for k, (typ, ix) in idents(pd).items():
            tot[typ] += 1
            if all(i in fl for i in ix):
                got[typ] += 1
            else:
                leak = True
        leaking += leak
    n, c = sum(tot.values()), sum(got.values())
    return dict(n=n, caught=c, recall=c / n, precision=tp / (tp + fp),
                fp=fp, leaking=leaking, docs=len(docs),
                by={t: (got[t], tot[t]) for t in tot})


def unflagged(fn):
    """[(pd, type, ident id)] for every identifier left in view."""
    out = []
    for pd in pds():
        fl = fn(pd)
        for k, (typ, ix) in idents(pd).items():
            if not all(i in fl for i in ix):
                out.append((pd, typ, k, ix))
    return out


def cause_table(fn=stack):
    """Why an identifier was missed: the OCR changed one of its words,
    or the page was clean and the detector had no rule for it."""
    c = Counter()
    for pd, typ, k, ix in unflagged(fn):
        truth = [w.text for w in P.truth_words(pd.page)]
        ocr = any(words(pd)[i].text != truth[i] for i in ix)
        c[(typ, "misread" if ocr else "clean")] += 1
    return c


def by_kind(fn=stack):
    got, tot = Counter(), Counter()
    for pd in pds():
        fl = fn(pd)
        for k, (typ, ix) in idents(pd).items():
            tot[pd.page.kind] += 1
            got[pd.page.kind] += all(i in fl for i in ix)
    return {k: (got[k], tot[k]) for k in tot}


# --- redaction -------------------------------------------------------

def redact_all(fn, mode, pad=2.0, strip=True):
    out = []
    for pd in pds():
        red = R.redact(pd, words(pd), fn(pd), mode, pad, strip)
        out.append((pd, red))
    return out


def leak_summary(fn, mode, pad=2.0, strip=True):
    docs = ch = ids = alarm = blind = 0
    chan = Counter()
    for pd, red in redact_all(fn, mode, pad, strip):
        tl = R.true_leaks(red)
        a = R.rescan(red, words(pd), names())
        docs += bool(tl)
        alarm += a
        blind += bool(tl) and not a
        ids += len(tl)
        for v in tl.values():
            for c in v:
                chan[c] += 1
    return dict(docs=docs, alarm=alarm, blind=blind, ids=ids,
                chan=dict(chan))


def drift_causes(fn=stack, pad=2.0):
    """Of the identifiers still readable in the picture: how many were
    never flagged, how many were flagged and then covered badly."""
    never = drifted = 0
    for pd, red in redact_all(fn, "raster", pad):
        for k, (typ, ix) in idents(pd).items():
            vis = [i for i in ix if i in red.visible]
            if not vis:
                continue
            if any(i not in red.flagged for i in vis):
                never += 1
            else:
                drifted += 1
    return never, drifted


def width_study():
    """What the gap left by an excised name says about the name,
    to a reader who has a short list of candidates."""
    rows = []
    for label, cands in (
            ("signers on the dock list (5)",
             ["M. Tremblay", "R. Okafor", "S. Haldane", "L. Voss",
              "T. Marek"]),
            ("Westbrook staff (12)", list(PE.STAFF)),
            ("customer contacts (120)", [p.name for p in PE.PEOPLE])):
        w = [R.glyph_width(c) for c in cands]
        alone = sum(1 for x in w if sum(abs(x - y) < 1.0
                                        for y in w) == 1)
        sizes = sorted(sum(abs(x - y) < 1.0 for y in w) for x in w)
        rows.append((label, len(cands), alone, sizes[len(sizes) // 2]))
    return rows


# --- linkage and tokens ----------------------------------------------

def pod_rows():
    rows = []
    for pd in pds():
        if pd.kind != "proof_of_delivery" or pd.attachment:
            continue
        d = pd.doc
        zips = [w.text for w in P.truth_words(pd.page)
                if len(w.text) == 5 and w.text.isdigit()]
        rows.append(dict(customer=d.truth.get("customer", ""),
                         date=d.true_date,
                         pieces=d.truth.get("pieces", ""),
                         zip=zips[-1] if zips else ""))
    return rows


HELD_LABELS = ["Order id", "Ticket", "Account", "Your ref", "Quote no"]


def heldout_references(n=200, seed=174):
    """Chapter 1's held-out test again: phone-shaped references under
    labels the context rule has never seen. Counts references each
    scrubber destroys (every one is a reference, none is personal)."""
    from . import scrub as S
    r = random.Random(seed)
    lines = []
    for i in range(n):
        lab = HELD_LABELS[i % len(HELD_LABELS)]
        lines.append(f"{lab}: {r.choice(PE.AREA)}-555-"
                     f"{r.randint(0, 9999):04d}")
    naive = sum(1 for t in lines if S.naive_scrub(t)[1])
    ctx = sum(1 for t in lines if S.context_scrub(t)[1])
    pat = sum(1 for t in lines
              if D.patterns([(0, [P.Word(x, (0, 0, 1, 1))
                                  for x in t.split(" ")])]))
    return n, naive, ctx, pat


def printed(pd):
    """People whose identifiers are really printed on the page."""
    return {v for v in pd.owner.values() if v is not None}


def join_study():
    """Contacts on two or more pages: does the key agree on every
    page? Raw string against normalised keyed token."""
    seen = {}
    for pd in pds():
        for k, (typ, ix) in idents(pd).items():
            who = pd.owner.get(k)
            if typ == "phone" and who is not None:
                txt = " ".join(words(pd)[i].text for i in ix)
                seen.setdefault(who, []).append(txt)
    multi = {w: v for w, v in seen.items() if len(v) > 1}
    raw = sum(len(set(v)) == 1 for v in multi.values())
    tok = sum(len({RT.token(t) for t in v}) == 1
              for v in multi.values())
    return len(multi), raw, tok


def main():
    P_ = pds()
    n_docs = len(C16.docs())
    say("== 1. The fixture")
    kinds = Counter(p.page.kind for p in P_)
    tot = Counter(t for p in P_ for t in
                  (v[0] for v in idents(p).values()))
    n_ids = sum(tot.values())
    say(f"documents {n_docs}, pages read {len(P_)} (of which "
        f"{sum(p.attachment for p in P_ if p.kind == 'licence_copy')} "
        f"licence copies)")
    say("pages by kind: " + ", ".join(
        f"{k} {v}" for k, v in sorted(kinds.items())))
    say("planted identifiers: " + ", ".join(
        f"{k} {v}" for k, v in sorted(tot.items())))
    say(f"total {n_ids}, {n_ids / len(P_):.2f} a page")
    truth = {id(p): P.truth_words(p.page) for p in P_}
    mis = sum(1 for p in P_ for k, (t, ix) in idents(p).items()
              if any(words(p)[i].text != truth[id(p)][i].text
                     for i in ix))
    say(f"identifiers with a word the OCR changed: {mis} "
        f"({mis / n_ids:.1%})")
    dec = Counter()
    for p in P_:
        for l in p.page.lines:
            if any(o in l.text for o in PE.DECOY_ORGS):
                dec["business-address lines"] += 1
            if l.text.startswith("Customer reference:"):
                dec["phone-shaped references"] += 1
            if l.text.startswith("Booking:"):
                dec["licence-shaped bookings"] += 1
            if l.text.startswith("Ref ") and l.text.split()[1][:2] \
                    .isdigit():
                dec["tax-shaped references"] += 1
    say("decoys that are not personal data:")
    for k, v in sorted(dec.items()):
        say(f"  {k:<26}{v:>5}")

    say("== 2. Four ways to find it, on the same words")
    say(f"{'detector':<27}{'recall':>7}{'removed':>12}{'precis.':>9}"
        f"{'pages leak':>11}")
    res = {}
    for name, fn in DETECTORS.items():
        r = evaluate(fn)
        res[name] = r
        say(f"{name:<27}{r['recall']:>7.1%}"
            f"{r['caught']:>6}/{r['n']:<5}{r['precision']:>9.1%}"
            f"{r['leaking']:>11}")
    say("recall by type, identifiers removed over planted:")
    ty = sorted(tot)
    short = dict(address="addr", licence="licnc")
    say(f"{'':<18}" + "".join(f"{short.get(t, t):>7}" for t in ty))
    for name in ("patterns, strict", "list, near match", "tagger",
                 "lm stand-in", "stack of three"):
        b = res[name]["by"]
        say(f"{name:<18}" + "".join(
            f"{b[t][0] / b[t][1]:>7.0%}" for t in ty))
    say("false alarms, words flagged that are not personal:")
    for k in ("patterns, strict", "patterns, no check digit",
              "tagger", "lm stand-in"):
        say(f"  {k:<26}{res[k]['fp']:>5}")
    n_h, naive, ctx, pat = heldout_references()
    say(f"held-out references, {n_h} under five unseen labels, "
        "destroyed:")
    say(f"  Chapter 1 naive {naive}, context {ctx}, patterns {pat}")
    hm = _g(lambda L: D.patterns(L, True, True, True))
    r = evaluate(hm)
    say(f"address only with an Apt cue: precision {r['precision']:.1%},"
        f" addresses {r['by']['address'][0]}/{r['by']['address'][1]}")

    say("== 3. Where the misses come from")
    ct = cause_table()
    say("stack of three, identifiers left in view:")
    for (t, c), n in sorted(ct.items()):
        say(f"  {t:<8} {c:<8} {n}")
    say("recall by page kind, removed over planted:")
    for k, (a, b) in sorted(by_kind().items()):
        say(f"  {k:<16} {a:>5}/{b:<5} {a / b:.1%}")
    rs = res["stack of three"]
    k_avg = n_ids / len(P_)
    say(f"recall^k with k {k_avg:.2f} predicts "
        f"{1 - rs['recall'] ** k_avg:.1%} of pages leaking;")
    say(f"measured {rs['leaking'] / len(P_):.1%}")

    say("== 4. Redaction is a step that can fail")
    say(f"{'mode':<9}{'pad':>5}{'pages':>8}{'items':>7}"
        f"{'layer':>8}{'picture':>9}")
    for mode, pad in (("overlay", 2.0), ("excise", 2.0),
                      ("raster", 2.0), ("raster", 5.0)):
        s = leak_summary(stack, mode, pad)
        say(f"{mode:<9}{pad:>5}{s['docs']:>8}{s['ids']:>7}"
            f"{s['chan'].get('text layer', 0):>8}"
            f"{s['chan'].get('picture', 0):>9}")
    nv, dr = drift_causes(stack, 2.0)
    nv5, dr5 = drift_causes(stack, 5.0)
    say("readable in the picture, never flagged / flagged but missed:")
    say(f"  pad 2: {nv} / {dr}")
    say(f"  pad 5: {nv5} / {dr5}")
    keep = leak_summary(stack, "raster", 2.0, strip=False)
    base = leak_summary(stack, "raster", 2.0)
    say("properties left in place add "
        f"{keep['ids'] - base['ids']} items")
    say("gap width of an excised name, candidates alone / list size:")
    for label, n, alone, med in width_study():
        say(f"  {label:<30} {alone:>3} of {n:<3} median set {med}")

    say("== 5. Testing the claim that a document is scrubbed")
    say("re-scan of the output against the answer key:")
    say(f"{'mode':<9}{'pages leaking':>14}{'alarm':>7}{'silent':>8}")
    for mode, pad in (("overlay", 2.0), ("excise", 2.0),
                      ("raster", 2.0)):
        s = leak_summary(stack, mode, pad)
        say(f"{mode:<9}{s['docs']:>14}{s['alarm']:>7}{s['blind']:>8}")
    final = leak_summary(stack_lm, "raster", 5.0)
    say(f"final policy: stack + lm, raster, pad 5: {final['docs']} of "
        f"{len(P_)} leak")
    say(f"re-scan silent on {final['blind']} of them")
    leaking = {id(pd) for pd, red in redact_all(stack_lm, "raster",
                                                5.0)
               if R.true_leaks(red)}
    rnd = random.Random(173)
    for n in (100, 300, 1000):
        smp = rnd.sample(P_, n)
        bad = sum(1 for pd in smp if id(pd) in leaking)
        ub = V.upper_bound(bad, n)
        say(f"audit of {n:>4} pages: {bad} leaking, bound {ub:.2%}")
    say(f"a clean sample bounds: n 100 {V.upper_bound(0, 100):.2%}, "
        f"n 300 {V.upper_bound(0, 300):.2%}, "
        f"n 1000 {V.upper_bound(0, 1000):.2%}")
    n05 = next(n for n in range(1, 2000)
               if V.upper_bound(0, n) <= .005)
    say(f"clean pages needed for a 0.5% bound: {n05}")

    say("== 6. Linkage, pseudonyms and join keys")
    rows = pod_rows()
    say(f"{len(rows)} proofs of delivery; share unique on:")
    for keys in (("customer", "date"), ("customer", "date", "pieces"),
                 ("customer", "date", "pieces", "zip")):
        u, k = RT.unique_share(rows, keys)
        say(f"  {'+'.join(keys):<30} {u:>6.1%}  k {k}")
    g = [RT.generalise(r) for r in rows]
    for keys in (("customer", "date", "pieces"),
                 ("customer", "date", "pieces", "zip")):
        u, k = RT.unique_share(g, keys)
        kept = RT.suppress_small(g, keys, 3)
        say(f"  week, band, zip3: {'+'.join(keys[2:]):<12} "
            f"{u:>6.1%}  k {k}; keep {len(kept)} of {len(g)} at k 3")
    phones = sorted({p.phone for p in PE.PEOPLE})
    plain = {RT.plain_hash(p): p for p in phones}
    rev = RT.reverse_hashes(plain)
    say(f"unkeyed hashes of {len(phones)} phones: {len(rev)} reversed "
        f"by {len(RT.phone_space())} guesses")
    keyed = {RT.token(p): p for p in phones}
    say(f"keyed tokens of the same: {len(RT.reverse_hashes(keyed))} "
        f"reversed without the key")
    n_multi, raw, tok = join_study()
    say(f"contacts with a phone on two or more pages: {n_multi}")
    say(f"one key on every page: raw string {raw}, keyed token {tok}")

    say("== 7. Rights as procedure")
    for received in (dt.date(2026, 1, 31), dt.date(2026, 11, 27)):
        say(f"received {received}: GDPR {RT.due_date(received, 'gdpr')}"
            f" ({RT.due_date(received, 'gdpr', True)} extended)")
        say(f"  CCPA {RT.due_date(received, 'ccpa')} "
            f"({RT.due_date(received, 'ccpa', True)} extended)")
    texts = {pd.page.doc_id: " ".join(w.text for w in words(pd))
             for pd in P_}
    st = RT.Stores(texts, TODAY)
    cnt = Counter(p for pd in P_ for p in printed(pd))
    pid, n = cnt.most_common(1)[0]
    per = PE.PEOPLE[pid]
    found = {k for s, k in st.hits(per) if s == "pages"}
    say(f"subject {pid}: printed on {n} pages, found on {len(found)}")
    sub = list(cnt)[:60]
    t_pages = sum(cnt[x] for x in sub)
    ex = sum(len({k for s, k in st.hits(PE.PEOPLE[x], False)
                  if s == "pages"}) for x in sub)
    nr = sum(len({k for s, k in st.hits(PE.PEOPLE[x], True)
                  if s == "pages"}) for x in sub)
    say(f"60 subjects, {t_pages} pages: found exact {ex}, near {nr}")
    recs, _ = st.erase(per, True, hard_index=False)
    say(f"soft delete: {recs} records removed, "
        f"{len(st.hits(per))} still hold the text")
    st2 = RT.Stores(texts, TODAY)
    _, last = st2.erase(per, True, hard_index=True)
    say(f"hard delete: {len(st2.hits(per))} hold the text; backups "
        f"hold {sum(st2.backup_hits(per).values())} until {last}")
    back = sum(st2.reingest(per, pd.page.doc_id,
                            texts[pd.page.doc_id])
               for pd in P_ if pid in printed(pd))
    say(f"resent copies of the {n} pages: {back} re-entered")
    recs = [(f"a{i}", kind, TODAY - dt.timedelta(days=age))
            for i, (kind, age) in enumerate(
                [("licence_copy", 12), ("licence_copy", 41),
                 ("pod_image", 300), ("pod_image", 400),
                 ("logs", 45), ("review_queue", 91), ("backup", 36)])]
    say("retention sweep, past their period:")
    for _, k, a in RT.sweep(recs, TODAY):
        say(f"  {k:<13} {a} days (limit {RT.RETENTION[k]})")

    say("== 8. What it costs")
    say(f"{'design':<27}{'pages':>7}{'a month':>9}{'$ a month':>11}")
    for name, price in (("patterns, strict", 0.0), ("tagger", 0.05),
                        ("lm stand-in", 2.0), ("stack of three", 0.05),
                        ("stack + lm, independent", 2.05)):
        r = res[name]
        share = r["leaking"] / len(P_)
        say(f"{name:<27}{share:>7.1%}{MONTH_DOCS * share:>9,.0f}"
            f"{price * MONTH_DOCS / 1000:>11,.0f}")
    say("false alarm words per 100 pages, stack: "
        f"{100 * rs['fp'] / len(P_):.0f}; with lm: "
        f"{100 * res['stack + lm, independent']['fp'] / len(P_):.0f}")


if __name__ == "__main__":
    main()
