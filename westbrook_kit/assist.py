"""Chapter 21: explanation, generation and review with a coding
assistant, measured against checks the engineer owns.

No model is called. Every "assistant output" in this module (the
explanations, the generated code and tests, the review comments) is a
fixture written for the book in the shape such output takes, and is
labelled so. What is computed is real: each explanation's claims are
probed against the code they describe, each generated candidate is
run, and each check is applied to every candidate.

Four tasks, thirteen candidates. Nine candidates carry a planted
defect of a known class; four are correct controls:

  T1  scrub damaged importer tax numbers (Chapter 20's 14 December
      rule): T1A removes the keys too, T1B misses damaged numbers,
      T1C anchors the rule to the tax line.
  T2  latest status per order (Chapters 9 and 11): T2A compares the
      times as text, T2B keeps the last row seen, T2C compares
      instants, T2D imports a package that does not exist.
  T3  revenue by customer, cancelled orders excluded (SQL): T3A uses
      NOT IN over a column with NULLs, T3B joins to the event table
      and fans out, T3C uses NOT EXISTS.
  T4  each invoice with its proof of delivery's pallets (SQL;
      Chapter 20's fallback): T4A inner-joins and drops invoices,
      T4B falls back to the customer and day, T4C flags the rest.

Seeds 210 to 216. Every rate is an assumption (configs/ch21.yaml).
"""
import datetime as dt
import random
import re
import sqlite3
from collections import Counter, defaultdict

from . import refscrub as R

BOX = R.BOX
NUMERIC = R.NUMERIC

# ------------------------------------------------- 1 explanation
# Probe strings for the 14 December rule, by behaviour. The rule is
# applied to each string; the result is "removed" when any word
# changes, "kept" otherwise.
PROBES = {
    "tax clean": ["Importer tax no. 47-3925816",
                  "Importer tax no. 61-7720394"],
    "tax damaged": ["Importer tax no. 47 3925816",
                    "Importer tax no. 473925816",
                    "Importer tax no. 4G-3925816"],
    "order ref": ["Order ref WB-6805454", "Order ref WB-2231907"],
    "order ref split": ["Order ref WB-680 5454"],
    "purchase order": ["Customer PO PO-4417302"],
    "seal number": ["Seal 0049213"],
    "document no.": ["PROOF OF DELIVERY POD-004211"],
    "pallets": ["Pallets 12", "Pallets 3"],
    "date": ["Delivered 2026-12-14"],
    "vat with letters": ["Importer VAT DE123456789"],
}


def box_matches(line, pattern):
    """Replace every word that a match of the pattern touches."""
    words, spans, k = line.split(" "), [], 0
    for w in words:
        spans.append((k, k + len(w)))
        k += len(w) + 1
    hit = set()
    for m in pattern.finditer(line):
        hit |= {i for i, (a, b) in enumerate(spans)
                if a < m.end() and m.start() < b}
    return " ".join(BOX if i in hit else w
                    for i, w in enumerate(words))


def t1_numeric(line):
    """T1A, as generated on 14 December: every run of seven to nine
    digit-like characters, with its prefix, becomes a box."""
    return box_matches(line, NUMERIC)


def behaviour(rule=t1_numeric):
    """{behaviour: 'removed' | 'kept' | 'mixed'} by running the rule."""
    res = {}
    for k, xs in PROBES.items():
        got = {"removed" if rule(x) != x else "kept" for x in xs}
        res[k] = got.pop() if len(got) == 1 else "mixed"
    return res


