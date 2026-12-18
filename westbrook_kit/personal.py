"""Chapter 17: a synthetic personal-data layer on Chapter 16's pages.

Every person, number, address and address-like decoy is invented. A
`PD` is one document's page with personal lines added and an answer
key (a type and an identifier id for every printed word). The page's
file id gets a `#17` suffix so that Chapter 15 and 16 caches and pins
are untouched. Nothing here calls a model.
"""
import random
import re
from dataclasses import dataclass, field, replace

from . import extraction as X
from . import pagecorpus as P

FIRST = ["Dana", "Priya", "Marcus", "Elena", "Tomas", "Ingrid", "Omar",
         "Sofia", "Callum", "Mei", "Rafael", "Hannah", "Kofi", "Lena",
         "Dmitri", "Aisha", "Bram", "Noor", "Gideon", "Yuki", "Esme",
         "Pavel", "Imogen", "Tariq", "Wren", "Anselm", "Odile", "Reza",
         "Maren", "Joaquin", "Thea", "Luca", "Nadia", "Silas", "Ayesha",
         "Bjorn", "Carys", "Idris", "Mina", "Felix", "Greta", "Hugo",
         "Ines", "Jonas", "Kira", "Leif", "Mara", "Nico", "Orla",
         "Pia"]
LAST = ["Whitcombe", "Raman", "Oyelaran", "Castellan", "Lindqvist",
        "Haddad", "Brennick", "Okonkwo", "Vasquez", "Tanaka",
        "Pemberton", "Koval", "Adeyemi", "Fairbourne", "Mishra",
        "Sandoval", "Thornley", "Yilmaz", "Abernathy", "Zielinski",
        "Quiroga", "Halloran", "Dubois", "Eastwick", "Ferreira",
        "Galvin", "Hartnett", "Iversen", "Jankowski", "Kowalczyk",
        "Lemaire", "Marchetti", "Nakamura", "Osei", "Prescott",
        "Rasmussen", "Sorensen", "Tavares", "Underhill", "Varga",
        "Wetherby", "Xavier", "Yeung", "Zamora", "Alder", "Beckwith",
        "Calloway", "Dorrington", "Ellery", "Fitzroy"]
STAFF = ["Hollis Brandt", "Maya Ostrow", "Jun Takahashi",
         "Rosa Delacroix", "Evan Pruitt", "Salma Nasser",
         "Ward Lindgren", "Tess Okafor-Hale", "Piers Vandenberg",
         "Lucia Ferrante", "Amos Whelan", "Dina Kozak"]
STREETS = ["Alder Street", "Marlow Close", "Kestrel Road",
           "Hawthorn Way", "Linden Avenue", "Orchard Lane",
           "Briar Court", "Fenwick Drive"]
CITIES = ["Springfield", "Riverton", "Ashgrove", "Lakemont",
          "Pinehurst"]
BIZ_STREETS = ["Dock Road", "Freight Way", "Terminal Drive",
               "Depot Street"]
# business names that look like people or contain person-like words
DECOY_ORGS = ["Sterling Cold Storage", "Jordan Valley Produce",
              "Dana Quay Freight", "Marlow Cartage", "Ashford Mills",
              "Chester Pallet Works", "Wren Street Depot"]
AREA = ["312", "708", "630"]
HOUSE_STYLE = ["{a}-555-{n}", "({a}) 555-{n}", "{a}.555.{n}",
               "+1 {a} 555 {n}"]
TYPES = ("name", "address", "phone", "email", "tin", "licence", "dob")


def luhn_digit(body):
    """Check digit that makes `body + digit` pass the Luhn test."""
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            d -= 9 if d > 9 else 0
        total += d
    return (10 - total % 10) % 10


def luhn_ok(digits):
    return digits.isdigit() and len(digits) > 1 and \
        luhn_digit(digits[:-1]) == int(digits[-1])


@dataclass
class Person:
    pid: int
    first: str
    last: str
    phone: str
    email: str
    street: str
    city: str
    zip: str
    licence: str
    dob: str
    tin: str

    @property
    def name(self):
        return f"{self.first} {self.last}"

    @property
    def home(self):
        apt = f", Apt {self.pid % 9 + 1}" if self.pid % 3 else ""
        return f"{self.street}{apt}, {self.city} {self.zip}"


