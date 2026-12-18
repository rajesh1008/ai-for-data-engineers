"""Chapter 15: page provenance, triage, routing and the intake queue.

A value read from a page is allowed into the pipeline only with a
locator: file, page and box. The check here refuses a value without
one, with a locator that cannot be right, or whose box does not hold
the value's text. Triage decides how each page is read; the queue
holds duplicates, probable duplicates and pages worth a rescan.
"""
import hashlib
import random
from collections import Counter
import re
from dataclasses import dataclass

from . import pagecorpus as P
from . import docclass as D

# ---- one coordinate convention -------------------------------------


def to_norm(box, w, h, conv):
    """Any engine's box to (x0, y0, x1, y1) as fractions of the page,
    origin top-left. conv: 'px_tl' pixels (x0, y0, x1, y1), as the
    hOCR of R389; 'ratio_tl' (left, top, width, height) as ratios of
    the page, as R393; 'pt_bl' points with the origin bottom-left, as
    a PDF's user space."""
    a, b, c, d = box
    if conv == "px_tl":
        return a / w, b / h, c / w, d / h
    if conv == "ratio_tl":
        return a, b, a + c, b + d
    if conv == "pt_bl":
        return a / w, 1 - d / h, c / w, 1 - b / h
    raise ValueError(conv)


def from_norm(nb, w, h, conv):
    x0, y0, x1, y1 = nb
    if conv == "px_tl":
        return x0 * w, y0 * h, x1 * w, y1 * h
    if conv == "ratio_tl":
        return x0, y0, x1 - x0, y1 - y0
    if conv == "pt_bl":
        return x0 * w, (1 - y1) * h, x1 * w, (1 - y0) * h
    raise ValueError(conv)


# ---- provenance -----------------------------------------------------

@dataclass
class ValueRef:
    field: str
    value: str
    file_sha: str = None
    page_no: int = None
    box: tuple = None           # normalised, top-left origin
    engine: str = None
    conf: float = None


def words_in_box(ocr, nb):
    x0, y0, x1, y1 = (nb[0] * P.PAGE_W, nb[1] * P.PAGE_H,
                      nb[2] * P.PAGE_W, nb[3] * P.PAGE_H)
    ws = [w for w in ocr.words
          if x0 <= (w.box[0] + w.box[2]) / 2 <= x1
          and y0 <= (w.box[1] + w.box[3]) / 2 <= y1]
    return sorted(ws, key=lambda w: (round(w.box[1] / 6), w.box[0]))


def check_ref(ref, pages):
    """None if the locator is sound, else the reason for refusal.
    `pages` maps (file_sha, page_no) to the page's OcrPage."""
    if ref.file_sha is None or ref.page_no is None:
        return "no_page"
    if ref.box is None:
        return "no_box"
    if not any(k[0] == ref.file_sha for k in pages):
        return "unknown_file"
    ocr = pages.get((ref.file_sha, ref.page_no))
    if ocr is None:
        return "page_out_of_range"
    x0, y0, x1, y1 = ref.box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        return "box_outside_page"
    ws = words_in_box(ocr, ref.box)
    if not ws:
        return "empty_region"
    if P.norm(ref.value) not in P.norm("".join(w.text for w in ws)):
        return "text_mismatch"
    return None


FIELDS = {"doc_number": 1, "shipment": 2, "customer_po": 3}


def candidates(files, seed=153, n=400):
    """What an upstream extractor hands the pipeline: a value and a
    locator, taken from the stand-in OCR of first pages. Planted
    defects: no locator, wrong page, a box on the wrong line, a value
    the extractor rewrote. Returns (ref, truth_value, planted)."""
    r = random.Random(seed)
    pool = []
    for f in files:
        for p in f.pages:
            if p.doc_page == 1 and p.doc_type in (
                    "bill_of_lading", "proof_of_delivery",
                    "rate_confirmation", "invoice"):
                pool.append((f, p))
    out = []
    for f, p in r.sample(pool, min(n, len(pool))):
        ocr = P.ocr_page(p)
        tw = P.truth_words(p)
        idx = [i for i, w in enumerate(tw)
               if sum(c.isdigit() for c in w.text) >= 5]
        if not idx:
            continue
        i = r.choice(idx)
        w, t = ocr.words[i], tw[i]
        ref = ValueRef(f"field{i}", w.text, f.sha(), p.page_no,
                       to_norm(w.box, P.PAGE_W, P.PAGE_H, "px_tl"),
                       "standin-v1", w.conf)
        roll, planted = r.random(), "none"
        if roll < 0.05:
            ref.page_no, ref.box, planted = None, None, "no_locator"
        elif roll < 0.08:
            others = [q.page_no for q in f.pages
                      if q.page_no != p.page_no]
            ref.page_no = r.choice(others) if others else p.page_no + 1
            planted = "wrong_page"
        elif roll < 0.12:
            o = [x for x in ocr.words if abs(x.box[1] - w.box[1]) > 20]
            if o:
                ref.box = to_norm(r.choice(o).box, P.PAGE_W, P.PAGE_H,
                                  "px_tl")
                planted = "wrong_line"
        elif roll < 0.15:
            ref.value = ref.value.replace("-", "").lower() + "x"
            planted = "rewritten"
        out.append((ref, t.text, planted))
    return out


