"""Chapter 20: a scrub that removed the join key, and what followed.

A synthetic month of scanned dock documents (21 December 2026 to
20 January 2027): a proof of delivery and a delivery receipt for every
order, and a customs entry for half of them. Each carries the order
reference that the order table keys, the customer's purchase order and
the personal data of Chapters 17 and 19 (a receiver's name and
telephone number, a driver's name and licence, an importer's tax
number). Three scrub policies are applied to the same text:

  B   Chapter 17's final patterns and a name rule, in miniature.
  B2  B with fuzzy digits and a recall-tuned numeric-identifier rule,
      written to catch damaged importer tax numbers.
  B3  B2 with a protected key: a reference or purchase order found in
      the order table is replaced by a keyed token, not removed.

A stand-in vendor reader takes the fields from the scrubbed text. When
it finds no reference it falls back to the consignee and the delivery
date, as the vendor's anchor recovery did for smudged scans. No model
is called; every rate is an assumption (configs/ch20.yaml).
"""
import datetime as dt
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import detect as D
from . import mailthreads as MT
from . import personal as PE
from . import versions as V
from .fixtures import CUSTOMERS

START = dt.date(2026, 12, 21)          # policy B2 goes live (Monday)
DAYS = 31                              # to Wednesday 20 January 2027
RATES = dict(orders=16000, sites=6000, site_skew=200, named_share=0.45,
             customs=0.5, smudge=0.015, split=0.06, tax_damage=0.15,
             phone=0.9, licence=0.8)
FUZZ = D.FUZZ
NUMERIC = re.compile(r"(?<![0-9A-Za-z])(?:" + FUZZ + r"{2}[- ]?)?" +
                     FUZZ + r"{7,9}(?![0-9A-Za-z])")
REF = re.compile(r"\bWB-(\d{3}) ?(\d{4})\b")
PO = re.compile(r"\bPO-\d{7}\b")
TOKEN = re.compile(r"\b(WBK|POK)-[0-9a-f]{10}\b")
BOX = "#####"
TYPES = ("pod", "receipt", "customs")


@dataclass
class Order:
    ref: str
    po: str
    customer: str
    site: str
    day: dt.date
    pallets: int
    amount: int


@dataclass
class Doc:
    did: str
    dtype: str
    order: Order
    lines: list                 # list of lists of word strings
    ref_form: str = "clean"     # clean | split | smudged
    tax: str = ""               # the tax number as printed, if any


class W:
    """A word as Chapter 17's detectors expect it."""
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


def _sites(r):
    named = int(RATES["sites"] * RATES["named_share"])
    out = []
    for i in range(RATES["sites"]):
        if i < named:
            c = CUSTOMERS[i % len(CUSTOMERS)]
        else:
            c = f"Account {6 + (i - named) % 295:03d}"
        out.append((c, f"{c} {PE.CITIES[i % 5]} Store {1000 + i}"))
    r.shuffle(out)
    return out