def make_people(n=120, seed=171):
    r = random.Random(seed)
    out, seen = [], set()
    while len(out) < n:
        f, l = r.choice(FIRST), r.choice(LAST)
        if (f, l) in seen:
            continue
        seen.add((f, l))
        a = r.choice(AREA)
        num = f"{r.randint(0, 9999):04d}"
        body = f"{r.randint(100, 999)}{r.randint(1000, 9999)}" \
               f"{r.randint(100, 999)}"
        dl = body + str(luhn_digit(body))
        out.append(Person(
            len(out), f, l, r.choice(HOUSE_STYLE).format(a=a, n=num),
            f"{f.lower()}.{l.lower()}@{r.choice(['mailbox', 'inbox'])}"
            f".example",
            f"{r.randint(10, 990)} {r.choice(STREETS)}",
            r.choice(CITIES), f"{r.randint(60001, 62999)}",
            f"{r.choice('SKMT')}{dl[:3]}-{dl[3:7]}-{dl[7:]}",
            f"{r.randint(1, 28):02d}/{r.randint(1, 12):02d}/"
            f"{r.randint(1958, 2003)}",
            f"{r.randint(10, 98)}-{r.randint(1000000, 9999999)}"))
    return out


PEOPLE = make_people()


@dataclass
class PD:
    """A document's page, its answer key and who it concerns."""
    doc: object
    page: object
    labels: list          # per truth word: None or (type, ident id)
    people: list          # pids named on the page
    attachment: bool = False
    meta: dict = field(default_factory=dict)
    kind: str = ""
    owner: dict = field(default_factory=dict)   # ident id -> pid

    @property
    def idents(self):
        out = {}
        for lab in self.labels:
            if lab:
                out[lab[1]] = lab[0]
        return out


def _segs_to_line(segs):
    """[(text, type|None)] -> (line text, [(type|None)] per word)."""
    words, labs = [], []
    for text, typ, *_ in segs:
        for w in [t for t in text.split(" ") if t]:
            words.append(w)
            labs.append(typ)
    return " ".join(words), labs


def _new_line(i, segs, style="print"):
    text, labs = _segs_to_line(segs)
    return P._line(i, text, style), labs


def _pick(r, k=1):
    return r.sample(PEOPLE, k)


def _phone_like(r):
    return f"{r.choice(AREA)}-555-{r.randint(0, 9999):04d}"


def _note(r, per):
    t, w = r.choice([0, 1, 2, 3]), per.pid
    if t == 0:
        return [("left with neighbour", None), (per.first, "name", w),
                ("at no. 12", None)]
    if t == 1:
        return [("customer", None), (per.name, "name", w),
                ("asked for a call before arrival on", None),
                (per.phone, "phone", w)]
    if t == 2:
        return [("signed for the", None), (per.last, "name", w),
                ("family, gate code 4471", None)]
    return [("gate code 4471, ask for", None), (per.first, "name", w)]


