"""Chapter 23: deterministic first, and a model where it was measured.

Three synthetic fixtures and the tiers that read them. (1) A month of
delivery receipts, five fields each, read first by rules (a pattern,
a check digit, a lookup in the booking, a customer's date
convention, a phrase list) that accept or abstain, then by a
stand-in model, then by the same validators, then by a person.
(2) The 809 transforms of Chapter 22's estate broken into steps, and
the steps a mapping table can translate. (3) A month of alerts and
the share a runbook table and a lineage grouping settle.
No model is called. The stand-in model is a seeded function with
assumed rates; every rate, price and minute is an assumption
(configs/ch23.yaml).
"""
import datetime as dt
import random
import re
from collections import Counter

from . import extraction as X
from . import migrate as M

FIELDS = ("container", "date", "po", "pallets", "note")
CUSTOMERS = [f"C{k:02d}" for k in range(1, 9)]
# The customer register's date convention for each customer's paper
CONVENTION = {"C01": "dmy", "C02": "dmy", "C03": "mdy", "C04": "iso",
              "C05": "dmy", "C06": "mdy", "C07": "iso", "C08": "mdy"}
NOTES = {"none": ["", "ok", "OK", "no damage", "received in good order",
                  "all good"],
         "damaged": ["1 pallet crushed", "wrap torn on 2 pallets",
                     "corner broken", "crushed carton x3"],
         "wet": ["cartons wet", "water damage on 1 pallet"],
         "short": ["short 1 pallet", "1 plt missing"],
         "other": ["driver late, no issue with goods",
                   "seal number differs from paperwork"]}
# Hard notes: no phrase-list word, or words from two classes at once
HARD = {"none": ["fine apart from paperwork", "nothing to report"],
        "damaged": ["top layer caved in", "forks went through 1"],
        "wet": ["damp on arrival, smells musty"],
        "short": ["one less than booked"],
        "other": ["crushed? no - photo shows wrap only",
                  "wet weather, goods dry"]}
LEXICON = {"damaged": ("crush", "torn", "broken", "dent"),
           "wet": ("wet", "water"),
           "short": ("short", "missing"),
           "none": ("ok", "no damage", "good order", "all good")}
# The new customer's paper (Spanish notes); not in the phrase list
C09_NOTES = {"none": ["sin daños", "todo bien"],
             "damaged": ["1 palé roto"], "wet": ["cajas mojadas"],
             "short": ["falta 1 palé"], "other": ["conductor tarde"]}
# The phrase list: every note the dock wrote last month, normalised,
# with the class a person gave it (a lookup, not a rule)
PHRASES = {p.lower(): c for c, ps in NOTES.items() for p in ps}
MONTHS = ("jan feb mar apr may jun jul aug sep oct nov dec").split()

# ------------------------------------------------ 1 a month of fields
RATE = dict(c_ocr=0.06, c_drop=0.03, c_shipper=0.03,
            d_words=0.07, d_bad=0.03, d_flip=0.03,
            p_noprefix=0.10, p_swap=0.03, p_space=0.05,
            n_short=0.04, n_ocr=0.04, n_words=0.03, hard_note=0.18)
START = dt.date(2027, 5, 1)


def _container(r):
    return X.make_container(r)


def _shipper(r):
    """A shipper-owned unit: no ISO 6346 identity, no check digit."""
    return "WBL-" + f"{r.randint(0, 99999):05d}"


def _po(r):
    return f"PO-{r.randint(100000, 999999)}"


