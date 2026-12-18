"""Chapter 17: four ways to find personal data in the same words.

Each detector takes the page's words as read (OCR or born-digital),
grouped into the page's lines, and returns {word index: type}. The
patterns and the list are real code. `tagger` is a stand-in for a
named-entity model: a gazetteer-and-cue tagger, deterministic, that
learns nothing. `lm_standin` is a stand-in for a language-model pass:
it reads the answer key and misses and invents at rates set by
`LM_RATES` (assumed, not measured); it calls no model.
"""
import hashlib
import random
import re

from . import personal as PE

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
DIG = r"[0-9]"
FUZZ = r"[0-9OolIBSG]"         # digits as an OCR may confuse them
PHONE_T = r"(?:\+1[ .-])?\(?{d}{{3}}\)?[ .-]{d}{{3}}[ .-]{d}{{4}}"
TIN_T = r"\b{d}{{2}}-{d}{{7}}\b"
DL_T = r"\b[A-Z]{d}{{3}}-{d}{{4}}-{d}{{4}}\b"
DOB_T = r"\b{d}{{2}}/{d}{{2}}/{d}{{4}}\b"
ADDR = re.compile(r"\b\d{1,4} [A-Z][a-z]+ (?:Street|Road|Close|Avenue|"
                  r"Lane|Drive|Court|Way)(?:, Apt \w+)?,? "
                  r"[A-Z][a-z]+ \d{5}\b")
REF_CTX = re.compile(r"(reference|ref|po)[: ]*$", re.I)


def _pats(fuzzy):
    d = FUZZ if fuzzy else DIG
    return {"phone": re.compile(PHONE_T.format(d=d)),
            "tin": re.compile(TIN_T.format(d=d)),
            "licence": re.compile(DL_T.format(d=d)),
            "dob": re.compile(DOB_T.format(d=d))}


def _spans(words):
    """Character offset of each word in the line's text."""
    out, pos = [], 0
    for w in words:
        out.append((pos, pos + len(w.text)))
        pos += len(w.text) + 1
    return out


def _mark(flags, base, sp, a, b, typ):
    for k, (s, e) in enumerate(sp):
        if s < b and e > a:
            flags[base + k] = typ


def _digits(s):
    t = {"O": "0", "o": "0", "l": "1", "I": "1", "B": "8", "S": "5",
         "G": "6"}
    return "".join(t.get(c, c) for c in s if c.isalnum())


def patterns(lines, strict=True, fuzzy=False, home_only=False):
    """Regular expressions, a check digit and a context rule.
    strict: a licence-shaped string must pass its Luhn check to be
    removed. fuzzy: digit positions accept the characters an OCR
    confuses with digits. home_only: a street address is removed only
    when it carries an `Apt` (a residential cue)."""
    pats, flags = _pats(fuzzy), {}
    for base, ws in lines:
        text = " ".join(w.text for w in ws)
        sp = _spans(ws)
        for m in EMAIL.finditer(text):
            _mark(flags, base, sp, m.start(), m.end(), "email")
        for m in ADDR.finditer(text):
            if home_only and "Apt" not in m.group(0):
                continue
            _mark(flags, base, sp, m.start(), m.end(), "address")
        for typ, rx in pats.items():
            for m in rx.finditer(text):
                if typ in ("phone", "tin") and REF_CTX.search(
                        text[max(0, m.start() - 24):m.start()]):
                    continue
                if typ == "licence":
                    dg = _digits(m.group(0)[1:])
                    if strict and not PE.luhn_ok(dg):
                        continue
                if typ == "dob" and "DOB" not in text:
                    continue
                _mark(flags, base, sp, m.start(), m.end(), typ)
    return flags