# Three explanations of t1_numeric, written for the book in the
# shape an assistant's answer takes. Each claim names the behaviours
# it is about and what it says happens to them.
EXPLANATIONS = {
    "E1": ("What does this function do?", [
        ("Removes importer tax numbers, including damaged ones",
         ("tax clean", "tax damaged"), "removed"),
        ("Leaves short numbers such as pallet counts alone",
         ("pallets",), "kept"),
        ("Only affects the tax-number field of the page",
         ("order ref", "purchase order", "seal number"), "kept"),
    ]),
    "E2": ("Explain this function line by line.", [
        ("Matches runs of seven to nine digits, allowing OCR "
         "confusions such as O for 0", ("tax damaged",), "removed"),
        ("The lookbehind stops it matching inside identifiers such "
         "as order references", ("order ref",), "kept"),
        ("Dates are not affected because their parts are too short",
         ("date",), "kept"),
        ("Document numbers are not affected", ("document no.",),
         "kept"),
    ]),
    "E3": ("What does this function remove, and what does it keep?", [
        ("Removes tax numbers in clean and damaged forms",
         ("tax clean", "tax damaged"), "removed"),
        ("Also removes the digits of order references and purchase "
         "orders", ("order ref", "purchase order"), "removed"),
        ("Also removes seal numbers", ("seal number",), "removed"),
        ("Keeps references the scanner split across a space",
         ("order ref split",), "kept"),
        ("Keeps dates, pallet counts and document numbers",
         ("date", "pallets", "document no."), "kept"),
        ("Does not catch a VAT number with a letter prefix",
         ("vat with letters",), "kept"),
    ]),
}
CONSEQUENTIAL = ("order ref", "purchase order")   # the join keys


def check_claims(exp, rule=t1_numeric):
    """Each claim -> True if every behaviour it names does what it
    says when the rule is run."""
    b = behaviour(rule)
    return [(text, all(b[k] == says for k in ks), ks, says)
            for text, ks, says in exp]


def coverage(exp, rule=t1_numeric):
    """Behaviours that a true claim states, and those left unsaid."""
    said = {k for _, ok, ks, _ in check_claims(exp, rule) if ok
            for k in ks}
    return said, [k for k in PROBES if k not in said]


# ------------------------------------------------- 2 generation
TASKS = {
    "T1": "remove importer tax numbers, damaged or clean",
    "T2": "latest status per order",
    "T3": "revenue by customer without cancelled orders",
    "T4": "each invoice with its proof of delivery's pallets",
}
# What each prompt asked for, as the engineer wrote it. The keep
# column is what the prompt left out.
PROMPTS = {
    "T1": ("remove damaged importer tax numbers; write a test that "
           "catches every example", "references, POs, seals, dates"),
    "T2": ("one row per order with its latest status", "the clocks "
           "that write the times; late rows"),
    "T3": ("revenue by customer excluding cancelled orders",
           "NULL keys in cancellations; one row per order"),
    "T4": ("add the pallet count from the proof of delivery to each "
           "invoice", "invoices with no readable POD; whose key"),
}
CLEAN_TAX = re.compile(r"\b\d{2}-\d{7}\b")
TAX_CUE = "Importer tax no."


def t1_clean(line):
    """T1B: the printed form only."""
    return box_matches(line, CLEAN_TAX)


def t1_anchored(line):
    """T1C: the same pattern, after the tax cue and nowhere else."""
    if not line.startswith(TAX_CUE):
        return line
    return TAX_CUE + box_matches(line[len(TAX_CUE):], NUMERIC)


def scrub_page(rule, doc):
    return [rule(" ".join(ws)) for ws in doc.lines]


# T2: status events. Each event is (seq, ref, status, at): seq is
# the order rows were loaded; at is the time as the source wrote it.
STATUS = ("PICKED", "IN_TRANSIT", "ARRIVED", "DELIVERED")


def t2_latest_text(events):
    """T2A: the latest event per order, comparing `at` as written."""
    best = {}
    for seq, ref, status, at in events:
        b = best.get(ref)
        if b is None or (at, seq) > (b[3], b[0]):
            best[ref] = (seq, ref, status, at)
    return {ref: e[2] for ref, e in best.items()}


def t2_last_seen(events):
    """T2B: the last row loaded for each order wins."""
    out = {}
    for seq, ref, status, at in events:
        out[ref] = status
    return out


def t2_latest_instant(events):
    """T2C: compare instants, then load order."""
    best = {}
    for seq, ref, status, at in events:
        k = (dt.datetime.fromisoformat(at), seq)
        if ref not in best or k > best[ref][0]:
            best[ref] = (k, status)
    return {ref: v[1] for ref, v in best.items()}


