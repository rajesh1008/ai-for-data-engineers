"""Chapter 16: schema-guided extraction (a stand-in) and its answer key.

The extractor reads the words a page already has (Chapter 15's
`read_page`), finds each field by the label that precedes it and
returns a value with the address Chapter 15 defined. It is a stand-in:
it makes the errors that OCR makes, and three more that the 2026
document-extraction papers describe (a label confused with its
neighbour, a header value copied into an absent field, a value taken
from another document in the same file). The rates of those three are
assumptions. No model is called.
"""
import datetime as dt
import random
import re
from dataclasses import dataclass, field, replace

from . import intake as I
from . import pagecorpus as P

TYPES = ("bill_of_lading", "proof_of_delivery", "rate_confirmation",
         "invoice", "customs_entry")
# (field, label word before the value, tokens to take, a word that
# must be on the same line, or None)
SPEC = {
    "bill_of_lading": [
        ("doc_no", "No.", 1, None), ("shipment", "Shipment", 1, None),
        ("customer_po", "PO", 1, None),
        ("consignee", "Consignee:", "rest", None),
        ("carrier", "Carrier:", "rest", None),
        ("pieces", "Pieces:", 1, None), ("weight", "Weight:", 1, None)],
    "proof_of_delivery": [
        ("doc_no", None, 1, None), ("shipment", "Shipment", 1, None),
        ("customer", "Customer:", "rest", None),
        ("customer_po", "PO", 1, None), ("pieces", "Pieces:", 1, None),
        ("received_by", "by:", "name", None),
        ("delivery_date", "Date:", "rest", None)],
    "rate_confirmation": [
        ("ref", "Ref", 1, None), ("bl_ref", "lading:", 1, None),
        ("carrier", "Carrier:", "rest", None),
        ("rate", "USD", 1, "LINEHAUL"),
        ("shipment", "Shipment", 1, None)],
    "invoice": [
        ("invoice_no", "No.", 1, None),
        ("customer", "to:", "rest", None),
        ("shipment", "Shipment", 1, None),
        ("amount_due", "USD", 1, "DUE")],
    "customs_entry": [
        ("entry_no", "Entry", 1, None),
        ("importer", "record:", "rest", None),
        ("container", "Container:", 1, None),
        ("entered_value", "USD", 1, "ENTERED")],
}
# fields whose wrong value costs money or breaks a join
MATTER = {"doc_no", "shipment", "customer_po", "bl_ref", "container",
          "amount_due", "rate", "weight", "pieces", "delivery_date",
          "invoice_no", "ref", "entry_no", "entered_value",
          "received_by"}
RECEIVERS = ["M. Tremblay", "R. Okafor", "S. Haldane", "L. Voss",
             "T. Marek"]
DMY_CUSTOMERS = {"Corrigan Tools", "Verity Pharma"}   # dock convention
OWNERS = ["ZXQU", "QTRU", "VBNU", "KLWU"]           # invented
RATES = dict(swap_ref=0.04, header_fill=0.5, cross_doc=0.04)  # assumed
SLIP = 0.6    # digit-for-digit slips as a share of the word error rate
SURE = 0.3    # share of slips the reader is confident about (assumed)


# ---- ISO 6346 and GS1 check digits (R431, R432) ---------------------

def _iso_values():
    v, n = {}, 10
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if n % 11 == 0:
            n += 1
        v[c] = n
        n += 1
    return v


ISO_VALUE = _iso_values()


def iso6346_check(body):
    """Check digit for the first ten characters of a container."""
    s = sum((ISO_VALUE[c] if c.isalpha() else int(c)) * 2 ** i
            for i, c in enumerate(body))
    return (s % 11) % 10


def iso6346_ok(num):
    return bool(re.fullmatch(r"[A-Z]{3}[UJZ]\d{7}", num)) and \
        iso6346_check(num[:10]) == int(num[10])


def gs1_check(body):
    """GS1 mod-10 check digit for a digit string without it (SSCC,
    GTIN): weights 3 and 1, starting with 3 at the right-hand end."""
    s = sum(int(c) * (3 if i % 2 == 0 else 1)
            for i, c in enumerate(reversed(body)))
    return (10 - s % 10) % 10


def make_container(r):
    body = r.choice(OWNERS) + f"{r.randint(0, 999999):06d}"
    return body + str(iso6346_check(body))


# ---- the page as this chapter's fixture sees it ----------------------

