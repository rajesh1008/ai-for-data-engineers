"""Chapter 16: field validation against structure, the record and a
second reading, and the verdict a person can read.

Every check returns reasons, never a bare boolean: a value that is
held is held for a reason with an owner. The layers can be switched
on one at a time, which is how the chapter's ladder is built.
"""
import datetime as dt
import random
import re
from dataclasses import dataclass, field

from . import extraction as X
from . import intake as I
from . import pagecorpus as P
from .fixtures import CARRIERS, CUSTOMERS

SCHEMA = {   # a JSON Schema subset: type, pattern, enum, min and max
    "doc_no": {"type": "string",
               "pattern": r"(BL\d{6}|POD-CHI11-\d{6})"},
    "shipment": {"type": "string", "pattern": r"WB-2026-\d{6}"},
    "customer_po": {"type": "string", "pattern": r"PO-\d{7}"},
    "consignee": {"type": "string", "enum": CUSTOMERS},
    "customer": {"type": "string", "enum": CUSTOMERS},
    "importer": {"type": "string", "enum": CUSTOMERS},
    "carrier": {"type": "string", "enum": CARRIERS},
    "pieces": {"type": "integer", "minimum": 1, "maximum": 99},
    "weight": {"type": "integer", "minimum": 100, "maximum": 45000},
    "received_by": {"type": "string",
                    "pattern": r"[A-Z]\. [A-Z][a-z]+"},
    "delivery_date": {"type": "date"},
    "ref": {"type": "string", "pattern": r"RC\d{6}"},
    "bl_ref": {"type": "string", "pattern": r"BL\d{6}"},
    "rate": {"type": "number", "minimum": 100, "maximum": 9000},
    "invoice_no": {"type": "string", "pattern": r"IN\d{6}"},
    "amount_due": {"type": "number", "minimum": 100, "maximum": 20000},
    "entry_no": {"type": "string", "pattern": r"EN\d{6}"},
    "container": {"type": "string", "pattern": r"[A-Z]{3}U\d{7}"},
    "entered_value": {"type": "number", "minimum": 1000,
                      "maximum": 200000},
}


def resolve_date(text, recorded=None, customer=None):
    """(date or None, how). The record settles a two-way reading when
    it has a date; failing that, the dock's convention does."""
    c = date_candidates(text)
    if not c:
        return None, "unreadable"
    if len(c) == 1:
        return c[0], "unambiguous"
    if recorded is not None:
        near = [x for x in c if abs((x - recorded).days) <= 1]
        return (near[0], "record") if len(near) == 1 else (None, "held")
    return (c[1] if customer in X.DMY_CUSTOMERS else c[0]), "convention"


def to_number(s):
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def schema_errors(name, value, schema=SCHEMA):
    """Reasons a value breaks its field's schema (empty list: valid)."""
    sp = schema.get(name)
    if sp is None:
        return []
    t = sp["type"]
    if t == "date":
        return [] if date_candidates(value) else ["bad_format"]
    if t in ("integer", "number"):
        n = to_number(value)
        if n is None or (t == "integer" and n != int(n)):
            return ["bad_format"]
        if n < sp["minimum"] or n > sp["maximum"]:
            return ["out_of_range"]
        return []
    if "enum" in sp and value not in sp["enum"]:
        return ["bad_format"]
    if "pattern" in sp and not re.fullmatch(sp["pattern"], value):
        return ["bad_format"]
    return []


def structure_errors(name, value):
    """The schema, then what a schema cannot say: a check digit."""
    errs = schema_errors(name, value)
    if not errs and name == "container" and not X.iso6346_ok(value):
        errs = ["bad_check_digit"]
    return errs


# ---- dates ----------------------------------------------------------

MONTHS = {m: i + 1 for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split())}