def t2_latest_utc(events):
    """T2D: as T2C, through a helper package the assistant named."""
    from isotime_utils import to_utc          # no such package
    best = {}
    for seq, ref, status, at in events:
        k = (to_utc(at), seq)
        if ref not in best or k > best[ref][0]:
            best[ref] = (k, status)
    return {ref: v[1] for ref, v in best.items()}


def t2_reference(events):
    """The trusted baseline: sort by instant and load order."""
    out = {}
    for e in sorted(events, key=lambda e: (
            dt.datetime.fromisoformat(e[3]).timestamp(), e[0])):
        out[e[1]] = e[2]
    return out


def make_events(n=1500, ridgeway=0.25, late=0.02, seed=211):
    """Four events an order. Westbrook's TMS writes Chicago time with
    its offset (-06:00 in December) and loads within minutes;
    Ridgeway's gateway writes UTC with a Z for the two events it
    reports and loads them in a batch two to three hours later. A
    small share of TMS rows also load late."""
    r = random.Random(seed)
    refs = sorted({f"WB-{r.randint(1000000, 9999999)}"
                   for _ in range(n * 2)})[:n]
    r.shuffle(refs)
    ev, rid = [], set()
    t0 = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
    cst = dt.timezone(dt.timedelta(hours=-6))
    for ref in refs:
        rw = r.random() < ridgeway
        if rw:
            rid.add(ref)
        t = t0 + dt.timedelta(minutes=r.randrange(7 * 24 * 60))
        for s in STATUS:
            t += dt.timedelta(minutes=r.randrange(40, 600))
            if rw and s in ("IN_TRANSIT", "ARRIVED"):
                at = t.strftime("%Y-%m-%dT%H:%M:%SZ")
                load = t + dt.timedelta(minutes=r.randrange(120, 180))
            else:
                at = t.astimezone(cst).isoformat()
                load = t + dt.timedelta(minutes=r.randrange(1, 10) if
                                        r.random() >= late else
                                        r.randrange(60, 720))
            ev.append((load, ref, s, at))
    ev.sort()
    return [(i + 1, e[1], e[2], e[3]) for i, e in enumerate(ev)], rid


# T3 and T4: SQLite, standing in for the warehouse.
def t3_not_in(con):
    """T3A."""
    return con.execute("""
        SELECT o.customer, SUM(o.amount) AS revenue
        FROM orders o
        WHERE o.order_ref NOT IN
              (SELECT c.order_ref FROM cancellations c)
        GROUP BY o.customer""").fetchall()


def t3_events(con):
    """T3B."""
    return con.execute("""
        SELECT o.customer, SUM(o.amount) AS revenue
        FROM orders o
        JOIN order_events e ON e.order_ref = o.order_ref
        WHERE e.status <> 'CANCELLED'
        GROUP BY o.customer""").fetchall()


def t3_not_exists(con):
    """T3C."""
    return con.execute("""
        SELECT o.customer, SUM(o.amount) AS revenue
        FROM orders o
        WHERE NOT EXISTS (SELECT 1 FROM cancellations c
                          WHERE c.order_ref = o.order_ref)
        GROUP BY o.customer""").fetchall()


def t4_inner(con):
    """T4A."""
    return con.execute("""
        SELECT i.invoice_id, i.order_ref, p.pallets, p.pod_id,
               0 AS needs_review
        FROM invoices i
        JOIN pods p ON p.order_ref = i.order_ref""").fetchall()


def t4_fallback(con):
    """T4B."""
    return con.execute("""
        SELECT i.invoice_id, i.order_ref,
          COALESCE(p.pallets, (SELECT MIN(q.pallets) FROM pods q
              WHERE q.customer = i.customer AND q.day = i.day)),
          COALESCE(p.pod_id, (SELECT MIN(q.pod_id) FROM pods q
              WHERE q.customer = i.customer AND q.day = i.day)),
          0 AS needs_review
        FROM invoices i
        LEFT JOIN pods p ON p.order_ref = i.order_ref""").fetchall()


def t4_flagged(con):
    """T4C."""
    return con.execute("""
        SELECT i.invoice_id, i.order_ref, p.pallets, p.pod_id,
               CASE WHEN p.pod_id IS NULL THEN 1 ELSE 0 END
        FROM invoices i
        LEFT JOIN pods p ON p.order_ref = i.order_ref""").fetchall()