def receipt(p):
    """What the receiver wrote on a proof: (true date, text written).
    Chapter 15's generator printed one date on every proof; here the
    receivers write their own, in their dock's convention."""
    r = random.Random(p.seed * 31 + 7)
    d = dt.date(2026, 3, 2) + dt.timedelta(days=r.randint(0, 25))
    cust = next((l.text.split("Customer: ")[1] for l in p.lines
                 if "Customer: " in l.text), "")
    dmy = cust in DMY_CUSTOMERS and r.random() < 0.9
    form = r.choices(["num", "dot", "name", "iso"], [50, 15, 25, 10])[0]
    a, b = (d.day, d.month) if dmy else (d.month, d.day)
    if form == "num":
        text = f"{a:02d}/{b:02d}/26"
    elif form == "dot":
        text = f"{a}.{b}.26"
    elif form == "name":
        text = f"{d.day} {d.strftime('%b')} 26"
    else:
        text = d.isoformat()
    return d, text, r.choice(RECEIVERS)


def page_view(p):
    """The page with this chapter's fields added: a dated receipt on
    each full proof of delivery and a container on each customs
    entry. A new object, so that Chapter 15's cached reads of the
    original are untouched."""
    lines = list(p.lines)
    if p.doc_type == "proof_of_delivery":
        for i, l in enumerate(lines):
            if l.style == "hw":
                _, text, who = receipt(p)
                lines[i] = P.Line(f"Received by: {who}  Date: {text}",
                                  l.box, "hw")
    elif p.doc_type == "customs_entry":
        r = random.Random(p.seed * 17 + 3)
        lines.append(P._line(6, f"Container: {make_container(r)}"))
    return replace(p, file_id=p.file_id + "#16", lines=lines)


_SLIPS = {}


def slip_read(p, engine="standin-v1"):
    """Chapter 15's read plus a kind of error that read never made:
    a digit replaced by another digit. The stand-in OCR of Chapter 15
    turns digits into letters, which a format check catches; a real
    reader also writes a wrong digit that looks like a right one.
    Returns (OcrPage, path) like `read_page`."""
    key = (p.file_id, p.page_no, p.seed, p.kind, engine)
    if key in _SLIPS:
        return _SLIPS[key]
    if engine == "standin-v1":
        ocr, path = I.read_page(p)
    else:
        ocr, path = P.ocr_page(p, engine), "ocr"
    if p.kind == "born_digital" or path in ("layer", "rescan"):
        _SLIPS[key] = (ocr, path)
        return _SLIPS[key]
    r = P._rng(p, engine + "-slip")
    e = P.page_error_rate(p, engine)
    words = []
    for w in ocr.words:
        if any(c.isdigit() for c in w.text) and w.style == "print" \
                and r.random() < SLIP * e:
            idx = [i for i, c in enumerate(w.text) if c.isdigit()]
            i = r.choice(idx)
            c = r.choice([d for d in "0123456789" if d != w.text[i]])
            conf = 0.93 if r.random() < SURE else 0.55 - 0.5 * e
            w = P.Word(w.text[:i] + c + w.text[i + 1:], w.box, conf,
                       w.style)
        words.append(w)
    _SLIPS[key] = (P.OcrPage(words, ocr.engine, ocr.version), path)
    return _SLIPS[key]


def _line_groups(words, tol=6.0):
    ws = sorted(words, key=lambda w: (w.box[1], w.box[0]))
    out, cur, y = [], [], None
    for w in ws:
        if y is None or abs(w.box[1] - y) <= tol:
            cur.append(w)
            y = w.box[1] if y is None else y
        else:
            out.append(sorted(cur, key=lambda w: w.box[0]))
            cur, y = [w], w.box[1]
    if cur:
        out.append(sorted(cur, key=lambda w: w.box[0]))
    return out


def parse(words, dtype):
    """Fields by label: {name: [words]} (the value's own words)."""
    found, lines = {}, _line_groups(words)
    for name, label, take, hint in SPEC[dtype]:
        if label is None:
            if len(lines) > 1 and lines[1]:
                found[name] = lines[1][:1]
            continue
        for ln in lines[1:]:
            toks = [P.norm(w.text) for w in ln]
            if P.norm(label) not in toks or (
                    hint and hint not in toks):
                continue
            i = toks.index(P.norm(label)) + 1
            if take == "name":
                j = i
                while j < len(ln) and P.norm(ln[j].text) != "DATE":
                    j += 1
                vs = ln[i:j]
            elif take == "rest":
                vs = ln[i:]
            else:
                vs = ln[i:i + take]
            if vs:
                found[name] = vs
            break
    return found


