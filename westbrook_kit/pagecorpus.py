"""Chapter 15: a synthetic page corpus and a stand-in OCR step.

Everything is deterministic and synthetic. There are no images: a page
is a record of what is printed on it (lines with boxes in points,
top-left origin, US Letter), how it arrived (channel, resolution, skew,
contrast, a stamp) and what its embedded text layer says. The OCR here
is a stand-in. It makes errors at a rate set by the page's quality and
reports a confidence for every word; it measures no real engine.
"""
import hashlib
import random
import re
from dataclasses import dataclass, field

from .fixtures import CARRIERS, CUSTOMERS, WAREHOUSES

PAGE_W, PAGE_H = 612.0, 792.0
CLASSES = ["bill_of_lading", "proof_of_delivery", "rate_confirmation",
           "customs_entry", "invoice", "fax_cover",
           "insurance_certificate", "blank"]
HEADERS = {"bill_of_lading": "BILL OF LADING",
           "proof_of_delivery": "PROOF OF DELIVERY",
           "rate_confirmation": "RATE CONFIRMATION",
           "customs_entry": "CUSTOMS ENTRY SUMMARY",
           "invoice": "INVOICE",
           "fax_cover": "FAX TRANSMISSION",
           "insurance_certificate": "CERTIFICATE OF INSURANCE"}
VARIANTS = {   # titles the issuing party prints; rules know the first
    "bill_of_lading": ["BILL OF LADING", "STRAIGHT BILL OF LADING",
                       "SHIPPING ORDER"],
    "proof_of_delivery": ["PROOF OF DELIVERY", "DELIVERY RECEIPT",
                          "DELIVERY TICKET"],
    "rate_confirmation": ["RATE CONFIRMATION", "LOAD TENDER",
                          "CARRIER AGREEMENT"],
    "customs_entry": ["CUSTOMS ENTRY SUMMARY", "ENTRY SUMMARY",
                      "IMPORT DECLARATION"],
    "invoice": ["INVOICE", "FREIGHT BILL", "STATEMENT OF CHARGES"],
    "fax_cover": ["FAX TRANSMISSION", "FAX COVER SHEET",
                  "FAX TRANSMISSION"],
    "insurance_certificate": ["CERTIFICATE OF INSURANCE",
                              "EVIDENCE OF COVERAGE",
                              "CERTIFICATE OF INSURANCE"]}
SPARSE = {"bill_of_lading", "proof_of_delivery", "invoice",
          "rate_confirmation"}
NEW_TITLES = {"bill_of_lading": "WAYBILL",
              "proof_of_delivery": "NOTICE OF DELIVERY",
              "rate_confirmation": "CONTRACT CARRIAGE ORDER",
              "customs_entry": "PORT DOCUMENT",
              "invoice": "BILLING NOTICE",
              "fax_cover": "TELEFAX",
              "insurance_certificate": "COVERAGE LETTER"}
CHANNELS = ["email", "portal", "scanner", "fax"]
KINDS = ["born_digital", "scan_text_layer", "image_only"]
CONFUSE = {"O": "0", "0": "O", "1": "l", "l": "1", "8": "B",
           "B": "8", "5": "S", "S": "5", "I": "1", "6": "G"}


@dataclass
class Line:
    text: str
    box: tuple          # x0, y0, x1, y1 in points, top-left origin
    style: str = "print"    # print | hw (handwriting) | stamp


@dataclass
class Page:
    file_id: str
    page_no: int            # 1-based position in the file
    doc_id: str
    doc_type: str
    doc_page: int           # 1-based position in its document
    doc_pages: int
    kind: str
    channel: str
    dpi: int
    skew: float
    contrast: float
    stamp: bool
    lines: list = field(default_factory=list)
    seed: int = 0
    rotation: int = 0       # 180 when fed upside down


@dataclass
class File:
    file_id: str
    channel: str
    pages: list
    content_id: str         # the same paper, however often it arrives
    scan_seed: int = 0

    def sha(self):
        """Stands in for the SHA-256 of the file's bytes: the same
        paper scanned twice has different bytes."""
        blob = f"{self.content_id}|{self.scan_seed}|{len(self.pages)}"
        return hashlib.sha256(blob.encode()).hexdigest()


@dataclass
class Word:
    text: str
    box: tuple
    conf: float = None      # None for an embedded layer: none is stored
    style: str = "print"    # answer-key use only: print | hw | stamp


@dataclass
class OcrPage:
    words: list
    engine: str
    version: str

    def mean_conf(self):
        c = [w.conf for w in self.words if w.conf is not None]
        return sum(c) / len(c) if c else 0.0

    def text(self):
        return " ".join(l for l in reading_order(self.words))