def date_candidates(text):
    """Every calendar date the text can mean, month-first reading
    first (one date, or two when the day and month can swap)."""
    t = text.strip().lower()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", t)
    out = []
    try:
        if m:
            out.append(dt.date(int(m[1]), int(m[2]), int(m[3])))
        elif (m := re.fullmatch(r"(\d{1,2}) ([a-z]{3}) (\d{2})", t)) \
                and m[2] in MONTHS:
            out.append(dt.date(2000 + int(m[3]), MONTHS[m[2]],
                               int(m[1])))
        elif (m := re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{2})",
                                t)):
            a, b, y = int(m[1]), int(m[2]), 2000 + int(m[3])
            for mo, d in ((a, b), (b, a)):
                try:
                    c = dt.date(y, mo, d)
                    if c not in out:
                        out.append(c)
                except ValueError:
                    pass
    except ValueError:
        return []
    return out


# ---- checks against the record --------------------------------------

def record_errors(doc, name, value, rec):
    """(reasons, anchored): does the record agree, and was there a
    record to ask. Anchored is False when the value's order is
    unknown, which is a hold and not a pass."""
    d = doc.fields
    ship = d.get("shipment")
    if name == "shipment":
        return ([] if value in rec.orders else ["not_in_record"],
                value in rec.orders)
    if name in ("customer_po", "consignee", "customer", "carrier",
                "pieces", "weight", "delivery_date"):
        o = rec.orders.get(ship.value) if ship else None
        if o is None:
            return [], False
        want = {"customer_po": o.po, "consignee": o.customer,
                "customer": o.customer, "carrier": o.carrier,
                "pieces": o.pieces, "weight": o.weight}.get(name)
        if name == "delivery_date":
            if o.delivered is None:
                return [], False
            ok = any(abs((x - o.delivered).days) <= 1
                     for x in date_candidates(value))
            return ([] if ok else ["record_mismatch"], True)
        if want is None:
            return [], False
        got = value
        if name in ("pieces", "weight"):
            n = to_number(value)
            if n is None:
                return ["record_mismatch"], True
            ok = n == want if name == "pieces" else \
                abs(n - want) <= 0.02 * want
            return ([] if ok else ["record_mismatch"], True)
        return ([] if got == want else ["record_mismatch"], True)
    if name == "bl_ref":
        ok = value in rec.loads
        return ([] if ok else ["not_in_record"], ok)
    if name == "rate":
        l = rec.loads.get(d["bl_ref"].value) if "bl_ref" in d else None
        if l is None:
            return [], False
        n = to_number(value)
        return ([] if n == l[1] else ["record_mismatch"], True)
    if name == "received_by":
        return ([] if value in X.RECEIVERS else ["not_in_record"],
                value in X.RECEIVERS)
    if name == "invoice_no":
        ok = value in rec.billing
        return ([] if ok else ["not_in_record"], ok)
    if name == "amount_due":
        b = rec.billing.get(d["invoice_no"].value) \
            if "invoice_no" in d else None
        if b is None:
            return [], False
        return ([] if to_number(value) == b[2] else ["record_mismatch"],
                True)
    return [], False


# ---- the verdict ----------------------------------------------------

# "conf" can be added to the layers; the final policy leaves it out
LAYERS = ("address", "format", "record", "second")
FREE = ("doc_no", "ref", "invoice_no", "entry_no", "container",
        "entered_value", "importer", "received_by")


@dataclass
class Verdict:
    name: str
    status: str              # accept | hold | refuse
    reasons: list = field(default_factory=list)
    route: str = "accept"    # accept|reread|exception|review
    right: bool = False      # answer key
    present_in_truth: bool = True
    defect: str = ""
    value: str = ""          # the value the verdict is about
    notes: list = field(default_factory=list)


def second_value(doc, fd, corr=0.0):
    """Read the same box again with another engine. `corr` is the
    share of the first reader's wrong reads that the second repeats
    (an assumption: real engines make some of the same mistakes)."""
    o2, _ = X.slip_read(doc.page, "standin-v2")
    s = "".join(w.text for w in I.words_in_box(o2, fd.ref.box))
    if corr and not X.is_right(fd, doc.truth):
        u = random.Random(f"{doc.doc_id}|{fd.name}|corr").random()
        if u < corr:
            return fd.value
    return s