def _union(ws):
    x0 = min(w.box[0] for w in ws)
    y0 = min(w.box[1] for w in ws)
    x1 = max(w.box[2] for w in ws)
    y1 = max(w.box[3] for w in ws)
    return I.to_norm((x0, y0, x1, y1), P.PAGE_W, P.PAGE_H, "px_tl")


@dataclass
class Field:
    name: str
    value: str
    ref: I.ValueRef
    conf: float          # 1.0 for a page's own text
    defect: str = ""     # the answer key's name for a planted fault


@dataclass
class DocExtract:
    doc_id: str
    dtype: str
    file: object
    page: object         # the chapter's page view
    path: str            # how Chapter 15 read it
    fields: dict = field(default_factory=dict)
    truth: dict = field(default_factory=dict)
    true_date: object = None


def _mk(name, ws, f, p, engine):
    confs = [w.conf for w in ws if w.conf is not None]
    c = min(confs) if confs else 1.0
    val = " ".join(w.text for w in ws)
    ref = I.ValueRef(name, val, f.sha(), p.page_no, _union(ws), engine,
                     None if not confs else c)
    return Field(name, val, ref, c)


def _first_pages(f):
    return [p for p in f.pages
            if p.doc_page == 1 and p.doc_type in TYPES]


def extract_file(f, rates=RATES, seed=162):
    """Extract the fields of every first page in a file."""
    r = random.Random(f"{seed}|{f.file_id}")
    docs = []
    for p0 in _first_pages(f):
        p = page_view(p0)
        ocr, path = slip_read(p)
        if path == "rescan":
            continue
        tw = parse(P.truth_words(p), p.doc_type)
        got = parse(ocr.words, p.doc_type)
        d = DocExtract(p.doc_id, p.doc_type, f, p, path)
        d.truth = {k: " ".join(w.text for w in v)
                   for k, v in tw.items()}
        if p.doc_type == "proof_of_delivery":
            d.true_date = receipt(p0)[0]
        for k, ws in got.items():
            d.fields[k] = _mk(k, ws, f, p, ocr.engine)
        if p.doc_type == "rate_confirmation" and "ref" in d.fields \
                and r.random() < rates["swap_ref"]:
            ref = d.fields["ref"]
            d.fields["bl_ref"] = Field("bl_ref", ref.value, replace(
                ref.ref, field="bl_ref"), ref.conf, "label_swap")
        for k in ("customer_po", "shipment"):
            absent = k not in d.truth and k in dict(
                (n, 1) for n, _, _, _ in SPEC[p.doc_type])
            first = next(iter(d.fields.values()), None)
            if absent and first and r.random() < rates["header_fill"]:
                d.fields[k] = Field(k, first.value, replace(
                    first.ref, field=k), first.conf, "header_fill")
        docs.append((p0, d, ocr))
    if len(docs) > 1:
        for i, (p0, d, ocr) in enumerate(docs):
            if "shipment" in d.fields and \
                    r.random() < rates["cross_doc"]:
                o = docs[(i + 1) % len(docs)][1]
                if "shipment" in o.fields and o.doc_id != d.doc_id:
                    s = o.fields["shipment"]
                    d.fields["shipment"] = Field(
                        "shipment", s.value, replace(
                            s.ref, field="shipment"), s.conf,
                        "cross_document")
    return [d for _, d, _ in docs]


_CACHE = {}


def extract_corpus(files, key="m"):
    if key not in _CACHE:
        _CACHE[key] = [d for f in files for d in extract_file(f)]
    return _CACHE[key]


def is_right(fd, truth):
    """Answer key: the extracted value is the page's value."""
    return fd.name in truth and P.norm(fd.value) == P.norm(
        truth[fd.name])


def page_map(docs):
    """(file_sha, page_no) -> OcrPage, as Chapter 15's `check_ref`
    wants it, for the pages these documents were read from, plus the
    other pages of the same files (the address may name any page)."""
    m = {}
    for d in docs:
        for q in d.file.pages:
            if q.doc_type in TYPES and q.doc_page == 1:
                v = page_view(q)
                o, path = slip_read(v)
                m[(d.file.sha(), q.page_no)] = o
    return m