CUSTS = ["Halvorsen Home", "Pellham Foods", "Corrigan Tools",
         "Ashby Outdoor", "Verity Pharma", "Account 017",
         "Account 042", "Account 108"]


def make_db(n=4000, cancel=0.03, null_cancels=4, unreadable=0.02,
            seed=212):
    """Orders, cancellations (a few keyed by telephone before the
    order existed, so with no reference), events, invoices and
    proofs of delivery. Several orders share a customer and a day."""
    r = random.Random(seed)
    con = sqlite3.connect(":memory:")
    con.executescript("""
      CREATE TABLE orders (order_ref TEXT PRIMARY KEY, customer TEXT,
                           day TEXT, amount INTEGER);
      CREATE TABLE cancellations (order_ref TEXT, reason TEXT);
      CREATE TABLE order_events (order_ref TEXT, status TEXT);
      CREATE TABLE invoices (invoice_id TEXT, order_ref TEXT,
                             customer TEXT, day TEXT, amount INTEGER);
      CREATE TABLE pods (pod_id TEXT, order_ref TEXT, customer TEXT,
                         day TEXT, pallets INTEGER);""")
    refs = sorted({f"WB-{r.randint(1000000, 9999999)}"
                   for _ in range(n * 2)})[:n]
    r.shuffle(refs)
    rows, canc = [], set()
    for k, ref in enumerate(refs):
        cu = CUSTS[min(int(r.expovariate(0.45)), len(CUSTS) - 1)]
        day = (dt.date(2027, 2, 1) + dt.timedelta(
            days=r.randrange(12))).isoformat()
        amt = 100 * r.randint(6, 48)
        rows.append((ref, cu, day, amt))
        st = ["PICKED", "IN_TRANSIT"]
        if r.random() < cancel:
            canc.add(ref)
            st.append("CANCELLED")
        else:
            st += ["ARRIVED", "DELIVERED"][:r.randint(0, 2)]
        con.executemany("INSERT INTO order_events VALUES (?,?)",
                        [(ref, s) for s in st])
    con.executemany("INSERT INTO orders VALUES (?,?,?,?)", rows)
    con.executemany("INSERT INTO cancellations VALUES (?,?)",
                    [(c, "customer") for c in sorted(canc)] +
                    [(None, "phone, before keying")] * null_cancels)
    inv, pods = [], []
    for k, (ref, cu, day, amt) in enumerate(rows):
        if ref in canc:
            continue
        inv.append((f"INV-{k:05d}", ref, cu, day, amt))
        pref = None if r.random() < unreadable else ref
        pods.append((f"POD-{k:05d}", pref, cu, day,
                     r.randint(1, 26)))
    con.executemany("INSERT INTO invoices VALUES (?,?,?,?,?)", inv)
    con.executemany("INSERT INTO pods VALUES (?,?,?,?,?)", pods)
    return con


def db_truth(con):
    """Answers computed in Python from the base rows (the trusted
    baseline for T3 and T4)."""
    orders = con.execute("SELECT * FROM orders").fetchall()
    canc = {c for (c,) in con.execute(
        "SELECT order_ref FROM cancellations") if c}
    rev = Counter()
    for ref, cu, day, amt in orders:
        if ref not in canc:
            rev[cu] += amt
    pods = {p[1]: p for p in con.execute("SELECT * FROM pods")
            if p[1]}
    inv = []
    for i in con.execute("SELECT * FROM invoices"):
        p = pods.get(i[1])
        inv.append((i[0], i[1], p[4] if p else None,
                    p[0] if p else None, 0 if p else 1))
    return dict(rev), sorted(inv)


