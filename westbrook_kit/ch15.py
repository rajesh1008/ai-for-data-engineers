"""Chapter 15 lab: document and multimodal ingestion.

Run: python -m westbrook_kit.ch15
Sections: 1 the pages that arrive; 2 what to trust in a text layer;
3 OCR errors and what a confidence is worth; 4 classification (rules,
a model, a threshold); 5 splitting a stream of pages into documents;
6 page provenance; 7 the intake queue; 8 routing and volume.
No model is called. Every page is synthetic (pagecorpus.py), the OCR
is a stand-in whose error rates are assumptions (README, configs/
ch15.yaml), and the classifier, splitter, provenance check, queue and
router are real code.
"""
from collections import Counter

from . import docclass as D
from . import intake as I
from . import lm
from . import pagecorpus as P

TRAIN = dict(n_files=500, seed=201)
TEST = dict(n_files=600, seed=151)
NEWCUST = dict(n_files=200, seed=301, newcust=True)
MONTH_DOCS, WEEK_DOCS = 120_000, 27_692          # Chapters 1 and 5

_CACHE = {}


def corpus():
    if "c" not in _CACHE:
        _CACHE["c"] = P.make_corpus(**TEST)
    return _CACHE["c"]


def model():
    if "m" not in _CACHE:
        _CACHE["m"] = D.train(P.make_corpus(**TRAIN))
    return _CACHE["m"]


def pages():
    return [p for f in corpus() for p in f.pages]


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def mix():
    """Pages by channel and kind."""
    c = Counter((p.channel, p.kind) for p in pages())
    return c


def layer_study():
    """Scanner text layers against the answer key and the two checks."""
    rows = []
    for p in pages():
        if p.kind != "scan_text_layer":
            continue
        layer = P.text_layer(p)
        truth = [w.text for w in P.truth_words(p)]
        got = [w.text for w in layer.words]
        acc = (sum(a == b for a, b in zip(got, truth)) / len(truth)
               if truth and len(got) == len(truth) else 0.0)
        fresh = P.ocr_page(p)
        facc = sum(a.text == b for a, b in zip(fresh.words, truth)
                   ) / len(truth) if truth else 0.0
        path, _ = I.triage(p)
        rows.append((p, acc, facc, path))
    return rows


def word_accuracy():
    """OCR word accuracy on image pages (upside-down pages turned
    first), by page quality bucket and by what the word is."""
    res = {}
    for p in pages():
        if p.kind == "born_digital":
            continue
        e = P.page_error_rate(p)
        b = "good" if e < 0.04 else "fair" if e < 0.10 else "poor"
        o = P.ocr_page(p, fix_rotation=True)
        for w, t in zip(o.words, P.truth_words(p)):
            dig = any(ch.isdigit() for ch in t.text)
            kind = ("handwritten" if t.style == "hw" else
                    "stamp" if t.style == "stamp" else
                    "printed digits" if dig else "printed words")
            for key in ((b, "all"), (b, kind)):
                a = res.setdefault(key, [0, 0])
                a[0] += w.text == t.text
                a[1] += 1
    return res


def reliability(bins=10):
    """Confidence against correctness for image-page words, apart for
    words with digits."""
    out = {"words": [[0, 0, 0.0] for _ in range(bins)],
           "digits": [[0, 0, 0.0] for _ in range(bins)]}
    for p in pages():
        if p.kind == "born_digital":
            continue
        o = P.ocr_page(p, fix_rotation=True)
        for w, t in zip(o.words, P.truth_words(p)):
            if t.style != "print":
                continue
            k = "digits" if any(ch.isdigit() for ch in t.text) \
                else "words"
            b = min(bins - 1, int(w.conf * bins))
            row = out[k][b]
            row[0] += w.text == t.text
            row[1] += 1
            row[2] += w.conf
    return out


def ece_of(rows):
    n = sum(r[1] for r in rows)
    e = 0.0
    for ok, m, sc in rows:
        if m:
            e += m / n * abs(ok / m - sc / m)
    return e


def classify_all(files, tau=0.90):
    out = []
    for f in files:
        for p in f.pages:
            o, path = I.read_page(p)
            lab, how, c = D.classify(o, model(), tau)
            out.append((p, D.page_label(p), lab, how, c))
    return out


LABELS = P.CLASSES[:-1] + ["blank", "continuation"]


def split_study(files, use_ids):
    tp = fp = fn = exact = n_docs = 0
    for f in files:
        labs, mks, ids = [], [], []
        for p in f.pages:
            o, _ = I.read_page(p)
            lab, _, _ = D.classify(o, model())
            labs.append(lab)
            mks.append(D.page_marker(o))
            ids.append(D.doc_id_of(o))
        got = set(D.split_stream(labs, mks, ids, use_ids))
        want = set(D.true_starts(f))
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        exact += got == want
    return tp, fp, fn, exact, len(files)