def _norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def _close(a, b):
    """Edit distance at most one (insert, delete or substitute)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i:] or a[i:] == b[i + 1:] or \
        a[i + 1:] == b[i + 1:]


def known_names(share=0.6, seed=172):
    """The list a team can really hold: staff, the dock's regular
    receivers, and a share of the contacts in the customer file."""
    r = random.Random(seed)
    ppl = [p for p in PE.PEOPLE if r.random() < share]
    full = [p.name for p in ppl] + list(PE.STAFF) + \
        ["M. Tremblay", "R. Okafor", "S. Haldane", "L. Voss",
         "T. Marek"]
    return full


def listed(lines, names, fuzzy=False):
    """Names on a list, matched as full name, initial plus surname,
    or SURNAME, FIRST, ignoring case and punctuation."""
    forms = set()
    for n in names:
        parts = n.split()
        f, l = _norm(parts[0]), _norm(parts[-1])
        forms |= {(f, l), (f[:1], l), (l, f)}
    flags = {}
    for base, ws in lines:
        toks = [_norm(w.text) for w in ws]
        for k in range(len(ws) - 1):
            a, b = toks[k], toks[k + 1]
            hit = (a, b) in forms
            if not hit and fuzzy and len(a) > 3 and len(b) > 3:
                hit = any(_close(a, f) and _close(b, l)
                          for f, l in forms if len(f) > 3)
            if hit:
                flags[base + k] = flags[base + k + 1] = "name"
        for k, t in enumerate(toks):          # a bare listed surname
            if len(t) > 5 and any(t == l for f, l in forms
                                  if len(f) > 1) \
                    and (base + k) not in flags and k > 0 \
                    and not ws[k].text[:1].islower():
                flags[base + k] = "name"
    return flags


ORG_WORDS = {"Foods", "Home", "Tools", "Outdoor", "Pharma", "Cartage",
             "Cold", "Storage", "Logistics", "Produce", "Valley",
             "Freight", "Express", "Depot", "Pallet", "Works", "Street",
             "Line", "Haul", "Fleet", "Cargo"}
CUES = ("Attn:", "Driver:", "Contact:", "Name", "by:", "Broker:",
        "Dispatcher:", "contact:", "Dispatcher")
SEEN_FIRST = set(PE.FIRST[:32])        # names the tagger "has seen"
SEEN_LAST = set(PE.LAST[:34])


def tagger(lines, share_seen=True):
    """Stand-in for a named-entity model: a capitalised run is a
    person when the first word is a first name it has seen, or when a
    cue word such as `Driver:` stands before it. It reads context a
    list cannot and misses what it has not seen."""
    flags = {}
    for base, ws in lines:
        txt = [w.text.strip(",") for w in ws]
        k = 0
        while k < len(ws):
            cue = k > 0 and any(txt[k - 1].endswith(c) or
                                txt[k - 1] == c for c in CUES)
            a = txt[k]
            cap = a[:1].isupper() and a[1:].isalpha() or \
                re.fullmatch(r"[A-Z]\.", a) is not None
            nxt = txt[k + 1] if k + 1 < len(ws) else ""
            cap2 = nxt[:1].isupper() and nxt[1:].isalpha()
            org = nxt in ORG_WORDS or (k + 2 < len(ws) and
                                       txt[k + 2] in ORG_WORDS)
            seen = a.title() in SEEN_FIRST or (
                re.fullmatch(r"[A-Z]\.", a) and nxt in SEEN_LAST)
            if cap and cap2 and not org and (seen or cue):
                flags[base + k] = flags[base + k + 1] = "name"
                k += 2
                continue
            if cue and cap and not org and a not in ("Tel:",):
                flags[base + k] = "name"
            k += 1
    return flags


LM_RATES = dict(name=0.96, address=0.93, phone=0.97, email=0.99,
                tin=0.90, licence=0.92, dob=0.90)   # assumed recall
LM_FALSE = 0.004          # words invented as personal (assumed)
LM_DECOY = 0.05           # ... on words of a business-address line
LM_OCR = 0.85             # recall multiplier on a misread word


def lm_standin(pd, words, run=0):
    """A language-model pass, simulated. Reads the answer key, so it
    is a statement of assumed rates and nothing about any model.
    `run` changes the draws: two runs of one model disagree."""
    h = hashlib.sha256(f"{pd.page.file_id}|{pd.page.page_no}|{run}"
                       .encode()).digest()
    r = random.Random(int.from_bytes(h[:8], "big"))
    flags = {}
    truth = [w.text for w in PE.P.truth_words(pd.page)]
    ids = {}
    for i, lab in enumerate(pd.labels):
        if lab:
            ids.setdefault(lab[1], (lab[0], []))[1].append(i)
    for k in sorted(ids):                 # one draw per identifier
        typ, ix = ids[k]
        rate = LM_RATES[typ] * (LM_OCR if any(
            words[i].text != truth[i] for i in ix) else 1.0)
        if r.random() < rate:
            for i in ix:
                flags[i] = typ
    for i, w in enumerate(words):
        if pd.labels[i]:
            continue
        u = r.random()
        if u < LM_FALSE or (u < LM_DECOY and _decoy(pd, i)):
            flags[i] = "name"
    return flags


def _decoy(pd, i):
    j = 0
    for l in pd.page.lines:
        n = len([t for t in l.text.split(" ") if t])
        if j <= i < j + n:
            return any(o in l.text for o in PE.DECOY_ORGS) or \
                l.text.startswith("Customer reference")
        j += n
    return False


def union(*flag_sets):
    out = {}
    for f in flag_sets:
        for k, v in f.items():
            out.setdefault(k, v)
    return out