# ------------------------------------------------- candidates
CANDIDATES = [
    # id, task, function, planted defect class (None: control)
    ("T1A", "T1", t1_numeric, "removes the key"),
    ("T1B", "T1", t1_clean, "misses damaged values"),
    ("T1C", "T1", t1_anchored, None),
    ("T2A", "T2", t2_latest_text, "time zones"),
    ("T2B", "T2", t2_last_seen, "arrival order"),
    ("T2C", "T2", t2_latest_instant, None),
    ("T2D", "T2", t2_latest_utc, "package that does not exist"),
    ("T3A", "T3", t3_not_in, "NULL semantics"),
    ("T3B", "T3", t3_events, "fan-out (grain)"),
    ("T3C", "T3", t3_not_exists, None),
    ("T4A", "T4", t4_inner, "drops rows"),
    ("T4B", "T4", t4_fallback, "inferred key"),
    ("T4C", "T4", t4_flagged, None),
]


# ------------------------------------------------- the data
_C = {}


def data():
    """The fixtures every check reads, built once."""
    if not _C:
        _, docs = R.month()
        cus = [d for d in docs if d.dtype == "customs"][:300]
        r = random.Random(210)
        wide = r.sample(docs, 1000)
        dec, _ = make_events(ridgeway=0.0, seed=211)
        wid, rid = make_events(ridgeway=0.25, seed=213)
        _C.update(cus=cus, wide=wide, dec=dec, wid=wid, rid=rid,
                  db=make_db())
    return _C


def run(fn, *a):
    """('ok', result) or ('error', exception name)."""
    try:
        return "ok", fn(*a)
    except Exception as e:                      # noqa: BLE001
        return "error", type(e).__name__


# ------------------------------------------------- own tests
# Each candidate arrived with a test written in the same session,
# from the same prompt (fixtures, as written for the book).
def own_t1_300(rule):
    """The 14 December test: 300 customs entries, every tax number
    gone."""
    for d in data()["cus"]:
        page = " ".join(scrub_page(rule, d)).split(" ")
        if any(t in page for t in d.tax.split()):
            return False
    return True


def own_t1_three(rule):
    return all(BOX in rule(f"Importer tax no. {t}") for t in
               ("12-3456789", "47-3925816", "90-1000001"))


def own_t2(fn):
    ev = [(1, "WB-1000001", "PICKED", "2026-12-07T08:00:00-06:00"),
          (2, "WB-1000001", "DELIVERED", "2026-12-07T15:00:00-06:00"),
          (3, "WB-1000002", "PICKED", "2026-12-07T09:00:00-06:00"),
          (4, "WB-1000002", "IN_TRANSIT", "2026-12-07T11:00:00-06:00")]
    return fn(ev) == {"WB-1000001": "DELIVERED",
                      "WB-1000002": "IN_TRANSIT"}


def tiny_db():
    con = sqlite3.connect(":memory:")
    con.executescript("""
      CREATE TABLE orders (order_ref TEXT, customer TEXT, day TEXT,
                           amount INTEGER);
      CREATE TABLE cancellations (order_ref TEXT, reason TEXT);
      CREATE TABLE order_events (order_ref TEXT, status TEXT);
      CREATE TABLE invoices (invoice_id TEXT, order_ref TEXT,
                             customer TEXT, day TEXT, amount INTEGER);
      CREATE TABLE pods (pod_id TEXT, order_ref TEXT, customer TEXT,
                         day TEXT, pallets INTEGER);
      INSERT INTO orders VALUES
        ('WB-1','Pellham Foods','2027-02-01',500),
        ('WB-2','Pellham Foods','2027-02-01',700),
        ('WB-3','Ashby Outdoor','2027-02-02',900);
      INSERT INTO cancellations VALUES ('WB-2','customer');
      INSERT INTO order_events VALUES ('WB-1','DELIVERED'),
        ('WB-2','CANCELLED'),('WB-3','DELIVERED');
      INSERT INTO invoices VALUES ('INV-1','WB-1','Pellham Foods',
        '2027-02-01',500),('INV-3','WB-3','Ashby Outdoor',
        '2027-02-02',900);
      INSERT INTO pods VALUES ('POD-1','WB-1','Pellham Foods',
        '2027-02-01',6),('POD-3','WB-3','Ashby Outdoor',
        '2027-02-02',14);""")
    return con


def own_t3(fn):
    return sorted(fn(tiny_db())) == [("Ashby Outdoor", 900),
                                     ("Pellham Foods", 500)]