def make_receipts(n=1000, seed=230, new_customer=0):
    """Delivery receipts as a keyer or an OCR layer would see them.

    Each receipt has a booking (the system of record: container, PO,
    booked pallets, due date) and five raw strings with their true
    values. new_customer adds receipts from C09, whose paper writes
    dates as 2027.05.14 and POs as 483920/A."""
    rnd = random.Random(seed)
    open_po = {c: [_po(rnd) for _ in range(40)] for c in CUSTOMERS}
    open_po["C09"] = [_po(rnd) for _ in range(40)]
    out = []
    for i in range(n + new_customer):
        cust = "C09" if i >= n else rnd.choice(CUSTOMERS)
        shipper = rnd.random() < RATE["c_shipper"]
        cont = _shipper(rnd) if shipper else _container(rnd)
        due = START + dt.timedelta(days=rnd.randint(0, 30))
        day = due + dt.timedelta(days=rnd.choice((-1, 0, 0, 0, 1)))
        po = rnd.choice(open_po[cust])
        booked = rnd.randint(4, 26)
        short = rnd.random() < RATE["n_short"]
        pallets = booked - 1 if short else booked
        hard = rnd.random() < RATE["hard_note"]
        cls = "short" if short else rnd.choices(
            list(NOTES), (70, 14, 6, 0, 10))[0]
        note = rnd.choice((C09_NOTES if cust == "C09" else
                           HARD if hard else NOTES)[cls])
        raw = dict(container=_raw_container(rnd, cont, shipper),
                   date=_raw_date(rnd, day, cust),
                   po=_raw_po(rnd, po, cust),
                   pallets=_raw_pallets(rnd, pallets),
                   note=note)
        out.append(dict(doc=f"R{i + 1:05d}", customer=cust,
                        booking=dict(container=cont, po=po,
                                     pallets=booked, due=due),
                        truth=dict(container=cont, date=day, po=po,
                                   pallets=pallets, note=cls),
                        raw=raw, hard_note=hard))
    return dict(receipts=out, open_po=open_po)


def _raw_container(r, cont, shipper):
    x = r.random()
    if shipper or x > RATE["c_ocr"] + RATE["c_drop"]:
        return cont
    if x < RATE["c_ocr"]:
        k = r.randint(4, 10)
        swap = {"0": "O", "1": "I", "5": "S", "8": "B"}
        c = cont[k]
        return cont[:k] + swap.get(c, "O") + cont[k + 1:]
    k = r.randint(4, 10)
    return cont[:k] + cont[k + 1:]


def _raw_date(r, d, cust):
    x = r.random()
    if cust == "C09":
        return d.strftime("%d.%m.%y")
    if x < RATE["d_bad"]:
        return d.strftime("%d/%m")[:4] + "?"
    if x < RATE["d_bad"] + RATE["d_words"]:
        return f"{d.day} {d.strftime('%b')} {d.strftime('%y')}"
    conv = CONVENTION[cust]
    if x < RATE["d_bad"] + RATE["d_words"] + RATE["d_flip"]:
        conv = {"dmy": "mdy", "mdy": "dmy"}.get(conv, conv)
    return {"iso": d.isoformat(), "dmy": d.strftime("%d/%m/%Y"),
            "mdy": d.strftime("%m/%d/%Y")}[conv]


def _raw_po(r, po, cust):
    digits = po[3:]
    if cust == "C09":
        return f"{digits}/A"
    x = r.random()
    if x < RATE["p_swap"]:
        k = r.randint(0, 4)
        d = list(digits)
        d[k], d[k + 1] = d[k + 1], d[k]
        return "PO-" + "".join(d)
    x -= RATE["p_swap"]
    if x < RATE["p_noprefix"]:
        return digits
    x -= RATE["p_noprefix"]
    if x < RATE["p_space"]:
        return "PO " + digits[:3] + " " + digits[3:]
    return po


def _raw_pallets(r, n):
    x = r.random()
    if x < RATE["n_ocr"] and "1" in str(n):
        return str(n).replace("1", "l", 1)
    if x < RATE["n_ocr"] + RATE["n_words"]:
        return f"{n} plt"
    return str(n)


# ------------------------------------------------ 2 the rule tier
ABSTAIN = None


def rule_container(raw, rec):
    """Pattern and check digit; letters read in digit places put back;
    a unit without an ISO identity accepted only if it is the
    booking's own."""
    s = re.sub(r"\s", "", raw.upper())
    if re.fullmatch(r"[A-Z]{3}[UJZ][0-9OISB]{7}", s):
        fix = s[:4] + s[4:].translate(str.maketrans("OISB", "0158"))
        if X.iso6346_ok(fix):
            return fix
    if s == rec["booking"]["container"]:
        return s
    return ABSTAIN


def _date_words(s):
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3}) (\d{2})", s)
    if m and m.group(2).lower() in MONTHS:
        mon = MONTHS.index(m.group(2).lower()) + 1
        return dt.date(2000 + int(m.group(3)), mon, int(m.group(1)))
    return None


