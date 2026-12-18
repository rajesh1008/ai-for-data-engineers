"""Chapter 15 worked exercises.

Run: python -m westbrook_kit.ch15_exercises
15.1 which pages need reading, and what trusting every text layer
costs; 15.2 a threshold and the people behind it; 15.3 where in the
page a rule may look; 15.4 a box in the wrong convention; 15.5 why a
near-duplicate needs an identifier check; 15.6 Harrow & Pike and
Saltmarsh. No model is called; every value is synthetic.
"""
from collections import Counter

from . import ch15 as C
from . import docclass as D
from . import intake as I
from . import pagecorpus as P

REVIEW_SECONDS = 45         # an assumption for 15.2, not a measurement
HARROW_MIX = [0.25, 0.70, 0.05, 0.0]       # email, portal, scan, fax
SALTMARSH_MIX = [0.80, 0.0, 0.20, 0.0]
HARROW_DOCS, SALTMARSH_DOCS = 22_000, 900   # a month, synthetic


def main():
    files = C.corpus()
    print("== Exercise 15.1: which pages need reading")
    rows = C.layer_study()
    trusted = sum(r[1] >= 0.95 for r in rows)
    ppm = C.MONTH_DOCS * len(C.pages()) / sum(
        1 for p in C.pages() if p.doc_page == 1)
    share = len(rows) / len(C.pages())
    print(f"  scan+layer pages {len(rows)}: layer >= 95% exact on "
          f"{trusted}")
    left = len(rows) - trusted
    print(f"  trusting every layer leaves {left} pages with wrong text"
          f" ({share * left / len(rows):.1%} of all)")
    print(f"  pages a month {ppm:,.0f}; layer pages a month "
          f"{ppm * share:,.0f}")

    print("== Exercise 15.2: a threshold and the people behind it")
    nc = P.make_corpus(**C.NEWCUST)
    scored = C.scored_model_path(files) + C.scored_model_path(nc)
    on_model = len(C.scored_model_path(files)) / len(C.pages())
    per_month = ppm * on_model
    print(f"  model-path pages a month {per_month:,.0f} "
          f"({on_model:.1%} of pages), {REVIEW_SECONDS} s a review")
    prev = None
    for t, keep, acc in D.sweep(scored, [0.5, 0.7, 0.9, 0.99]):
        rev = per_month * (1 - keep) * REVIEW_SECONDS / 3600
        err = per_month * keep * (1 - acc)
        print(f"  tau {t:.2f}: keep {keep:.1%} right {acc:.1%}; "
              f"review {rev:,.0f} h, errors {err:,.0f} a month")
        if prev:
            pages = per_month * (prev[0] - keep)
            saved = prev[1] - err
            sec = pages * REVIEW_SECONDS / saved
            print(f"    step up: {pages:,.0f} reviews, {saved:,.0f} "
                  f"errors avoided, {sec:.0f} s each")
        prev = (keep, err)

    print("== Exercise 15.3: where in the page a rule may look")
    reads = [(p, I.read_page(p)[0]) for f in files for p in f.pages]
    for lines in (1, 2, 3):
        res = Counter()
        for p, o in reads:
            lab, _ = D.rule_classify(o, scan_lines=lines)
            res["resolved" if lab else "left"] += 1
            if lab and lab != D.page_label(p):
                res["wrong"] += 1
        print(f"  first {lines} line(s): resolved {res['resolved']}, "
              f"wrong {res['wrong']}, left to the model {res['left']}")

    print("== Exercise 15.4: a box in the wrong convention")
    cands = I.candidates(files)
    idx = {(f.sha(), p.page_no): P.ocr_page(p)
           for f in files for p in f.pages}
    honest = [r for r, t, pl in cands if pl == "none"]
    bad = Counter()
    for r in honest:
        right = I.check_ref(r, idx)
        px = I.from_norm(r.box, P.PAGE_W, P.PAGE_H, "px_tl")
        flipped = I.to_norm(px, P.PAGE_W, P.PAGE_H, "pt_bl")
        r2 = type(r)(**{**r.__dict__, "box": flipped})
        bad[(right, I.check_ref(r2, idx))] += 1
    refused = sum(v for (a, b), v in bad.items() if b)
    print(f"  {len(honest)} honest locators; origin read as "
          f"bottom-left: refused {refused}")
    print(f"  passed anyway: {len(honest) - refused}")

    print("== Exercise 15.5: why a near-duplicate needs an identifier")
    arr = P.make_arrivals(files)
    study = I.dup_study(arr)
    true_pairs = max(r[2] for r in study)
    for k, pairs, true, conf, ct in study:
        print(f"  k {k:>2}: {pairs:>6} pairs, {true} of {true_pairs} "
              f"are the same paper; after the id check {conf}")
    k, pairs, true, conf, ct = study[2]
    print(f"  at k {k}: keeps {ct} of {true} true pairs, drops "
          f"{pairs - true} false ones")

    print("== Exercise 15.6: Harrow & Pike and Saltmarsh")
    for name, mix, docs in (("Harrow & Pike", HARROW_MIX, HARROW_DOCS),
                            ("Saltmarsh", SALTMARSH_MIX,
                             SALTMARSH_DOCS)):
        cs = P.make_corpus(n_files=300, seed=161, mix=mix)
        rt = I.route_pages(cs)
        n = len(rt)
        rc = Counter(path for _, path, _ in rt)
        ocr = rc["ocr"] + rc["ocr_rotated"]
        d = sum(1 for f in cs for p in f.pages if p.doc_page == 1)
        pages = docs * n / d
        print(f"  {name}: {n} pages; layer {rc['layer'] / n:.1%}, "
              f"OCR {ocr / n:.1%}, rescan {rc['rescan'] / n:.1%}")
        print(f"    {docs:,} documents a month: about {pages:,.0f} "
              f"pages, {pages * ocr / n:,.0f} read by OCR")


if __name__ == "__main__":
    main()