def second_read(p, ref, engine="standin-v2"):
    """Read the same box again with a different engine. Two readers
    that disagree on a character is a reason to hold the value."""
    ocr = P.ocr_page(p, engine)
    ws = words_in_box(ocr, ref.box)
    return "".join(w.text for w in ws)


# ---- triage ---------------------------------------------------------

LEXICON = {w.lower() for v in P.VARIANTS.values() for t in v
           for w in t.split()} | {
    "shipper", "consignee", "carrier", "shipment", "customer", "po",
    "pieces", "weight", "lb", "pallets", "received", "by", "date",
    "ref", "lane", "to", "linehaul", "rate", "usd", "reference",
    "bill", "of", "lading", "no", "invoice", "amount", "due", "bill",
    "importer", "record", "port", "chicago", "il", "entered", "value",
    "hts", "duty", "pages", "from", "dispatch", "desk", "cover",
    "sheet", "insured", "cargo", "limit", "valid", "certificate",
    "entry", "page", "terms", "and", "conditions", "continued",
    "liability", "is", "limited", "as", "stated", "in", "the",
    "tariff", "claims", "must", "be", "filed", "within", "nine",
    "months", "m", "tremblay", "good", "order"} | {
    c.lower() for c in P.CUSTOMERS + P.CARRIERS + P.WAREHOUSES
    for c in c.replace("-", " ").replace(",", "").split()}


def layer_trust(layer):
    """Share of a text layer's alphabetic tokens that are known words
    (identifiers and numbers cannot be checked this way)."""
    if layer is None or len(layer.words) < 8:
        return 0.0
    toks = [re.sub(r"[^a-z]", "", w.text.lower()) for w in layer.words]
    toks = [t for t in toks if len(t) > 1 and not any(
        c.isdigit() for c in t)]
    ok = sum(t in LEXICON for t in toks)
    return ok / len(toks) if toks else 0.0


def agreement(a, b):
    """Share of one reading's words that the other also has."""
    x = [P.norm(w.text) for w in a.words]
    y = {P.norm(w.text) for w in b.words}
    return sum(t in y for t in x) / len(x) if x else 0.0


def triage(p, trust_min=0.9, agree_min=0.9):
    """How to read a page: ('layer'|'ocr', reason)."""
    if p.kind == "born_digital":
        return "layer", "born-digital text"
    if p.kind == "image_only":
        return "ocr", "no text layer"
    layer = P.text_layer(p)
    if layer_trust(layer) < trust_min:
        return "ocr", "layer fails the word check"
    if agreement(layer, P.ocr_page(p)) < agree_min:
        return "ocr", "layer disagrees with a fresh read"
    return "layer", "layer passes both checks"


_READ = {}


def read_page(p, floor=0.45):
    """Cached read (a pure function of the page); see _read_page."""
    key = (p.file_id, p.page_no, p.seed, p.kind, floor)
    if key not in _READ:
        _READ[key] = _read_page(p, floor)
    return _READ[key]


def _read_page(p, floor):
    """Read with triage; retry an upside-down page once. Returns
    (ocr, path), path in layer | ocr | ocr_rotated | rescan."""
    path, _ = triage(p)
    if path == "layer":
        return (P.ocr_page(p) if p.kind == "born_digital"
                else P.text_layer(p)), "layer"
    o = P.ocr_page(p)
    if o.mean_conf() >= floor:
        return o, "ocr"
    o2 = P.ocr_page(p, fix_rotation=True)
    if o2.mean_conf() >= floor:
        return o2, "ocr_rotated"
    return o2, "rescan"


def layout_regions(p, seed=0):
    """Regions the layout step reports: title, body, footer, and the
    handwriting and stamp boxes it finds (90% of them)."""
    r = random.Random(p.seed + seed)
    out = []
    for i, l in enumerate(p.lines):
        if l.style == "hw":
            kind = "handwriting"
        elif l.style == "stamp":
            kind = "stamp"
        elif l.box[1] > 600:
            kind = "footer"
        else:
            kind = "title" if i == 0 else "body"
        if kind in ("handwriting", "stamp") and r.random() > 0.9:
            continue
        out.append((kind, l.box))
    return out


# ---- near-duplicates ------------------------------------------------