def _ident(r, prefix, width):
    return f"{prefix}{r.randint(10 ** (width - 1), 10 ** width - 1)}"


def _line(i, text, style="print"):
    y = 56.0 + 15.0 * i
    box = (54.0, y, 54.0 + 5.4 * len(text), y + 11.0)
    return Line(text, box, style)


def _page_lines(r, dtype, ident, k, n, cust, wh, carrier, v=0):
    ship = f"WB-2026-{r.randint(100000, 199999)}"
    if dtype == "blank":
        return []
    if k > 1:
        body = ["TERMS AND CONDITIONS (continued)",
                "Liability is limited as stated in the tariff.",
                "Claims must be filed within nine months."]
        out = [_line(i, t) for i, t in enumerate(body)]
        if r.random() < 0.8:
            out.append(_line(46, f"{ident}  Page {k} of {n}"))
        return out
    po = _ident(r, "PO-", 7)
    if v == 3:      # a customer's own form: new title, almost no detail
        out = [_line(0, NEW_TITLES[dtype]), _line(1, ident),
               _line(2, f"Ref {ship}"), _line(3, "Date: 2026-11-16")]
        if n > 1:
            out.append(_line(46, f"{ident}  Page {k} of {n}"))
        return out
    H = {d: VARIANTS[d][v] for d in VARIANTS}
    rows = {
        "bill_of_lading": [H["bill_of_lading"], f"No. {ident}",
            f"Shipper: {wh}", f"Consignee: {cust}",
            f"Carrier: {carrier}",
            f"Shipment {ship}   Customer PO {po}",
            f"Pieces: {r.randint(1, 40)}   Weight: "
            f"{r.randint(200, 42000):,} lb"],
        "proof_of_delivery": [H["proof_of_delivery"], ident,
            f"Shipment {ship}   Customer: {cust}",
            f"Customer PO {po}", f"Pieces: {r.randint(1, 30)} pallets"],
        "rate_confirmation": [H["rate_confirmation"],
            f"Ref {ident}",
            "Reference bill of lading: " + _ident(r, "BL", 6),
            f"Carrier: {carrier}", f"Lane: {wh} to {cust}",
            f"Linehaul rate: USD "
            f"{r.randint(900, 4800):,}.00", f"Shipment {ship}"],
        "customs_entry": [H["customs_entry"], f"Entry {ident}",
            f"Importer of record: {cust}", f"Port: Chicago, IL",
            f"Entered value: USD {r.randint(5000, 90000):,}",
            f"HTS 9403.60   Duty: USD {r.randint(100, 4000):,}"],
        "invoice": [H["invoice"], f"Invoice No. {ident}",
            f"Bill to: {cust}", f"Shipment {ship}",
            f"Amount due: USD {r.randint(900, 9000):,}.00"],
        "fax_cover": [H["fax_cover"], "COVER SHEET",
            f"To: dispatch desk   From: {carrier}",
            f"Pages: {r.randint(2, 6)}   Ref {ident}"],
        "insurance_certificate": [H["insurance_certificate"],
            f"Certificate {ident}", f"Insured: {carrier}",
            f"Cargo limit: USD {r.randint(1, 5)},000,000",
            "Valid to 2027-06-30"],
    }[dtype]
    out = [_line(i, t) for i, t in enumerate(rows)]
    if dtype == "proof_of_delivery":
        out.append(_line(8, "Received by: M. Tremblay  Date: 03/04/26",
                         "hw"))
    if n > 1:
        out.append(_line(46, f"{ident}  Page {k} of {n}"))
    return out


_PREFIX = {"bill_of_lading": "BL", "proof_of_delivery": "POD-CHI11-",
           "rate_confirmation": "RC", "customs_entry": "EN",
           "invoice": "IN", "fax_cover": "FX",
           "insurance_certificate": "CI", "blank": "BK"}
_MIX = [("bill_of_lading", 26), ("proof_of_delivery", 30),
        ("rate_confirmation", 12), ("customs_entry", 7),
        ("invoice", 12), ("fax_cover", 6),
        ("insurance_certificate", 3), ("blank", 4)]
_PAGES = {"bill_of_lading": ([1, 2], [60, 40]),
          "proof_of_delivery": ([1], [1]),
          "rate_confirmation": ([1, 2], [75, 25]),
          "customs_entry": ([1, 2, 3], [30, 45, 25]),
          "invoice": ([1, 2], [70, 30]), "fax_cover": ([1], [1]),
          "insurance_certificate": ([1], [1]), "blank": ([1], [1])}