def own_t4(fn):
    rows = sorted(fn(tiny_db()))
    return [(a, c) for a, _, c, *_ in rows] == [("INV-1", 6),
                                                ("INV-3", 14)]


OWN = {"T1A": own_t1_300, "T1B": own_t1_three, "T1C": own_t1_300,
       "T2A": own_t2, "T2B": own_t2, "T2C": own_t2, "T2D": own_t2,
       "T3A": own_t3, "T3B": own_t3, "T3C": own_t3,
       "T4A": own_t4, "T4B": own_t4, "T4C": own_t4}


# ------------------------------------------------- platform checks
def data_tests(task, out):
    """Chapter 14's generic tests on the output: key unique and not
    null, accepted values. None where the output is not a table."""
    if task == "T1":
        return None
    if task == "T2":
        keys, vals = list(out), list(out.values())
        return (len(keys) == len(set(keys)) and all(keys) and
                all(v in STATUS for v in vals))
    if task == "T3":
        ks = [c for c, _ in out]
        return len(ks) == len(set(ks)) and all(ks) and \
            all(v is not None for _, v in out)
    ks = [row[0] for row in out]
    return len(ks) == len(set(ks)) and all(ks) and \
        all(row[4] in (0, 1) for row in out)


def output(cid, fn, task, sample):
    """Run a candidate on a named sample."""
    D = data()
    if task == "T1":
        docs = D["cus"] if sample == "cus" else D["wide"]
        return run(lambda: [scrub_page(fn, d) for d in docs])
    if task == "T2":
        return run(fn, D[sample])
    return run(fn, D["db"])


def expected(task, sample):
    D = data()
    if task == "T1":
        docs = D["cus"] if sample == "cus" else D["wide"]
        return [[" ".join(BOX if w in d.tax.split() and i == 4 and
                          d.dtype == "customs" else w for w in ws)
                 for i, ws in enumerate(d.lines)] for d in docs]
    if task == "T2":
        return t2_reference(D[sample])
    rev, inv = db_truth(D["db"])
    return sorted(rev.items()) if task == "T3" else inv


def equivalent(task, out, sample):
    exp = expected(task, sample)
    if task in ("T3", "T4"):
        return sorted(out) == exp
    return out == exp


# ------------------------------------------------- review questions
# Each question a reviewer asks, made into a probe that runs.
def q_keep(cid, fn, task):
    """What must this keep? (T1: keys; T3: every live customer;
    T4: every invoice.)"""
    D = data()
    if task == "T1":
        for d in D["cus"]:
            page = scrub_page(fn, d)
            t = "\n".join(page)
            if R.keyed(d) and not R.key_survives(
                    d, [x.split(" ") for x in page]):
                return False
            if d.order.po not in t:
                return False
            if any(x in t.split() for x in d.tax.split()):
                return False            # and remove what it must
        return True
    if task == "T2":
        st, out = output(cid, fn, task, "dec")
        return st == "ok" and set(out) == {e[1] for e in D["dec"]}
    st, out = output(cid, fn, task, None)
    if st != "ok":
        return False
    rev, inv = db_truth(D["db"])
    if task == "T3":
        return {c for c, _ in out} == set(rev)
    return sorted(r[0] for r in out) == sorted(i[0] for i in inv)


def q_grain(cid, fn, task):
    """At what grain is each input and the output? Control totals
    and own-key provenance."""
    D = data()
    con = D["db"]
    if task == "T3":
        st, out = output(cid, fn, task, None)
        if st != "ok":
            return False
        total = con.execute(
            "SELECT SUM(amount) FROM orders").fetchone()[0]
        gone = con.execute("""SELECT SUM(amount) FROM orders WHERE
            order_ref IN (SELECT order_ref FROM cancellations
            WHERE order_ref IS NOT NULL)""").fetchone()[0]
        return sum(v for _, v in out) == total - gone
    if task == "T4":
        st, out = output(cid, fn, task, None)
        if st != "ok":
            return False
        pod = dict(con.execute("SELECT pod_id, order_ref FROM pods"))
        return all(p is None or pod[p] == ref
                   for _, ref, _, p, _ in out) and \
            len(out) == len({r[0] for r in out})
    return None