def rule_date(raw, rec):
    """ISO, written months, or a slash date read in the customer's
    convention from the register, inside three days of the booking's
    due date; abstain otherwise."""
    s = raw.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            d = dt.date.fromisoformat(s)
        elif _date_words(s):
            d = _date_words(s)
        elif re.fullmatch(r"\d{2}\.\d{2}\.\d{2}", s) and \
                CONVENTION.get(rec["customer"]) == "dmy.":
            d = dt.date(2000 + int(s[6:]), int(s[3:5]), int(s[:2]))
        elif re.fullmatch(r"\d{2}/\d{2}/\d{4}", s):
            a, b, y = int(s[:2]), int(s[3:5]), int(s[6:])
            conv = CONVENTION.get(rec["customer"])
            if conv == "dmy":
                d = dt.date(y, b, a)
            elif conv == "mdy":
                d = dt.date(y, a, b)
            else:
                return ABSTAIN
        else:
            return ABSTAIN
    except ValueError:
        return ABSTAIN
    return d if date_ok(d, rec) else ABSTAIN


def date_ok(d, rec):
    return abs((d - rec["booking"]["due"]).days) <= 3


def rule_po(raw, rec, open_po):
    """Normalise, then the PO must be open for this customer."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 6:
        return ABSTAIN
    po = "PO-" + digits
    return po if po in open_po[rec["customer"]] else ABSTAIN


def rule_pallets(raw, rec):
    """A number; equal to the booking is accepted. A different count
    is a business exception, held for a person, never a guess."""
    m = re.fullmatch(r"(\d{1,3})( ?plt)?", raw.strip())
    if not m:
        return ABSTAIN
    n = int(m.group(1))
    return n if n == rec["booking"]["pallets"] else ("hold", n)


def note_keywords(raw, rec):
    """Exactly one class's words, or abstain."""
    s = raw.strip().lower()
    if s == "":
        return "none"
    hit = {c for c, words in LEXICON.items()
           if any(re.search(r"\b" + w, s) for w in words)}
    return hit.pop() if len(hit) == 1 else ABSTAIN


def note_phrases(raw, rec):
    """The note as written must be in the phrase list."""
    return PHRASES.get(raw.strip().lower(), ABSTAIN)


NOTE_RULES = {"keywords": note_keywords, "phrases": note_phrases}


def rules(rec, open_po, guess=False, note="phrases"):
    raw = rec["raw"]
    r = dict(container=rule_container(raw["container"], rec),
             date=rule_date(raw["date"], rec),
             po=rule_po(raw["po"], rec, open_po),
             pallets=rule_pallets(raw["pallets"], rec),
             note=NOTE_RULES[note](raw["note"], rec))
    if guess:
        for f in FIELDS:
            if r[f] is ABSTAIN:
                r[f] = GUESS[f](raw[f], rec)
    return r


def _guess_date(s, rec):
    """A forgiving parser: ISO and written months as the rule reads
    them, slash dates month first, dotted dates year first, no window;
    the booking's due date when nothing parses."""
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", s.strip())
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip()):
            return dt.date.fromisoformat(s.strip())
        if _date_words(s.strip()):
            return _date_words(s.strip())
        if m:
            return dt.date(int(m.group(3)), int(m.group(1)),
                           int(m.group(2)))
        m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{2})", s.strip())
        if m:
            return dt.date(2000 + int(m.group(1)), int(m.group(2)),
                           int(m.group(3)))
    except ValueError:
        pass
    return rec["booking"]["due"]


def _guess_note(s, rec):
    s = s.lower()
    for c, words in LEXICON.items():
        if any(re.search(r"\b" + w, s) for w in words):
            return c
    return "none"


# What a rule tier that never abstains does with the rest: take the
# characters as read, the booking's value, or the first class found.
GUESS = dict(
    container=lambda s, rec: re.sub(r"\s", "", s.upper()),
    date=_guess_date,
    po=lambda s, rec: "PO-" + re.sub(r"\D", "", s)[:6],
    pallets=lambda s, rec: rec["booking"]["pallets"],
    note=_guess_note)


# ------------------------------------------------ 3 the model stand-in
# Assumed: right on an easy item with p_easy, on a hard one with
# p_hard; a wrong answer is a plausible one (see _wrong).
LM = dict(p_easy=0.995, p_hard={"container": 0.96, "date": 0.95,
                                "po": 0.93, "pallets": 0.97,
                                "note": 0.92},
          usd_per_field=0.003)
PERSON = dict(seconds=20, usd_per_hour=31.40)


def hard(rec, f, open_po):
    """An item the rule tier abstains on (or holds) counts as hard."""
    r = rules(rec, open_po)[f]
    return r is ABSTAIN or isinstance(r, tuple)