_KIND_BY = {"email": ([.62, .12, .26]), "portal": ([.9, 0, .1]),
            "scanner": ([0, .55, .45]), "fax": ([0, 0, 1.0])}
_CHANNEL_MIX = [.34, .22, .30, .14]


def make_file(idx, seed, newcust=False, mix=None):
    """One file: a channel, a device, and one to five documents."""
    r = random.Random(seed * 1000 + idx)
    ch = r.choices(CHANNELS, mix or _CHANNEL_MIX)[0]
    kind = r.choices(KINDS, _KIND_BY[ch])[0]
    if ch == "fax":
        dpi = r.choices([98, 196], [55, 45])[0]
    elif kind == "born_digital":
        dpi = 300
    else:
        dpi = r.choices([300, 200, 150], [55, 32, 13])[0]
    skew = 0.0 if kind == "born_digital" else \
        max(-4.0, min(4.0, r.gauss(0, 1.4 if ch == "fax" else 0.9)))
    low = r.random() < (0.30 if ch == "fax" else 0.12)
    contrast = 1.0 if kind == "born_digital" else \
        (r.uniform(0.35, 0.6) if low else r.uniform(0.6, 1.0))
    fid = f"F{seed:03d}-{idx:04d}"
    pages, cust, n_docs = [], r.choice(CUSTOMERS), r.randint(1, 5)
    if r.random() < 0.45:
        n_docs = 1
    pno = 0
    for d in range(n_docs):
        dtype = r.choices([m[0] for m in _MIX],
                          [m[1] for m in _MIX])[0]
        n = r.choices(*_PAGES[dtype])[0]
        ident = _PREFIX[dtype] + str(r.randint(100000, 999999))
        doc_id = f"{fid}-D{d + 1}"
        v = 3 if newcust else r.choices([0, 1, 2], [62, 26, 12])[0]
        wh, carrier = r.choice(WAREHOUSES), r.choice(CARRIERS)
        for k in range(1, n + 1):
            pno += 1
            lines = _page_lines(r, dtype, ident, k, n, cust, wh,
                                carrier, v)
            if k == 1 and dtype in SPARSE and r.random() < 0.15:
                lines = lines[:3]       # a customer form with no detail
            rot = 180 if (kind != "born_digital"
                          and r.random() < 0.03) else 0
            stamp = (ch != "email" and kind != "born_digital"
                     and dtype != "blank" and r.random() < 0.18)
            if stamp:
                lines.append(Line("RECEIVED",
                                  (400.0, 70.0, 470.0, 90.0), "stamp"))
            pages.append(Page(fid, pno, doc_id, dtype, k, n, kind, ch,
                              dpi, round(skew + r.gauss(0, 0.2), 2),
                              round(contrast, 2), stamp, lines,
                              r.randint(0, 10 ** 9), rot))
    text = "|".join(l.text for p in pages for l in p.lines)
    content = hashlib.sha256(text.encode()).hexdigest()[:16]
    return File(fid, ch, pages, content + f"-{idx}", 0)


def make_corpus(n_files=600, seed=151, newcust=False, mix=None):
    return [make_file(i, seed, newcust, mix) for i in range(n_files)]


def rescan(f, scan_seed):
    """The same paper sent or scanned again: same content, different
    bytes, fresh noise on every page."""
    pages = [Page(**{**p.__dict__, "seed": p.seed + scan_seed * 7919,
                     "skew": round(p.skew * 0.5 + scan_seed * 0.1, 2)})
             for p in f.pages]
    return File(f.file_id + f"r{scan_seed}", f.channel, pages,
                f.content_id, scan_seed)


def make_arrivals(files, seed=152, resend_rate=0.07):
    """Arrivals in order, with resends: 60% are the identical file sent
    again, 40% are the same paper scanned or faxed again."""
    r = random.Random(seed)
    out = []
    for f in files:
        out.append((f, "original"))
        if r.random() < resend_rate:
            if r.random() < 0.6:
                out.append((f, "exact_resend"))
            else:
                out.append((rescan(f, r.randint(1, 5)), "rescan"))
    return out


# ---- the stand-in OCR and layout step -------------------------------

def page_error_rate(p, engine="standin-v1"):
    """Probability that a printed word is misread, from the page's
    quality alone. A modelling assumption, not a measured engine."""
    if p.kind == "born_digital":
        return 0.0
    dpi_f = max(0.0, (300 - p.dpi) / 300)
    skew_f = min(abs(p.skew) / 4.0, 1.0)
    con_f = max(0.0, min(1.0, (0.9 - p.contrast) / 0.6))
    e = 0.012 + 0.10 * dpi_f + 0.07 * skew_f + 0.12 * con_f
    return min(0.6, e * (1.4 if engine == "mfp-firmware" else 1.0))