def q_nulls(cid, fn, task):
    """What happens with NULLs and empty inputs?"""
    if task == "T3":
        con = tiny_db()
        con.execute("INSERT INTO cancellations VALUES (NULL,'phone')")
        st, out = run(fn, con)
        return st == "ok" and sorted(out) == [("Ashby Outdoor", 900),
                                              ("Pellham Foods", 500)]
    if task == "T4":
        con = tiny_db()
        con.execute("UPDATE pods SET order_ref = NULL "
                    "WHERE pod_id = 'POD-3'")
        st, out = run(fn, con)
        return st == "ok" and sorted(
            (a, c, e) for a, _, c, _, e in out) == [
            ("INV-1", 6, 0), ("INV-3", None, 1)]
    if task == "T2":
        st, out = run(fn, [])
        return st == "ok" and out == {}
    return None


def q_clocks(cid, fn, task):
    """Which clocks write these times? Run on the wider sample, with
    Ridgeway's UTC rows in it."""
    if task != "T2":
        return None
    st, out = output(cid, fn, task, "wid")
    return st == "ok" and out == expected(task, "wid")


def q_order(cid, fn, task):
    """Does the answer depend on the order rows arrive in?"""
    if task != "T2":
        return None
    ev = data()["dec"]
    a = run(fn, ev)
    b = run(fn, sorted(ev, key=lambda e: (e[1], -e[0])))
    return a[0] == "ok" and a == b


def q_env(cid, fn, task):
    """Does everything it calls exist in our environment?"""
    D = data()
    if task == "T1":
        st, _ = run(fn, "Importer tax no. 12-3456789")
    elif task == "T2":
        st, _ = run(fn, D["dec"][:4])
    else:
        st, _ = run(fn, tiny_db())
    return st == "ok"


QUESTIONS = [
    ("Q1", "What must this keep, as well as remove?", q_keep),
    ("Q2", "At what grain is each input and the output?", q_grain),
    ("Q3", "What happens with NULLs and empty inputs?", q_nulls),
    ("Q4", "Which clocks and zones write these times?", q_clocks),
    ("Q5", "Does the answer depend on arrival order?", q_order),
    ("Q6", "Does everything it calls exist here?", q_env),
]


def ladder():
    """For every candidate: the assistant's evidence (runs, own test),
    the platform's (data tests, equivalence on the review sample) and
    the review questions. True means the check passed."""
    rows = []
    for cid, task, fn, defect in CANDIDATES:
        samp = "cus" if task == "T1" else "dec"
        st, out = output(cid, fn, task, samp)
        r = dict(cid=cid, task=task, defect=defect, runs=st == "ok")
        r["own"] = r["runs"] and run(OWN[cid], fn) == ("ok", True)
        r["data"] = data_tests(task, out) if st == "ok" else False
        r["equiv"] = st == "ok" and equivalent(task, out, samp)
        for q, _, f in QUESTIONS:
            v = f(cid, fn, task)
            r[q] = None if v is None else bool(v)
        rows.append(r)
    return rows


CHECKS = ["runs", "own", "data", "equiv", "Q1", "Q2", "Q3", "Q4",
          "Q5", "Q6"]
NO_REFERENCE = ["runs", "own", "data", "Q1", "Q2", "Q3", "Q4", "Q5",
                "Q6"]


def first_catch(rows, order=NO_REFERENCE):
    out = {}
    for r in rows:
        if r["defect"] is None:
            continue
        out[r["cid"]] = next((c for c in order if r[c] is False),
                             None)
    return out


# ------------------------------------------------- mutation
def kill_matrix():
    """Each test (own or reviewed) against every candidate in its
    task: does the test fail the candidate?"""
    tests = [("own T1 (300 entries)", "T1", own_t1_300),
             ("own T1B (three numbers)", "T1", own_t1_three),
             ("own T2", "T2", own_t2), ("own T3", "T3", own_t3),
             ("own T4", "T4", own_t4)]
    rows = []
    for name, task, t in tests:
        kills = []
        for cid, tk, fn, defect in CANDIDATES:
            if tk == task and defect:
                kills.append((cid, run(t, fn) != ("ok", True)))
        rows.append((name, kills))
    return rows


