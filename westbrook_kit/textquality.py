"""Chapter 18: the quality of unstructured text, measured as a thing.

Measures that need no answer key: how much of a page's text a reader
would recognise (the share of its words found in a lexicon built from
a reference period), how many pages are blank, whether every page of
a document arrived, how many files are exact or near repeats, and how
far a week's distribution has moved from the reference (population
stability index). The pages are Chapter 15's fixture; the drifts are
constructed so that the lab knows what each measure should find.
"""
import math
import re
from collections import Counter, defaultdict
from dataclasses import replace

from . import intake as I
from . import pagecorpus as P

WORD = re.compile(r"[A-Za-z]{3,}")
EDGES = (0.0, 0.70, 0.80, 0.90, 0.95, 1.01)   # readability bins


def alpha_tokens(words):
    return [w.text.lower() for w in words
            if WORD.fullmatch(w.text.strip(".,:;()"))]


def lexicon(pages, min_conf=0.90):
    """Words read with confidence (or from a text layer) in the
    reference period. No answer key is consulted."""
    lex = set()
    for p in pages:
        ws = P.ocr_page(p).words
        lex |= {w.text.lower().strip(".,:;()") for w in ws
                if (w.conf is None or w.conf >= min_conf)
                and WORD.fullmatch(w.text.strip(".,:;()"))}
    return lex


def readability(p, lex, min_words=5):
    """Share of a page's alphabetic words that the lexicon knows;
    None for a page with too few words to say (blank or nearly)."""
    toks = alpha_tokens(P.ocr_page(p).words)
    if len(toks) < min_words:
        return None
    return sum(t.strip(".,:;()") in lex for t in toks) / len(toks)


def psi(ref, cur, edges=EDGES, eps=1e-4):
    """Population stability index between two samples of a score."""
    def shares(xs):
        c = Counter()
        for x in xs:
            for i in range(len(edges) - 1):
                if edges[i] <= x < edges[i + 1]:
                    c[i] += 1
                    break
        n = max(1, len(xs))
        return [max(eps, c[i] / n) for i in range(len(edges) - 1)]
    a, b = shares(ref), shares(cur)
    return sum((y - x) * math.log(y / x) for x, y in zip(a, b))


def completeness(files):
    """Documents whose every page arrived, over documents seen."""
    seen, want = defaultdict(set), {}
    for f in files:
        for p in f.pages:
            if p.doc_type == "blank":
                continue
            seen[p.doc_id].add(p.doc_page)
            want[p.doc_id] = p.doc_pages
    whole = sum(len(seen[d]) == want[d] for d in seen)
    return whole, len(seen)


def file_tokens(f):
    return [t for p in f.pages for t in I.raw_tokens(P.ocr_page(p))]


def repeats(files, prior=(), k=6, common=frozenset()):
    """Exact repeats (same bytes as an earlier file) and near repeats
    (a simhash within k bits and the same identifiers)."""
    seen_sha = {f.sha() for f in prior}
    sigs = [(I.simhash(file_tokens(f)), file_tokens(f)) for f in prior]
    exact = near = 0
    for f in files:
        if f.sha() in seen_sha:
            exact += 1
        else:
            t = file_tokens(f)
            s = I.simhash(t)
            if any(I.hamming(s, s2) <= k and I.same_paper(t, t2, common)
                   for s2, t2 in sigs):
                near += 1
            sigs.append((s, t))
        seen_sha.add(f.sha())
    return exact, near


def degrade(f, d_contrast=0.30, dpi=200):
    """A scanner replaced by a worse one: lower contrast and dpi on
    every scanned page (born-digital pages are untouched)."""
    pages = [p if p.kind == "born_digital" else
             replace(p, file_id=p.file_id + "#18s",
                     contrast=round(max(0.3, p.contrast - d_contrast),
                                    2),
                     dpi=min(p.dpi, dpi)) for p in f.pages]
    return P.File(f.file_id + "#18s", f.channel, pages, f.content_id,
                  f.scan_seed + 18)


def truncate(f):
    """A portal that sends only the first page of each document."""
    pages = [p for p in f.pages if p.doc_page == 1]
    return P.File(f.file_id + "#18t", f.channel, pages,
                  f.content_id + "#t", f.scan_seed)