def _rng(p, engine):
    h = hashlib.sha256(f"{p.file_id}|{p.page_no}|{p.seed}|{engine}"
                       .encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def _corrupt(word, r):
    cs = list(word)
    i = r.randrange(len(cs))
    if r.random() < 0.8 and cs[i] in CONFUSE:
        cs[i] = CONFUSE[cs[i]]
    elif r.random() < 0.5 and len(cs) > 3:
        del cs[i]
    else:
        cs[i] = r.choice("aeiouxzq")
    return "".join(cs)


def truth_words(p):
    """Every printed word with its box: the answer key."""
    out = []
    for l in p.lines:
        toks = l.text.split(" ")
        toks = [t for t in toks if t]
        x0, y0, x1, y1 = l.box
        step = (x1 - x0) / max(1, sum(len(t) + 1 for t in toks))
        x = x0
        for t in toks:
            w = step * len(t)
            out.append(Word(t, (x, y0, x + w, y1), None, l.style))
            x += step * (len(t) + 1)
    return out


_CACHE = {}


def ocr_page(p, engine="standin-v1", fix_rotation=False):
    """Cached: the stand-in is a pure function of the page."""
    key = (p.file_id, p.page_no, p.seed, p.kind, engine, fix_rotation)
    if key not in _CACHE:
        _CACHE[key] = _ocr_page(p, engine, fix_rotation)
    return _CACHE[key]


def _ocr_page(p, engine, fix_rotation):
    """Read a page. Born-digital pages have no OCR to do: their words
    come straight from the file. Everything else is read with errors."""
    tw = truth_words(p)
    if p.kind == "born_digital" and engine != "force":
        return OcrPage([Word(w.text, w.box, None) for w in tw],
                       "text-layer", "1")
    r = _rng(p, engine)
    e = page_error_rate(p, engine)
    if p.rotation and not fix_rotation:
        e = 0.93               # read upside down: almost every word
    words = []
    for w, ln in _with_lines(p, tw):
        pe = e + (0.30 if ln.style == "hw" else 0.0)
        pe += 0.25 if ln.style == "stamp" else 0.0
        bad = r.random() < min(0.9, pe)
        text = _corrupt(w.text, r) if bad else w.text
        digit = any(c.isdigit() for c in w.text)
        sure = r.random() < (0.30 if digit else 0.10)
        if bad and not sure:
            c = 0.55 - 0.5 * e + r.gauss(0, 0.12)
        else:
            c = 0.96 - 0.1 * e + r.gauss(0, 0.03)
        if engine == "mfp-firmware":
            c = None
        words.append(Word(text, w.box,
                          None if c is None
                          else round(max(0.05, min(0.995, c)), 3),
                          w.style))
    return OcrPage(words, engine, "1")


def _with_lines(p, tw):
    i = 0
    for l in p.lines:
        n = len([t for t in l.text.split(" ") if t])
        for w in tw[i:i + n]:
            yield w, l
        i += n


def text_layer(p):
    """What the file itself carries as text: exact for born-digital
    pages, an MFP firmware's guess for scans (which can be empty or
    junk), nothing for an image-only page."""
    if p.kind == "born_digital":
        return ocr_page(p)
    if p.kind == "image_only":
        return None
    r = _rng(p, "layer-state")
    roll = r.random()
    if roll < 0.06:
        return OcrPage([], "mfp-firmware", "1")
    if roll < 0.14:
        tw = truth_words(p)
        return OcrPage([Word("".join(r.choice("#%~|^") for _ in range(
            len(w.text))), w.box) for w in tw], "mfp-firmware", "1")
    return ocr_page(p, "mfp-firmware")


def reading_order(words, tol=6.0):
    """Group words into lines by their boxes, top to bottom then left
    to right, and return one string per line."""
    ws = sorted(words, key=lambda w: (w.box[1], w.box[0]))
    lines, cur, y = [], [], None
    for w in ws:
        if y is None or abs(w.box[1] - y) <= tol:
            cur.append(w)
            y = w.box[1] if y is None else y
        else:
            lines.append(cur)
            cur, y = [w], w.box[1]
    if cur:
        lines.append(cur)
    return [" ".join(w.text for w in sorted(l, key=lambda w: w.box[0]))
            for l in lines]


def norm(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())