def lm_read(rec, f, open_po, seed=231):
    """What the stand-in model returns for one field. Seeded per
    document and field, so every run gives the same answers."""
    r = random.Random(f"{seed}:{rec['doc']}:{f}")
    p = LM["p_hard"][f] if hard(rec, f, open_po) else LM["p_easy"]
    t = rec["truth"][f]
    return t if r.random() < p else _wrong(r, rec, f, open_po)


def _wrong(r, rec, f, open_po):
    t, b = rec["truth"][f], rec["booking"]
    if f == "container":
        k = r.randint(4, 10)
        c = t[k] if k < len(t) else "0"
        d = str((int(c) + r.randint(1, 9)) % 10) if c.isdigit() else "7"
        return t[:k] + d + t[k + 1:]
    if f == "date":
        if t.day <= 12 and t.day != t.month:
            return dt.date(t.year, t.day, t.month)
        return t + dt.timedelta(days=r.choice((-1, 1)))
    if f == "po":
        others = [p for p in open_po[rec["customer"]] if p != t]
        return r.choice(others) if r.random() < 0.5 else \
            t[:-1] + str((int(t[-1]) + 1) % 10)
    if f == "pallets":
        return b["pallets"] if t != b["pallets"] else t + 1
    return r.choice([c for c in NOTES if c != t])


def validate(f, v, rec, open_po):
    """The same checks behind every reader, rule or model."""
    b = rec["booking"]
    if f == "container":
        return X.iso6346_ok(v) or v == b["container"]
    if f == "date":
        return date_ok(v, rec)
    if f == "po":
        return v in open_po[rec["customer"]]
    if f == "pallets":
        return v == b["pallets"]
    return v in NOTES


# ------------------------------------------------ 4 the strategies
STRATEGIES = ("person only", "rules, then a person",
              "model, no validators", "model, then validators",
              "rules, model, validators", "rules that never abstain",
              "keyword notes, model, validators")


def run(data, strategy, fields=FIELDS):
    """Every field ends accepted (right or wrong) or held for a
    person, who is assumed always right. Rule tiers read notes with
    the phrase list, except the keyword strategy."""
    ops = data["open_po"]
    res = Counter()
    for rec in data["receipts"]:
        rr = None
        if "rules" in strategy or "notes" in strategy:
            rr = rules(rec, ops, guess=strategy.endswith("abstain"),
                       note="keywords" if strategy.startswith("key")
                       else "phrases")
        for f in fields:
            res["fields"] += 1
            t = rec["truth"][f]
            v = ABSTAIN
            if strategy == "person only":
                res["held"] += 1
                continue
            if rr is not None:
                v = rr[f]
                if isinstance(v, tuple):
                    res["held"] += 1
                    res["exceptions"] += 1
                    continue
                if v is not ABSTAIN:
                    res["rule"] += 1
                    res["wrong"] += v != t
                    res["rule wrong"] += v != t
                    continue
                if strategy == "rules, then a person":
                    res["held"] += 1
                    continue
            res["calls"] += 1
            v = lm_read(rec, f, ops)
            if strategy != "model, no validators" and \
                    not validate(f, v, rec, ops):
                res["held"] += 1
                continue
            res["model"] += 1
            res["wrong"] += v != t
    res["usd"] = round(res["calls"] * LM["usd_per_field"]
                       + res["held"] * PERSON["seconds"] / 3600
                       * PERSON["usd_per_hour"], 2)
    return res


def by_field(data, strategy):
    return {f: run(data, strategy, (f,)) for f in FIELDS}


def rule_profile(data, note="phrases", customer=None):
    """Per field: share the rule tier settles and how often it is
    wrong when it does."""
    ops = data["open_po"]
    out = {}
    recs = [r for r in data["receipts"]
            if customer is None or r["customer"] == customer]
    for f in FIELDS:
        n = acc = bad = held = 0
        for rec in recs:
            v = rules(rec, ops, note=note)[f]
            n += 1
            if isinstance(v, tuple):
                held += 1
            elif v is not ABSTAIN:
                acc += 1
                bad += v != rec["truth"][f]
        out[f] = dict(n=n, accepted=acc, wrong=bad, exceptions=held)
    return out