def _checks(doc, name, value, rec, layers):
    """Reasons the value fails on structure and on the record."""
    reasons, anchored = [], True
    if "format" in layers:
        reasons += structure_errors(name, value)
    if "record" in layers and not reasons:
        errs, anchored = record_errors(doc, name, value, rec)
        reasons += errs
        if not errs and not anchored and name not in FREE:
            reasons.append("no_record_anchor")
    return reasons, anchored


def judge(doc, fd, pages, rec, layers=LAYERS, conf_min=0.90, corr=0.0,
          adjudicate=False):
    """Run the enabled layers on one field and name where it goes."""
    reasons, route, notes, value = [], "accept", [], fd.value
    if "address" in layers:
        why = I.check_ref(fd.ref, pages)
        if why is None and doc.page.page_no != fd.ref.page_no:
            why = "outside_document"
        if why:
            reasons.append(why)
            route = "refuse"
    own, anchored = _checks(doc, fd.name, value, rec, layers)
    if "conf" in layers and fd.conf < conf_min:
        own = own + ["low_confidence"]
    disagree = False
    if "second" in layers and fd.name in X.MATTER and \
            doc.page.kind != "born_digital":
        s = second_value(doc, fd, corr)
        disagree = P.norm(s) != P.norm(fd.value)
    if disagree and adjudicate and route != "refuse" and \
            "record" in layers and fd.name not in FREE:
        alt, _ = _checks(doc, fd.name, s, rec, layers)
        if not own and alt:
            notes.append("adjudicated: first reading passes the "
                         "record, second does not")
            disagree = False
        elif own and not alt:
            value, own, disagree = s, [], False
            notes.append("adjudicated: second reading passes the "
                         "record, first does not")
    reasons += own
    if disagree:
        reasons.append("readers_disagree")
    if route != "refuse" and reasons:
        sev = set(reasons)
        if sev & {"not_in_record", "no_record_anchor"}:
            route = "review"
        if sev & {"bad_format", "out_of_range", "bad_check_digit",
                  "low_confidence", "readers_disagree"}:
            route = "reread"
        if "record_mismatch" in sev and route == "accept":
            route = "exception"
    truth = doc.truth.get(fd.name)
    right = truth is not None and P.norm(value) == P.norm(truth) and \
        not (fd.name == "customer_po" and
             rec.fault.get(doc.truth.get("shipment")) == "paper")
    return Verdict(fd.name, "accept" if not reasons else (
        "refuse" if route == "refuse" else "hold"), reasons, route,
        right, fd.name in doc.truth, fd.defect, value, notes)


ANCHORED = ("customer_po", "consignee", "customer", "carrier")


def validate_docs(docs, rec, layers=LAYERS, conf_min=0.90, corr=0.0,
                  adjudicate=False):
    """Verdicts for every field. With the record layer on, a document
    whose identifying fields disagree with the order its shipment
    names cannot vouch for that shipment either."""
    pages = X.page_map(docs)
    out = []
    for d in docs:
        vs = {name: judge(d, d.fields[name], pages, rec, layers,
                          conf_min, corr, adjudicate)
              for name in sorted(d.fields)}
        s = vs.get("shipment")
        if "record" in layers and s and s.status == "accept" and any(
                "record_mismatch" in vs[n].reasons
                for n in ANCHORED if n in vs):
            s.status, s.route = "hold", "review"
            s.reasons.append("anchor_conflict")
        out += [(d, vs[n]) for n in sorted(vs)]
    return out


# ---- audit and money -------------------------------------------

def upper_bound(errors, n, alpha=0.05):
    """One-sided exact (Clopper-Pearson) upper bound on an error rate
    after `errors` wrong values in a sample of `n`."""
    from math import comb

    def cdf(p):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i)
                   for i in range(errors + 1))
    lo, hi = errors / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > alpha else (lo, mid)
    return hi


def hours(fields, seconds):
    return fields * seconds / 3600