def scored_model_path(files):
    """(truth, label, confidence) for pages the rules cannot settle."""
    out = []
    for f in files:
        for p in f.pages:
            o, _ = I.read_page(p)
            lab, _ = D.rule_classify(o)
            if lab:
                continue
            pr = model().proba(D.tokens(o))
            b = max(pr, key=pr.get)
            out.append((D.page_label(p), b, pr[b]))
    return out


def main():
    files = corpus()
    pg = pages()
    docs = sum(1 for p in pg if p.doc_page == 1)
    print("== 1. The pages that arrive")
    print(f"files {len(files)}, documents {docs}, pages {len(pg)}"
          f" ({len(pg) / docs:.2f} a document,"
          f" {len(pg) / len(files):.2f} a file)")
    m = mix()
    print("channel   born-digital  scan+layer  image-only   pages")
    for ch in P.CHANNELS:
        r = [m[(ch, k)] for k in P.KINDS]
        print(f"{ch:<9} {r[0]:>12} {r[1]:>11} {r[2]:>11} {sum(r):>7}")
    tot = [sum(m[(c, k)] for c in P.CHANNELS) for k in P.KINDS]
    print(f"{'all':<9} {tot[0]:>12} {tot[1]:>11} {tot[2]:>11}"
          f" {sum(tot):>7}")
    print(f"pages needing no OCR (the file's own text): {tot[0]} of "
          f"{len(pg)} = {pct(tot[0], len(pg))}")
    mixed = Counter(sum(1 for p in f.pages if p.doc_page == 1)
                    for f in files)
    print("documents per file:", dict(sorted(mixed.items())))

    print("== 2. What to trust in a scanner's text layer")
    rows = layer_study()
    n = len(rows)
    good = [r for r in rows if r[1] >= 0.95]
    print(f"scan+layer pages {n}; layer word-exact >= 95%:"
          f" {len(good)} ({pct(len(good), n)})")
    print(f"layer empty or junk (accuracy 0): "
          f"{sum(r[1] == 0 for r in rows)}")
    used = [r for r in rows if r[3] == "layer"]
    print(f"triage keeps the layer on {len(used)} pages;"
          f" of those {sum(r[1] < 0.95 for r in used)} are < 95% exact")
    rej = [r for r in rows if r[3] != "layer"]
    print(f"triage rereads {len(rej)} pages; of those"
          f" {sum(r[1] >= 0.95 for r in rej)} had a layer >= 95% exact")

    print("== 3. OCR errors and what a confidence is worth")
    wa = word_accuracy()
    kinds = ["printed words", "printed digits", "handwritten", "stamp"]
    head = ["words", "digits", "handwriting", "stamp"]
    print("quality      all  " + "  ".join(f"{k:>11}" for k in head))
    for b in ("good", "fair", "poor"):
        row = [pct(*wa.get((b, k), [0, 0])) for k in ["all"] + kinds]
        print(f"{b:<8} {row[0]:>7}  " + "  ".join(
            f"{x:>11}" for x in row[1:]))
    rel = reliability()
    for k in ("words", "digits"):
        r = rel[k]
        n = sum(x[1] for x in r)
        bad = sum(x[1] - x[0] for x in r)
        hid = sum(x[1] - x[0] for x in r[8:])
        print(f"printed {k}: {n} read, {bad} wrong; calibration "
              f"error {ece_of(r):.3f}")
        print(f"  wrong at confidence 0.80 or more: {hid} "
              f"({pct(hid, bad)})")
    print("== 4. Classification: rules, then a model, then a person")
    res = classify_all(files)
    c = Counter(h for *_, h, _ in res)
    ok = Counter(h for _, y, l, h, _ in res if y == l)
    print(f"pages {len(res)}: rule {c['rule']}, model {c['model']},"
          f" review {c['review']}")
    print(f"rule accuracy {pct(ok['rule'], c['rule'])};"
          f" model accuracy {pct(ok['model'], c['model'])}")
    wrong = Counter((y, l) for _, y, l, h, _ in res
                    if h == "rule" and y != l)
    for (y, l), k in wrong.most_common(3):
        print(f"  rule error: {y} read as {l}: {k}")
    done = [(y, l) for _, y, l, h, _ in res if h != "review"]
    cm = D.confusion(done, LABELS)
    print("class                    pages  precision  recall")
    for i, name in enumerate(LABELS):
        pr, rc = D.prf(cm, i)
        print(f"{name:<22} {sum(cm[i]):>7} {pr:>10.3f} {rc:>7.3f}")
    nc = P.make_corpus(**NEWCUST)
    scored = scored_model_path(files) + scored_model_path(nc)
    print("model path on the month plus a new customer's forms:")
    print("threshold  share kept  accuracy of kept")
    for t, share, acc in D.sweep(scored, [0.5, 0.7, 0.9, 0.99]):
        print(f"{t:>9.2f} {share:>11.1%} {acc:>10.1%}")
    _, ece = D.calibration(scored)
    print(f"model path: {len(scored)} pages, calibration error "
          f"{ece:.3f}")
    r2 = classify_all(nc)
    k2 = Counter(h for *_, h, _ in r2)
    a2 = sum(1 for _, y, l, h, _ in r2 if h == "model" and y == l)
    print(f"a new customer's forms: {len(r2)} pages: rule "
          f"{k2['rule']}, model {k2['model']} (right {a2}),")
    print(f"  review {k2['review']}")

    print("== 5. Splitting a stream of pages into documents")
    for name, fs in (("this month", files), ("new customer", nc)):
        for use in (False, True):
            tp, fp, fn, ex, nf = split_study(fs, use)
            pr, rc = tp / (tp + fp), tp / (tp + fn)
            tag = "headers+marker+id" if use else "headers only"
            print(f"{name:<12} {tag:<17} boundary P {pr:.3f} "
                  f"R {rc:.3f}; exact {ex}/{nf}")

    print("== 6. Page provenance")
    cands = I.candidates(files)
    idx = {(f.sha(), p.page_no): P.ocr_page(p)
           for f in files for p in f.pages}
    pg_of = {(f.sha(), p.page_no): p for f in files for p in f.pages}
    res = Counter()
    for ref, truth, planted in cands:
        res[(planted, I.check_ref(ref, idx) or "passed")] += 1
    print(f"values offered {len(cands)}; refused "
          f"{sum(v for (a, b), v in res.items() if b != 'passed')}")
    for (a, b), v in sorted(res.items()):
        print(f"  planted {a:<11} -> {b:<17} {v:>4}")
    honest = [(r, t) for r, t, pl in cands if pl == "none"]
    wrong = [(r, t) for r, t in honest if r.value != t]
    print(f"honest locators {len(honest)}; value misread by OCR "
          f"{len(wrong)}; all pass the check")
    caught = held = 0
    for r, t in honest:
        second = I.second_read(pg_of[(r.file_sha, r.page_no)], r)
        differ = P.norm(second) != P.norm(r.value)
        if differ and r.value != t:
            caught += 1
        elif differ:
            held += 1
    print(f"second engine disagrees on {caught} of {len(wrong)} "
          f"misreads")
    print(f"  and on {held} correct values")

    print("== 7. The intake queue")
    arr = P.make_arrivals(files)
    q = I.Intake(k=6)
    st = Counter((how, q.arrive(f, how)) for f, how in arr)
    print(f"arrivals {len(arr)} (originals "
          f"{sum(1 for _, h in arr if h == 'original')})")
    for (how, s), v in sorted(st.items()):
        print(f"  {how:<13} {s:<19} {v:>4}")
    d1 = q.digest()
    for f, how in arr:
        q.arrive(f, how)
    print(f"state digest {d1}; after replaying every arrival:")
    print(f"  {q.digest()}; log lines {len(q.log)}")
    print("hamming bound  pairs by simhash  same paper  "
          "after id check (same)")
    for k, pairs, true, conf, ct in I.dup_study(arr):
        print(f"{k:>13} {pairs:>17} {true:>11} {conf:>11} ({ct})")

    print("== 8. Routing and volume")
    routes = I.route_pages(files)
    rc = Counter(path for _, path, _ in routes)
    vl = sum(v for *_, v in routes)
    n = len(routes)
    for path in ("layer", "ocr", "ocr_rotated", "rescan"):
        print(f"  {path:<12} {rc[path]:>5} {pct(rc[path], n):>7}")
    print(f"  also to a multimodal model: {vl} pages "
          f"({pct(vl, n)})")
    empty = [p for p, path, _ in routes if path == "rescan"]
    held = sum(1 for f in files
               if sum(I.read_page(p)[1] == "rescan" for p in f.pages)
               / len(f.pages) >= 0.34)
    print(f"  rescan pages that are blank sheets: "
          f"{sum(p.doc_type == 'blank' for p in empty)} of "
          f"{len(empty)}; files held for them: {held}")
    ppd = n / docs
    tok, _ = lm.visual_tokens(2550, 3300)
    month_pages = MONTH_DOCS * ppd
    print(f"image tokens per page {tok}; pages a month "
          f"{month_pages:,.0f}")
    print(f"every page as an image: {month_pages * tok / 1e9:.2f}B "
          f"tokens a month; routed: "
          f"{month_pages * vl / n * tok / 1e9:.2f}B")


if __name__ == "__main__":
    main()