def make_orders(seed=200):
    r = random.Random(seed)
    sites = _sites(r)
    w = [1 / (i + RATES["site_skew"]) for i in range(len(sites))]
    refs = MT.order_refs(RATES["orders"], seed)
    r.shuffle(refs)
    out = []
    for k, ref in enumerate(refs):
        c, s = r.choices(sites, w)[0]
        day = START + dt.timedelta(days=k * DAYS // len(refs))
        out.append(Order(ref, f"PO-{r.randint(1000000, 9999999)}", c, s,
                         day, r.randint(1, 26), r.randint(6, 48) * 100))
    return out


def _ref_text(ref, r):
    x = r.random()
    if x < RATES["smudge"]:
        return [ref[:5] + "##" + ref[7:]], "smudged"
    if x < RATES["smudge"] + RATES["split"]:
        return [ref[:6], ref[6:]], "split"
    return [ref], "clean"


def _tax(r):
    t = f"{r.randint(10, 98)}-{r.randint(1000000, 9999999)}"
    if r.random() < RATES["tax_damage"]:
        k = r.randrange(3)
        t = (t.replace("-", " ", 1) if k == 0 else t.replace("-", "")
             if k == 1 else t[0] + "G" + t[2:] if t[1] == "6" else
             t[:3] + "l" + t[4:] if t[3] == "1" else t.replace("-", ""))
    return t


def make_docs(orders, seed=201):
    r = random.Random(seed)
    ppl = PE.make_people(400, seed=202)
    docs, n = [], 0
    for o in orders:
        recv, drv = r.choice(ppl), r.choice(ppl)
        kinds = ["pod", "receipt"] + (["customs"] if r.random() <
                                      RATES["customs"] else [])
        for t in kinds:
            n += 1
            rw, form = _ref_text(o.ref, r)
            iso = o.day.isoformat()
            if t == "pod":
                ls = [["PROOF", "OF", "DELIVERY", f"POD-{n:06d}"],
                      ["Order", "ref"] + rw, ["Customer", "PO", o.po],
                      ["Consignee"] + o.site.split(),
                      ["Delivered", iso, "Pallets", str(o.pallets)],
                      ["Received", "by", recv.first, recv.last] +
                      ([recv.phone] if r.random() < RATES["phone"]
                       else [])]
                docs.append(Doc(f"POD-{n:06d}", t, o, ls, form))
            elif t == "receipt":
                ls = [["DELIVERY", "RECEIPT", f"DR-{n:06d}"],
                      ["Order", "ref"] + rw,
                      ["Consignee"] + o.site.split(),
                      ["Date", iso, "Pallets", str(o.pallets)],
                      ["Driver", drv.first, drv.last] +
                      (["Licence", drv.licence] if r.random() <
                       RATES["licence"] else [])]
                docs.append(Doc(f"DR-{n:06d}", t, o, ls, form))
            else:
                tx = _tax(r)
                ls = [["CUSTOMS", "ENTRY", f"EN-{n:06d}"],
                      ["Order", "ref"] + rw, ["Customer", "PO", o.po],
                      ["Importer"] + o.customer.split(),
                      ["Importer", "tax", "no."] + tx.split(),
                      ["Date", iso]]
                docs.append(Doc(f"EN-{n:06d}", t, o, ls, form, tx))
    days = defaultdict(list)
    for d in docs:
        days[d.order.day].append(d)
    out = []
    for day in sorted(days):
        b = days[day]
        r.shuffle(b)
        out += b
    return out


# ---------------------------------------------------------------- scrub
POLICY_B = dict(patterns="strict", fuzzy=False, names="cue",
                numeric=False, protect=False)
POLICY_B2 = dict(POLICY_B, patterns="loose", fuzzy=True, numeric=True)
POLICY_B3 = dict(POLICY_B2, protect=True)
POLICIES = {"B": POLICY_B, "B2": POLICY_B2, "B3": POLICY_B3}


def _lines(doc):
    out, base = [], 0
    for ws in doc.lines:
        out.append((base, [W(t) for t in ws]))
        base += len(ws)
    return out


def flags(doc, pol):
    """{word index: type} for one document under one policy."""
    ls = _lines(doc)
    fl = D.patterns(ls, strict=pol["patterns"] == "strict",
                    fuzzy=pol["fuzzy"], home_only=True)
    for base, ws in ls:
        txt = [w.text for w in ws]
        for cue, k in (("by", 2), ("Driver", 2)):
            if cue in txt:
                i = txt.index(cue)
                for j in range(i + 1, min(i + 1 + k, len(ws))):
                    fl.setdefault(base + j, "name")
        if pol["numeric"]:
            text = " ".join(txt)
            sp = D._spans(ws)
            for m in NUMERIC.finditer(text):
                D._mark(fl, base, sp, m.start(), m.end(), "number")
    return fl


def token(value, key=V.KEY):
    kind = "WBK" if value.startswith("WB-") else "POK"
    return f"{kind}-{V.content_id(value, 'key', key)[:10]}"


def scrub(doc, pol, keys=frozenset()):
    """The page as it leaves: flagged words become a box; under a
    protecting policy a flagged reference or purchase order that the
    order table knows becomes its keyed token instead."""
    fl = flags(doc, pol)
    out, k = [], 0
    for ws in doc.lines:
        row = []
        for t in ws:
            if k in fl:
                if pol["protect"] and t in keys:
                    row.append(token(t))
                else:
                    row.append(BOX)
            else:
                row.append(t)
            k += 1
        out.append(row)
    return out


def text(lines):
    return "\n".join(" ".join(ws) for ws in lines)


def keyed(doc):
    """Could a reader find the reference on the page as it arrived?"""
    m = REF.search(text(doc.lines))
    return bool(m) and "WB-" + m.group(1) + m.group(2) == doc.order.ref


def key_survives(doc, lines):
    """Does the reference the page arrived with reach the reader, as
    itself or as its token?"""
    t = text(lines)
    m = REF.search(t)
    if m and "WB-" + m.group(1) + m.group(2) == doc.order.ref:
        return True
    return token(doc.order.ref) in t


def removed(doc, pol):
    """What the policy removed, by the answer key: personal values
    and business keys, counted in words."""
    fl = flags(doc, pol)
    words = [t for ws in doc.lines for t in ws]
    tax = set(doc.tax.split())
    got = Counter()
    for i, typ in fl.items():
        w = words[i]
        got["reference" if w.startswith("WB-") else
            "purchase order" if PO.fullmatch(w) else
            "tax number" if w in tax else typ] += 1
    return got


# --------------------------------------------------------------- reader
@dataclass
class Extract:
    did: str
    dtype: str
    ref: str = None          # order reference as read or recovered
    path: str = "read"       # read, token, recovered, inferred, none
    po: str = None
    party: str = None        # consignee site, or importer for customs
    day: str = None
    pallets: int = None


def read(did, dtype, lines):
    """The stand-in vendor reader: fields from the scrubbed text."""
    t = text(lines)
    ex = Extract(did, dtype)
    m = REF.search(t)
    tk = re.search(r"\bWBK-[0-9a-f]{10}\b", t)
    if m:
        ex.ref = "WB-" + m.group(1) + m.group(2)
    elif tk:
        ex.ref, ex.path = tk.group(0), "token"
    else:
        ex.path = "none"
    p = PO.search(t) or re.search(r"\bPOK-[0-9a-f]{10}\b", t)
    ex.po = p.group(0) if p else None
    for ws in lines:
        if ws and ws[0] in ("Consignee", "Importer") and \
                ws[1] not in ("tax",):
            ex.party = " ".join(ws[1:])
        if ws and ws[0] in ("Delivered", "Date"):
            ex.day = ws[1]
            if "Pallets" in ws:
                ex.pallets = int(ws[ws.index("Pallets") + 1])
    return ex


def party_of(o, dtype):
    return o.customer if dtype == "customs" else o.site


def recover(exs, orders, fallback="all"):
    """The vendor's anchor recovery, in the order documents arrived:
    a document with no reference takes the only order for its party
    and day, or, when there are several, the first that has no
    document of its type yet. Its status is 'matched' either way.
    fallback: 'all' (the vendor's default), 'unique' (only the single
    candidate) or 'off'."""
    idx = defaultdict(list)
    for o in orders:
        idx[(o.site, o.day.isoformat())].append(o)
        idx[(o.customer, o.day.isoformat())].append(o)
    taken = set()
    for ex in exs:
        if ex.ref and ex.path in ("read", "token"):
            taken.add((ex.ref, ex.dtype))
    for ex in exs:
        if ex.ref or fallback == "off":
            continue
        cands = sorted(idx.get((ex.party, ex.day), []),
                       key=lambda o: o.ref)
        free = [o for o in cands if (o.ref, ex.dtype) not in taken]
        if len(cands) == 1:
            ex.ref, ex.path = cands[0].ref, "recovered"
        elif free and fallback == "all":
            ex.ref, ex.path = free[0].ref, "inferred"
        if ex.ref:
            taken.add((ex.ref, ex.dtype))
    return exs


# ------------------------------------------------------------ validate
def check(ex, by_ref, by_token=None):
    """Chapter 16's record checks in miniature: one reason or 'pass'."""
    ref = ex.ref
    if ref and by_token and ref in by_token:
        ref = by_token[ref]
    if not ref:
        return "no_record_anchor"
    o = by_ref.get(ref)
    if o is None:
        return "not_in_record"
    po = ex.po
    if po and by_token and po in by_token:
        po = by_token[po]
    bad = (ex.party != party_of(o, ex.dtype)
           or ex.day != o.day.isoformat()
           or (ex.pallets is not None and ex.pallets != o.pallets)
           or (po is not None and po != o.po))
    return "record_mismatch" if bad else "pass"


def true_ref(ex, by_token=None):
    r = ex.ref
    if r and by_token and r in by_token:
        r = by_token[r]
    return r


# ------------------------------------------------------------- the run
_C = {}


def month():
    if "m" not in _C:
        orders = make_orders()
        _C["m"] = (orders, make_docs(orders))
    return _C["m"]


def run(pol_name, fallback="all"):
    """Scrub, read, recover and check the month under one policy."""
    key = (pol_name, fallback)
    if key in _C:
        return _C[key]
    orders, docs = month()
    pol = POLICIES[pol_name]
    keys = frozenset(o.ref for o in orders) | frozenset(o.po
                                                        for o in orders)
    by_ref = {o.ref: o for o in orders}
    by_token = {token(k): k for k in keys} if pol["protect"] else None
    pages = [scrub(d, pol, keys) for d in docs]
    exs = [read(d.did, d.dtype, p) for d, p in zip(docs, pages)]
    for x in exs:                      # Westbrook resolves its tokens
        if by_token and x.ref in by_token:
            x.ref = by_token[x.ref]
        if by_token and x.po in by_token:
            x.po = by_token[x.po]
    recover(exs, orders, fallback)
    verdict = [check(x, by_ref) for x in exs]
    _C[key] = dict(docs=docs, pages=pages, exs=exs, verdict=verdict,
                   by_ref=by_ref, by_token=by_token, orders=orders)
    return _C[key]


def right(R):
    """Was each document attached to its own order?"""
    return [true_ref(x, R["by_token"]) == d.order.ref
            for d, x in zip(R["docs"], R["exs"])]


def summary_by_customer(R, dtype="pod"):
    """The table that looked complete: documents attached to an order,
    by customer, against orders delivered."""
    want, got = Counter(), Counter()
    for o in R["orders"]:
        want[o.customer if not o.customer.startswith("Account")
             else "other accounts"] += 1
    for d, x in zip(R["docs"], R["exs"]):
        if d.dtype != dtype or not x.ref:
            continue
        o = R["by_ref"][true_ref(x, R["by_token"])]
        got[o.customer if not o.customer.startswith("Account")
            else "other accounts"] += 1
    return want, got


def order_grain(R, dtype="pod"):
    """Orders by what their attached proof of delivery says."""
    att = defaultdict(list)
    for d, x, ok in zip(R["docs"], R["exs"], right(R)):
        if d.dtype == dtype and x.ref:
            att[true_ref(x, R["by_token"])].append(ok)
    c = Counter()
    for o in R["orders"]:
        a = att.get(o.ref, [])
        c["none" if not a else "two or more" if len(a) > 1 else
          "its own" if a[0] else "another order's"] += 1
    return c


def billing(R):
    """Invoices released: orders whose own proof of delivery is attached
    and passed the checks. Held: the rest, with their value."""
    ok = set()
    for d, x, v in zip(R["docs"], R["exs"], R["verdict"]):
        if d.dtype == "pod" and v == "pass":
            ok.add(true_ref(x, R["by_token"]))
    held = [o for o in R["orders"] if o.ref not in ok]
    return len(held), sum(o.amount for o in held)


def daily(R):
    """Per day: key survival, fallback share, mismatch share."""
    rows = defaultdict(Counter)
    for d, p, x, v in zip(R["docs"], R["pages"], R["exs"],
                          R["verdict"]):
        c = rows[d.order.day]
        c["docs"] += 1
        k = keyed(d)
        c["keyed"] += k
        c["kept"] += k and key_survives(d, p)
        c["removed"] += sum(w == BOX for ws in p for w in ws)
        c["fallback"] += x.path in ("recovered", "inferred")
        c["mismatch"] += v == "record_mismatch"
        c["held"] += v != "pass"
    return [(day, rows[day]) for day in sorted(rows)]


def provenance(R, pol_name, store=None):
    """Chapter 18's record for the month: arrived, scrubbed (with the
    policy hash and a count of words removed) and the value read."""
    st = store or V.ProvStore()
    h = V.policy_hash(POLICIES[pol_name])
    for d, p, x in zip(R["docs"], R["pages"], R["exs"]):
        a = st.entity("arrived", text(d.lines), d.did)
        day = d.order.day.isoformat()
        sc = st.activity("scrub", f"scrub@{pol_name}", h, day)
        s = st.entity("scrubbed", text(p), d.did,
                      removed=sum(w == BOX for ws in p for w in ws))
        st.record(sc, [a], [s])
        rd = st.activity("read", "reader@vendor-standin", "", day)
        v = st.entity("value", f"{d.did}|ref|{x.ref}|{x.path}", d.did,
                      key=V.KEY)
        st.record(rd, [s], [v])
    return st