def build_pd(d, rate_att=0.08):
    """Add the personal block to one extracted document's page."""
    p = d.page
    r = random.Random(f"pd17|{p.file_id}|{p.page_no}")
    lines = list(p.lines)
    labs = [[None] * len([t for t in l.text.split(" ") if t])
            for l in lines]
    ids, people, nid, owner = {}, [], [0], {}

    def add(i, segs, style="print"):
        ln, lb = _new_line(i, segs, style)
        out = []
        for (text, typ, *who) in segs:
            n = len([t for t in text.split(" ") if t])
            if typ:
                nid[0] += 1
                owner[nid[0]] = who[0] if who else None
                out += [(typ, nid[0])] * n
            else:
                out += [None] * n
        lines.append(ln)
        labs.append(out)

    # the signer's name on a proof is already on the page: label it
    if p.doc_type == "proof_of_delivery":
        for k, l in enumerate(lines):
            m = re.match(r"Received by: (\S+ \S+)", l.text)
            if m:
                nid[0] += 1
                ws = [t for t in l.text.split(" ") if t]
                labs[k] = [None] * len(ws)
                labs[k][2] = ("name", nid[0])
                labs[k][3] = ("name", nid[0])
    per = _pick(r, 2)
    people += [x.pid for x in per]
    i = 10
    if p.doc_type == "proof_of_delivery":
        home = r.random() < 0.30
        add(i, [("Driver:", None),
                (per[1].name, "name", per[1].pid)]); i += 1
        add(i, [("Contact:", None), (per[0].name, "name", per[0].pid),
                ("Tel:", None),
                (per[0].phone, "phone", per[0].pid)]); i += 1
        if home:
            add(i, [("Deliver to:", None),
                    (per[0].home, "address", per[0].pid)]); i += 1
        else:
            add(i, [(f"Deliver to: {r.choice(DECOY_ORGS)}, "
                     f"{r.randint(1, 99)} {r.choice(BIZ_STREETS)}, "
                     f"{r.choice(CITIES)} {r.randint(60001, 62999)}",
                     None)]); i += 1
        if r.random() < 0.4:
            add(i, [("Notes:", None)] + _note(r, per[0])); i += 1
    elif p.doc_type == "bill_of_lading":
        add(i, [("Consignee contact:", None),
                (per[0].name, "name", per[0].pid),
                ("Tel:", None),
                (per[0].phone, "phone", per[0].pid)]); i += 1
        add(i, [(f"Pickup at: {r.choice(DECOY_ORGS)}, "
                 f"{r.randint(1, 99)} {r.choice(BIZ_STREETS)}, "
                 f"{r.choice(CITIES)} {r.randint(60001, 62999)}",
                 None)]); i += 1
        if r.random() < 0.15:
            add(i, [("Entered by:", None), (r.choice(STAFF), "name")])
            i += 1
    elif p.doc_type == "customs_entry":
        add(i, [("Importer no:", None),
                (per[0].tin, "tin", per[0].pid)]); i += 1
        add(i, [("Broker:", None), (r.choice(STAFF), "name"),
                ("Licence:", None),
                (per[1].licence, "licence", per[1].pid)])
        i += 1
    elif p.doc_type == "invoice":
        add(i, [("Bill-to contact:", None),
                (per[0].name, "name", per[0].pid),
                (per[0].email, "email", per[0].pid)]); i += 1
        add(i, [("Remittance queries:", None),
                (per[0].phone, "phone", per[0].pid)]); i += 1
    elif p.doc_type == "rate_confirmation":
        add(i, [("Dispatcher:", None),
                (per[0].name, "name", per[0].pid),
                ("Tel:", None),
                (per[0].phone, "phone", per[0].pid)]); i += 1
    if r.random() < 0.07:           # a reference shaped like a phone
        add(i, [("Customer reference:", None),
                (_phone_like(r), None)]); i += 1
    if r.random() < 0.10:           # a booking shaped like a licence
        add(i, [("Booking:", None),
                (f"{r.choice('SKMT')}{r.randint(100, 999)}-"
                 f"{r.randint(1000, 9999)}-{r.randint(1000, 9999)}",
                 None)]); i += 1
    if r.random() < 0.06:           # a reference shaped like a tax id
        add(i, [(f"Ref {r.randint(10, 98)}-"
                 f"{r.randint(1000000, 9999999)}", None)]); i += 1
    meta = {"Author": r.choice(STAFF), "Title": f"{p.doc_id}",
            "Subject": per[0].name if r.random() < 0.2 else ""}
    q = replace(p, file_id=p.file_id.split("#")[0] + "#17", lines=lines)
    pd = PD(d, q, [x for row in labs for x in row], people, False, meta,
            d.dtype, owner)
    if d.dtype in ("proof_of_delivery", "customs_entry") and \
            r.random() < rate_att:
        pd.attachment = True
    return pd


def licence_page(pd):
    """A photocopied driver's licence behind the document: an
    image-only page whose every field is personal."""
    p = pd.page
    r = random.Random(f"lic17|{p.file_id}|{p.page_no}")
    per = PEOPLE[pd.people[1]]
    w = per.pid
    rows = [[("DRIVER LICENCE", None)],
            [("Name", None), (f"{per.last.upper()},", "name", w),
             (per.first.upper(), "name", w)],
            [("DL No", None), (per.licence, "licence", w)],
            [("DOB", None), (per.dob, "dob", w)],
            [("Addr", None), (per.home, "address", w)],
            [("Class C  Exp 2029-03-14", None)]]
    lines, labs, nid, owner = [], [], 1000, {}
    for i, segs in enumerate(rows):
        ln, _ = _new_line(i, segs)
        lines.append(ln)
        for text, typ, *who in segs:
            n = len([t for t in text.split(" ") if t])
            if typ:
                nid += 1
                owner[nid] = who[0] if who else None
                labs += [(typ, nid)] * n
            else:
                labs += [None] * n
    page = P.Page(p.file_id, p.page_no + 1, p.doc_id + "-ATT",
                  "licence_copy", 1, 1, "image_only", p.channel, 200,
                  p.skew, p.contrast, False, lines, p.seed + 5)
    return PD(pd.doc, page, labs, [per.pid], True, {}, "licence_copy",
              owner)


_C = {}


def corpus(docs):
    """Every document with its personal block, plus attachments."""
    if "pd" not in _C:
        out = []
        for d in docs:
            pd = build_pd(d)
            out.append(pd)
            if pd.attachment:
                out.append(licence_page(pd))
        _C["pd"] = out
    return _C["pd"]


def ocr_words(pd):
    """What a reader gets from the page: the stand-in OCR (a pure
    function of the page) or the born-digital text."""
    return P.ocr_page(pd.page).words


def line_groups(pd, words):
    """The OCR words regrouped by the page's own lines (the stand-in
    OCR keeps the word count and order, only the characters change)."""
    out, i = [], 0
    for l in pd.page.lines:
        n = len([t for t in l.text.split(" ") if t])
        out.append((i, words[i:i + n]))
        i += n
    return out