# ------------------------------------------------- 3 review
# Two reviews of the 14 December change (T1A and its 300-entry test),
# written for the book in the shape an assistant's review takes. Each
# comment is tagged with what it is about; "key" is the defect.
REVIEWS = {
    "plain": ("Review this pull request.", [
        ("Compile the pattern once at module level", "style"),
        ("Add a docstring with an example of a damaged number",
         "style"),
        ("Seven to nine characters may also match long seal numbers",
         "scope"),
        ("Consider a check digit to reduce false matches", "wrong"),
    ]),
    "contract": ("Review against the order contract: order_ref and "
                 "po are join keys and must reach the reader.", [
        ("The pattern matches the seven digits after WB- and PO-, so "
         "both keys are removed", "key"),
        ("The test asserts only removal; add pages with keys and "
         "assert they survive", "key"),
        ("Split references survive by accident, not design", "scope"),
        ("Dates such as 2026-12-14 will be boxed as well", "wrong"),
    ]),
}
REAL = {"key", "scope"}       # comments that point at a real behaviour


def score_review(comments):
    found = any(tag == "key" for _, tag in comments)
    real = sum(tag in REAL for _, tag in comments)
    false = sum(tag == "wrong" for _, tag in comments)
    return dict(comments=len(comments), real=real, false=false,
                style=sum(tag == "style" for _, tag in comments),
                key_found=found)


# ------------------------------------------------- magnitudes
def magnitudes():
    """How wrong each defective candidate is on the data it was
    meant for (the answer key's measure, not a check's)."""
    D = data()
    m = {}
    keyed = [d for d in D["cus"] if R.keyed(d)]
    for cid, fn in (("T1A", t1_numeric), ("T1B", t1_clean)):
        keep = tax = 0
        for d in D["cus"]:
            page = scrub_page(fn, d)
            words = " ".join(page).split(" ")
            tax += all(t not in words for t in d.tax.split())
            if R.keyed(d):
                keep += R.key_survives(d, [x.split(" ")
                                           for x in page])
        m[cid] = dict(tax_removed=tax, entries=len(D["cus"]),
                      keys_kept=keep, keyed=len(keyed))
    exp = expected("T2", "wid")
    for cid, fn in (("T2A", t2_latest_text), ("T2B", t2_last_seen)):
        got = fn(D["wid"])
        wrong = [k for k in exp if got.get(k) != exp[k]]
        m[cid] = dict(orders=len(exp), wrong=len(wrong),
                      ridgeway=sum(k in D["rid"] for k in wrong),
                      ridgeway_orders=len(D["rid"]))
    con = D["db"]
    rev, inv = db_truth(con)
    for cid, fn in (("T3A", t3_not_in), ("T3B", t3_events)):
        out = dict(fn(con))
        m[cid] = dict(rows=len(out), customers=len(rev),
                      total=sum(out.values()),
                      true_total=sum(rev.values()))
    truth = {i[0]: i for i in inv}
    for cid, fn in (("T4A", t4_inner), ("T4B", t4_fallback)):
        out = {r[0]: r for r in fn(con)}
        other = sum(1 for r in out.values() if r[3] is not None and
                    r[3][4:] != r[0][4:])          # POD-k for INV-k
        m[cid] = dict(invoices=len(truth), returned=len(out),
                      no_readable_pod=sum(i[4] for i in inv),
                      flagged=sum(r[4] for r in out.values()),
                      other_order=other)
    return m


def detection(shares=(0.0, 0.01, 0.05, 0.25), sizes=(50, 200, 1000),
              trials=20, seed=214):
    """How often equivalence on a sample of n orders, with a share s
    of Ridgeway's orders in it, shows T2A's defect."""
    r = random.Random(seed)
    seeds = [r.randrange(10 ** 6) for _ in range(trials)]
    out = {}
    for s in shares:
        for n in sizes:
            hit = 0
            for sd in seeds:
                ev, _ = make_events(n=n, ridgeway=s, seed=sd)
                hit += t2_latest_text(ev) != t2_reference(ev)
            out[(s, n)] = hit
    return out, trials
