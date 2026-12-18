"""Chapter 15: page classification, routing thresholds and the splitting
of a page stream into documents.

Rules first (Chapter 1's idea, made tolerant of OCR damage), a small
naive Bayes classifier for the residue, and an accept-or-review
threshold on the classifier's probability. All pure Python and
deterministic; trained on the stand-in OCR of a separate set of files.
"""
import math
import re
from collections import Counter, defaultdict

from . import pagecorpus as P

LOOK = str.maketrans("01584", "OIBSA")   # digits read for letters
MARK = re.compile(r"Page (\d) of (\d)", re.I)


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def page_lines(ocr):
    return P.reading_order(ocr.words)


def page_marker(ocr):
    """('Page k of n') read from the page, or None."""
    for ln in page_lines(ocr)[-3:]:
        m = MARK.search(ln)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def _near(t, h, tol):
    """Does h occur in t with at most tol edits? A window is tried
    only where its first or second letter agrees with h, enough for
    tol 1 and fast."""
    if h in t:
        return True
    for i in range(max(1, len(t) - len(h) + 1)):
        if t[i:i + 1] in (h[:1], h[1:2]) or t[i + 1:i + 2] == h[1:2]:
            if edit_distance(t[i:i + len(h)], h) <= tol:
                return True
    return False


def rule_classify(ocr, tolerance=1, scan_lines=3):
    """A label or None. Header within edit distance `tolerance` of a
    known title on one of the first three lines; 'continuation' for a
    'Page k of n' footer with k above 1; 'blank' for almost no words."""
    if len(ocr.words) < 3:
        return "blank", "few words"
    mk = page_marker(ocr)
    if mk and mk[0] > 1:
        return "continuation", "page marker"
    for ln in page_lines(ocr)[:scan_lines]:
        t = ln.upper().translate(LOOK) if tolerance else ln.upper()
        for label, head in P.HEADERS.items():
            h = head.translate(LOOK) if tolerance else head
            if _near(t, h, tolerance):
                return label, "header"
    return None, "no rule"


def tokens(ocr):
    out = []
    for ln in page_lines(ocr):
        for w in ln.split():
            w = re.sub(r"[^A-Za-z0-9]", "", w).lower()
            if not w:
                continue
            out.append("<num>" if any(c.isdigit() for c in w) and
                       sum(c.isdigit() for c in w) * 2 >= len(w) else w)
    return out


class NaiveBayes:
    """Multinomial naive Bayes with add-one smoothing."""

    def __init__(self):
        self.cls = Counter()
        self.tok = defaultdict(Counter)
        self.vocab = set()

    def fit(self, rows):
        for toks, y in rows:
            self.cls[y] += 1
            self.tok[y].update(toks)
            self.vocab.update(toks)
        return self

    def proba(self, toks):
        n = sum(self.cls.values())
        v = len(self.vocab) + 1
        lp = {}
        for y, c in self.cls.items():
            tot = sum(self.tok[y].values())
            s = math.log(c / n)
            for t in toks:
                s += math.log((self.tok[y][t] + 1) / (tot + v))
            lp[y] = s
        m = max(lp.values())
        z = sum(math.exp(s - m) for s in lp.values())
        return {y: math.exp(s - m) / z for y, s in lp.items()}


def page_label(p):
    return "continuation" if p.doc_page > 1 else p.doc_type


def read_pages(files, engine="standin-v1"):
    """(page, ocr) for every page, reading image pages with the stand-in
    OCR and born-digital pages from their text."""
    return [(p, P.ocr_page(p, engine)) for f in files for p in f.pages]


def train(files):
    rows = [(tokens(o), page_label(p)) for p, o in read_pages(files)]
    return NaiveBayes().fit(rows)


def classify(ocr, model, tau=0.90):
    """Rules, then the model. Returns (label, how, confidence); label
    is None when the model is not sure enough (a person decides)."""
    lab, why = rule_classify(ocr)
    if lab:
        return lab, "rule", 1.0
    pr = model.proba(tokens(ocr))
    best = max(pr, key=pr.get)
    if pr[best] >= tau:
        return best, "model", pr[best]
    return None, "review", pr[best]


def confusion(pairs, labels):
    idx = {l: i for i, l in enumerate(labels)}
    m = [[0] * len(labels) for _ in labels]
    for t, p in pairs:
        if p in idx:
            m[idx[t]][idx[p]] += 1
    return m


def prf(m, k):
    tp = m[k][k]
    fp = sum(m[i][k] for i in range(len(m))) - tp
    fn = sum(m[k]) - tp
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return pr, rc


def sweep(scored, taus):
    """scored: (truth, label, confidence) for the model path. For each
    threshold: share accepted and accuracy on what is accepted."""
    out = []
    for t in taus:
        acc = [(y, l) for y, l, c in scored if c >= t]
        ok = sum(y == l for y, l in acc)
        out.append((t, len(acc) / len(scored),
                    ok / len(acc) if acc else 1.0))
    return out


def calibration(scored, bins=10):
    """Expected calibration error with equal-width bins (R414)."""
    rows = []
    n = len(scored)
    ece = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        sel = [(y == l, c) for y, l, c in scored
               if lo <= c < hi or (b == bins - 1 and c == 1.0)]
        if not sel:
            continue
        acc = sum(o for o, _ in sel) / len(sel)
        conf = sum(c for _, c in sel) / len(sel)
        ece += len(sel) / n * abs(acc - conf)
        rows.append((lo, hi, len(sel), conf, acc))
    return rows, ece


ID = re.compile(r"^(BL|POD-CHI11-|RC|EN|IN|FX|CI)\d{6}$")


def doc_id_of(ocr):
    """The document identifier printed near the top or in the footer
    ('BL123456'), if the OCR read one intact."""
    lines = page_lines(ocr)
    for ln in lines[:4] + lines[-2:]:
        for w in ln.split():
            if ID.match(w):
                return w
    return None


def split_stream(labels, markers, ids, use_ids):
    """Boundaries of a file: the index of every page that starts a
    document. Headers alone, or headers with the page marker and the
    document identifier (use_ids)."""
    starts = []
    for i, lab in enumerate(labels):
        if i == 0:
            starts.append(0)
            continue
        cont = lab == "continuation" or lab is None
        if use_ids:
            mk, a, b = markers[i], ids[i], ids[i - 1]
            if a and b:
                cont = a == b
            elif mk:
                cont = mk[0] > 1
        if not cont:
            starts.append(i)
    return starts


def true_starts(f):
    return [i for i, p in enumerate(f.pages) if p.doc_page == 1]