# ------------------------------------------------ 5 the transforms
# Step types in a legacy transform and whether a mapping table (a
# transpiler with Westbrook's dialect rules written in) can translate
# each without a decision. Shares are assumptions.
STEPS = {"source": (1.0, True), "filter": (0.20, True),
         "expression": (0.22, True), "join": (0.12, True),
         "aggregate": (0.10, True), "sorter": (0.05, True),
         "union": (0.03, True), "lookup": (0.10, True),
         "lookup with default": (0.05, False),
         "router": (0.04, False), "variable port": (0.03, False),
         "stored procedure": (0.03, False),
         "custom function": (0.03, False)}


def make_steps(seed=232):
    """The 809 transforms of Chapter 22's triage, each broken into its
    steps (the estate and its triage are Chapter 22's, unchanged)."""
    rnd = random.Random(seed)
    kinds = [k for k in STEPS if k != "source"]
    weights = [STEPS[k][0] for k in kinds]
    jobs = [j for j in M.make_estate() if M.triage(j) == "translate"]
    out = []
    for j in jobs:
        steps = ["source"] + rnd.choices(kinds, weights,
                                         k=j["steps"] - 1)
        out.append(dict(job=j["job"], paid=j["paid"], steps=steps,
                        old=j["changed"] < 2021))
    return out


def mappable(job):
    return [s for s in job["steps"] if not STEPS[s][1]]


def transform_split(jobs):
    full = [j for j in jobs if not mappable(j)]
    part = [j for j in jobs if mappable(j)]
    steps = sum(len(j["steps"]) for j in jobs)
    left = sum(len(mappable(j)) for j in jobs)
    why = Counter(s for j in part for s in mappable(j))
    return dict(full=len(full), part=len(part), steps=steps,
                left=left, why=why,
                paid_full=sum(j["paid"] for j in full),
                old_part=sum(j["old"] for j in part))


# ------------------------------------------------ 6 a month of alerts
RUNBOOK = {"fresh": "rerun the load after the source lands",
           "rows_match_plan": "hold the table; page the load owner",
           "pair_unique": "hold the table; dedupe on the natural key",
           "columns": "hold; open a contract change with the source",
           "no_nulls": "quarantine the rows; tell the source owner",
           "loads_exist": "hold the orphans; rerun after the parent",
           "cases_typical": "warn only; owner reviews in hours"}
NOVEL = ("vendor_feed_message", "drift_score")


def make_alerts(seed=233, days=31, per_day=14):
    """A month of alerts on the tables Chapter 14 watched. Some come
    in storms behind one upstream failure (the lineage store knows the
    upstream); a few are of kinds no runbook covers."""
    rnd = random.Random(seed)
    checks = list(RUNBOOK)
    tables = ["tms_plan", "wms_moves", "bridge", "order_answers",
              "carrier_estimates", "dock_board", "billing_lines"]
    out = []
    for d in range(days):
        if rnd.random() < 0.30:
            up = rnd.choice(tables[:2])
            for k in range(rnd.randint(8, 16)):
                out.append(dict(day=d, hour=3, check=rnd.choice(
                    checks[:6]), table=rnd.choice(tables),
                    upstream=up))
        for k in range(rnd.randint(per_day - 6, per_day + 6)):
            ch = rnd.choice(NOVEL) if rnd.random() < 0.06 \
                else rnd.choice(checks)
            out.append(dict(day=d, hour=rnd.randint(0, 23), check=ch,
                            table=rnd.choice(tables), upstream=None))
    return out


def triage_alerts(alerts):
    """Group by upstream failure and hour (lineage), then look each
    remaining alert's check up in the runbook; what is left is for a
    model to summarise and a person to decide."""
    groups = Counter((a["day"], a["hour"], a["upstream"])
                     for a in alerts if a["upstream"])
    single = [a for a in alerts if not a["upstream"]]
    known = [a for a in single if a["check"] in RUNBOOK]
    novel = [a for a in single if a["check"] not in RUNBOOK]
    return dict(alerts=len(alerts), grouped=sum(groups.values()),
                incidents=len(groups), runbook=len(known),
                novel=len(novel))


# ------------------------------------------------ 7 the ledger
# Places in the book where a model sits, with what the deterministic
# tier did there. Rows marked * are computed by this module; the rest
# quote earlier chapters' pinned outputs (checked by the tests).
EARLIER = {
    "page classification (Ch15)": (
        "rules on the top lines took 1218 of 1534 pages at 95.6%; "
        "the model took 316 at 100.0%"),
    "scrubbing identifiers (Ch17)": (
        "patterns, a near-match list and a tagger found 3288 of "
        "3565 identifiers (92.2%); "
        "with the model 3524 (98.8%)"),
}