def simhash(tokens, bits=64):
    v = [0] * bits
    for t in tokens:
        h = int.from_bytes(hashlib.blake2b(t.encode(), digest_size=8)
                           .digest(), "big")
        for i in range(bits):
            v[i] += 1 if (h >> i) & 1 else -1
    return sum(1 << i for i in range(bits) if v[i] > 0)


def hamming(a, b):
    return bin(a ^ b).count("1")


def raw_tokens(ocr):
    """Lower-cased alphanumeric words, numbers kept as read."""
    out = []
    for ln in P.reading_order(ocr.words):
        for w in ln.split():
            w = re.sub(r"[^A-Za-z0-9]", "", w).lower()
            if w:
                out.append(w)
    return out


def id_tokens(tokens_):
    return {t for t in tokens_ if len(t) >= 6 and
            sum(c.isdigit() for c in t) >= 4}


def same_paper(ta, tb, common=frozenset(), min_overlap=0.5):
    """Confirm a probable duplicate by the identifiers on the pages:
    at least half of the identifiers in the smaller set also appear in
    the other (OCR may have damaged some of them). Identifiers seen on
    many files, such as a printed date or a form number, are template
    text, not identity, and are left out (`common`)."""
    ia = id_tokens(ta) - common
    ib = id_tokens(tb) - common
    if not ia or not ib:
        return False
    return len(ia & ib) / min(len(ia), len(ib)) >= min_overlap


def file_status(toks, near_toks, common, bad_share, share=0.34):
    """What the queue does with a file that is not a byte-for-byte
    repeat: hold it as a probable duplicate if a near file shares its
    identifiers, ask for a rescan if too many pages could not be read,
    otherwise accept it."""
    if any(same_paper(toks, t, common) for t in near_toks):
        return "probable_duplicate"
    if bad_share >= share:
        return "rescan_requested"
    return "accepted"


class Intake:
    """The arrival log and the state of every file. Replaying an
    arrival changes nothing: an exact duplicate is a new log line and
    no new document."""

    def __init__(self, k=3, rescan_share=0.34):
        self.k, self.share = k, rescan_share
        self.log, self.files, self.sig = [], {}, {}
        self.df = Counter()

    def arrive(self, f, how=""):
        sha = f.sha()
        if sha in self.files:
            self.log.append((f.file_id, sha[:8], "exact_duplicate",
                             self.files[sha]["id"]))
            return "exact_duplicate"
        reads = [read_page(p) for p in f.pages]
        toks = [t for o, _ in reads for t in raw_tokens(o)]
        sig = simhash(toks)
        near = [i for s, i in self.sig.items()
                if hamming(sig, s) <= self.k]
        bad = sum(path == "rescan" for _, path in reads)
        common = frozenset(t for t, n in self.df.items() if n >= 3)
        near_toks = [self.files[i]["toks"] for i in near]
        status = file_status(toks, near_toks, common,
                             bad / len(reads), self.share)
        self.df.update(id_tokens(toks))
        self.files[sha] = {"id": f.file_id, "status": status,
                           "toks": toks, "pages": len(f.pages)}
        self.sig[sig] = sha
        self.log.append((f.file_id, sha[:8], status,
                         near[0][:8] if near else ""))
        return status

    def digest(self):
        s = "|".join(f"{k}:{v['status']}"
                     for k, v in sorted(self.files.items()))
        return hashlib.sha256(s.encode()).hexdigest()[:12]


# ---- routing and volumes -------------------------------------

def route_pages(files, vlm_conf=0.70):
    """Per page: the path it was read by, and whether it also goes to a
    multimodal model (low OCR confidence, or a handwriting region)."""
    out = []
    for f in files:
        for p in f.pages:
            o, path = read_page(p)
            hw = any(k == "handwriting" for k, _ in layout_regions(p))
            vlm = path in ("ocr", "ocr_rotated") and (
                hw or o.mean_conf() < vlm_conf)
            out.append((p, path, vlm))
    return out


def dup_study(arrivals, ks=(3, 6, 10, 16)):
    """For each Hamming bound: pairs of files within the bound by
    simhash alone, how many are the same paper, and how many are still
    there after the identifier check."""
    sig = []
    for f, how in arrivals:
        toks = [t for p in f.pages for t in raw_tokens(read_page(p)[0])]
        sig.append((f.content_id, simhash(toks), toks))
    df = Counter(t for _, _, tk in sig for t in id_tokens(tk))
    common = frozenset(t for t, n in df.items() if n >= 3)
    rows = []
    for k in ks:
        pairs = true = conf = conf_true = 0
        for i in range(len(sig)):
            for j in range(i):
                if hamming(sig[i][1], sig[j][1]) <= k:
                    same = sig[i][0] == sig[j][0]
                    pairs += 1
                    true += same
                    if same_paper(sig[i][2], sig[j][2], common):
                        conf += 1
                        conf_true += same
        rows.append((k, pairs, true, conf, conf_true))
    return rows
