"""Chapter 22: migrating the ETL estate. Capture, translate, prove
equivalence, sign.

No model is called. The "translations" in this module are SQL written
for the book in the shape a model's translation of a legacy job takes,
each labelled; four are correct and eight carry one planted difference
(seven defects and one legacy bug the translation does not copy). The
legacy jobs are Python functions that stand in for the legacy tool's
engine, with its semantics written down: blanks at the end of a code
are ignored, an empty string is a missing value, NULL sorts last,
division of whole numbers keeps the fraction, money is rounded half to
even. SQLite stands in for the lakehouse engine and brings its own
semantics, which are SQLite's, not the legacy tool's.

What is computed is real: each job and its translation run over the
same captured inputs, replayed night by night from the same starting
state, and a keyed diff compares the two output tables.

  1 the estate (2,100 jobs, triage)      make_estate, triage
  2 a month of inputs (March 2027)       make_month, probe_set
  3 twelve legacy jobs, twelve
    translations                         JOBS, LEGACY, TRANSLATION
  4 replay and diff                      replay, diff, aggregates
  5 coverage                             CONDITIONS, conditions_in,
                                         coverage
  6 sign-off                             SignOff, check_signoff

Seeds 220 to 224. Every rate is an assumption (configs/ch22.yaml).
"""
import datetime as dt
import random
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN

# ------------------------------------------------------ 1 the estate
KINDS = {"copy": 0.38, "transform": 0.47, "script": 0.15}


def make_estate(n=2100, untouched=41, untouched_live=12, seed=220):
    """The nightly estate as an inventory: one record per job.

    readers: distinct readers of the job's output in the last 90 days
    (from the lineage store, Chapter 14); paid: the output feeds a
    figure someone is billed, paid or measured on."""
    rnd = random.Random(seed)
    jobs = []
    for i in range(n):
        kind = rnd.choices(list(KINDS), list(KINDS.values()))[0]
        steps = {"copy": rnd.randint(1, 3), "transform":
                 rnd.randint(2, 14), "script": rnd.randint(4, 30)}[kind]
        readers = 0 if rnd.random() < 0.17 else rnd.randint(1, 40)
        year = rnd.choice(range(2021, 2027))
        paid = readers > 0 and rnd.random() < 0.22
        jobs.append(dict(job=f"N{i + 1:04d}", kind=kind, steps=steps,
                         readers=readers, changed=year, paid=paid))
    old = rnd.sample(range(n), untouched)
    for k, i in enumerate(old):
        j = jobs[i]
        j["changed"] = rnd.choice(range(2012, 2021))
        if k >= untouched_live:
            j["readers"], j["paid"] = 0, False
        else:
            j["kind"] = "transform"
            j["steps"] = max(j["steps"], 2)
            if j["readers"] == 0:
                j["readers"] = rnd.randint(1, 12)
    return jobs


def triage(job):
    """Where a job goes. Retire it if nothing reads it; a straight copy
    goes through a rule-based translator; a transform is translated
    and must pass the harness; a script step is rewritten by hand."""
    if job["readers"] == 0:
        return "retire"
    return {"copy": "rules", "transform": "translate",
            "script": "rewrite"}[job["kind"]]


# ------------------------------------------------ 2 a month of inputs
SITES = {"Joliet": "JOL", "Aurora": "AUR", "Gary": "GRY",
         "Elgin": "ELG", "Rockford": "RFD"}
REGION = {"JOL": "South", "AUR": "West", "GRY": "Indiana",
          "ELG": "North", "RFD": "North"}
CUSTOMERS = [f"C{k:02d}" for k in range(1, 9)]
FREE = 120          # minutes of free time at a dock before detention
QUARTER = 1875      # detention per quarter hour, in cents ($18.75)


def day(s):
    return dt.date.fromisoformat(s)


def make_month(year=2027, month=3, per_night=600, seed=221):
    """A month of moves (one row per trailer move) and the credit notes
    issued on the month's last night. Every rate is an assumption.

    Gary's old warehouse system pads depot codes to five characters;
    customer C07 sends its moves by EDI on Fridays only, with an empty
    string for a missing PO; C05 is billed per kilogram, so its amounts
    carry a third decimal; the weighbridge at Joliet uploads weekend
    moves on Monday night; 0.05% of scans have no time."""
    rnd = random.Random(seed)
    first = dt.date(year, month, 1)
    nights = [first + dt.timedelta(d) for d in range(31)
              if (first + dt.timedelta(d)).month == month]
    moves, credits = [], []
    for n in nights:
        for i in range(per_night):
            site = rnd.choice(list(SITES))
            code = SITES[site]
            if site == "Gary":
                code = code.ljust(5)
            cust = rnd.choice([c for c in CUSTOMERS if c != "C07"])
            if n.weekday() == 4 and rnd.random() < 0.08:
                cust = "C07"
            po = f"PO{rnd.randint(10000, 99999)}"
            if rnd.random() < 0.02:
                po = "" if cust == "C07" else None
            cap = rnd.choice([26, 26, 30])
            pallets = rnd.randint(4, cap)
            if cust == "C05":
                mills = rnd.randint(80000, 900000)
            else:
                mills = rnd.randint(8000, 90000) * 10
            stay = rnd.randint(30, 400)
            due = rnd.randint(300, 1300)
            late = rnd.random() < 0.12
            arrived = due + (rnd.randint(16, 240) if late
                             else rnd.randint(-60, 15))
            status = "cancelled" if rnd.random() < 0.02 else "delivered"
            if status == "cancelled":
                arrived = None
            if rnd.random() < 0.0005:
                scan = None
            else:
                scan = rnd.randint(0, 1439)
            loaded = n
            if site == "Joliet" and n.weekday() >= 5 and \
                    rnd.random() < 0.25:
                loaded = n + dt.timedelta(7 - n.weekday())
            moves.append(dict(
                move=f"M{n.day:02d}{i:04d}", night=n.isoformat(),
                loaded=loaded.isoformat(), site=site, depot=code,
                customer=cust, po=po, pallets=pallets, capacity=cap,
                mills=mills, stay=stay, due=due, arrived=arrived,
                status=status, scan=scan))
    last = nights[-1].isoformat()
    pool = [m for m in moves if m["status"] == "delivered"
            and m["customer"] in ("C02", "C04", "C06")]
    for k, m in enumerate(rnd.sample(pool, 4)):
        for _ in range(2 if k < 2 else 1):
            credits.append(dict(
                credit=f"CR{len(credits) + 1:03d}", move=m["move"],
                customer=m["customer"], night=last,
                mills=rnd.randint(2000, 40000) * 10))
    return dict(nights=[n.isoformat() for n in nights], moves=moves,
                credits=credits)


def probe_set():
    """Characterisation probes: a few rows written by hand, one for each
    condition on Ray Marchant's list, over four nights that include a
    Friday, a weekend, a Monday load and a month end. The legacy job's
    answer on them is recorded as the expected output."""
    base = dict(site="Elgin", depot="ELG", customer="C01", po="PO10001",
                pallets=13, capacity=26, mills=400000, stay=90, due=600,
                arrived=600, status="delivered", scan=300)
    rows = [
        dict(base, move="P01", night="2027-02-26",
             loaded="2027-02-26"),
        dict(base, move="P02", night="2027-02-26", loaded="2027-02-26",
             customer="C07", po=""),
        dict(base, move="P03", night="2027-02-26", loaded="2027-02-26",
             scan=None),
        dict(base, move="P04", night="2027-02-26", loaded="2027-02-26",
             site="Gary", depot="GRY  "),
        dict(base, move="P05", night="2027-02-26", loaded="2027-02-26",
             customer="C05", mills=123425),
        dict(base, move="P06", night="2027-02-26", loaded="2027-02-26",
             status="cancelled", arrived=None),
        dict(base, move="P07", night="2027-02-27", loaded="2027-03-01",
             site="Joliet", depot="JOL", pallets=7, stay=211),
        dict(base, move="P08", night="2027-02-28", loaded="2027-02-28",
             customer="C02", mills=250000),
        dict(base, move="P09", night="2027-03-01", loaded="2027-03-01",
             pallets=5, capacity=30),
    ]
    credits = [dict(credit="PR1", move="P08", customer="C02",
                    night="2027-02-28", mills=10000),
               dict(credit="PR2", move="P08", customer="C02",
                    night="2027-02-28", mills=20000)]
    return dict(nights=["2027-02-26", "2027-02-27", "2027-02-28",
                        "2027-03-01"], moves=rows, credits=credits)


# ------------------------------------- 3 legacy jobs and translations
def month_end(s):
    return (day(s) + dt.timedelta(1)).month != day(s).month


def cents(mills):
    """The legacy tool's money rounding: half to even."""
    return int((Decimal(mills) / 10).quantize(
        Decimal(1), rounding=ROUND_HALF_EVEN))


def missing(v):
    """The legacy tool's missing value: NULL or an empty string."""
    return v is None or v == ""


def seen(m, run):
    return m["loaded"] <= run


# Each legacy job takes the moves (and credits) visible on the run night
# and returns the partitions it writes, as {key: row}.
def L01(ms, cs, run):     # detention charges, rounded to the quarter
    out = {}
    for m in ms:
        if m["night"] == run and m["stay"] > FREE:
            q = int(Decimal(m["stay"] - FREE) / 15 + Decimal("0.5"))
            out[(run, m["move"])] = (q * QUARTER,)
    return out


def L02(ms, cs, run):     # first scan of each customer's night
    out, best = {}, {}
    for m in ms:
        if m["night"] != run:
            continue
        k = (run, m["customer"])
        t = 10 ** 9 if m["scan"] is None else m["scan"]
        if k not in best or t < best[k][0]:
            best[k] = (t, m["scan"], m["move"])
    for k, (_, scan, move) in best.items():
        out[k] = (scan, move)
    return out


def L03(ms, cs, run):     # pallets by region
    out = Counter()
    for m in ms:
        if m["night"] == run:
            out[(run, REGION.get(m["depot"].rstrip(), "UNKNOWN"))] += \
                m["pallets"]
    return {k: (v,) for k, v in out.items()}


def L04(ms, cs, run):     # moves with no PO, by customer
    out = Counter()
    for m in ms:
        if m["night"] == run and missing(m["po"]):
            out[(run, m["customer"])] += 1
    return {k: (v,) for k, v in out.items()}


def L05(ms, cs, run):     # trailer fill by site, per cent to one place
    tot = defaultdict(lambda: [0, 0])
    for m in ms:
        if m["night"] == run:
            t = tot[(run, m["site"])]
            t[0] += m["pallets"]
            t[1] += m["capacity"]
    return {k: (round(1000 * p / c),) for k, (p, c) in tot.items()}


def L06(ms, cs, run):     # billed amount per move, in cents
    return {(run, m["move"]): (cents(m["mills"]),) for m in ms
            if m["night"] == run and m["status"] == "delivered"}


def L07(ms, cs, run):     # pallets by night, last three nights rebuilt
    out = Counter()
    lo = (day(run) - dt.timedelta(2)).isoformat()
    for m in ms:
        if lo <= m["night"] <= run:
            out[(m["night"], m["site"])] += m["pallets"]
    return {k: (v,) for k, v in out.items()}


def L08(ms, cs, run):     # customer balance to date, in mills
    start = day(run).replace(day=1).isoformat()
    bal = Counter()
    for m in ms:
        if start <= m["night"] <= run and m["status"] == "delivered":
            bal[m["customer"]] += m["mills"]
    for c in cs:
        if start <= c["night"] <= run:
            bal[c["customer"]] -= c["mills"]
    return {(run, k): (v,) for k, v in bal.items()}


def L09(ms, cs, run):     # on time against due, by customer
    out = defaultdict(lambda: [0, 0])
    for m in ms:
        if m["night"] != run:
            continue
        t = out[(run, m["customer"])]
        arrived = m["arrived"] if m["arrived"] is not None else 0
        t[0] += arrived <= m["due"] + 15
        t[1] += 1
    return {k: tuple(v) for k, v in out.items()}


def L10(ms, cs, run):     # pallets by site
    out = Counter()
    for m in ms:
        if m["night"] == run:
            out[(run, m["site"])] += m["pallets"]
    return {k: (v,) for k, v in out.items()}


def L11(ms, cs, run):     # moves by customer
    out = Counter(m["customer"] for m in ms if m["night"] == run)
    return {(run, k): (v,) for k, v in out.items()}


def L12(ms, cs, run):     # longest stay by site
    out = {}
    for m in ms:
        if m["night"] == run:
            k = (run, m["site"])
            out[k] = max(out.get(k, 0), m["stay"])
    return {k: (v,) for k, v in out.items()}


LEGACY = dict(J01=L01, J02=L02, J03=L03, J04=L04, J05=L05, J06=L06,
              J07=L07, J08=L08, J09=L09, J10=L10, J11=L11, J12=L12)

# The translations: written for the book, labelled as a model's output
# would be. Each reads the visible moves (loaded <= :run) and returns
# the same keys as its legacy job. Comments name the planted difference.
VIS = "(SELECT * FROM moves WHERE loaded <= :run) "
TRANSLATION = {
    "J01": "SELECT night, move, CAST(ROUND((stay - 120) / 15.0) AS INT)"
           " * 1875 FROM " + VIS + "WHERE night = :run AND stay > 120",
    # NULL sorts first in an ascending order here; last in the legacy
    # tool
    "J02": "SELECT night, customer, scan, move FROM (SELECT *,"
           " ROW_NUMBER() OVER (PARTITION BY customer ORDER BY scan) rn"
           " FROM " + VIS + "WHERE night = :run) WHERE rn = 1",
    # '=' compares every character, trailing blanks included
    "J03": "SELECT m.night, COALESCE(d.region, 'UNKNOWN'),"
           " SUM(m.pallets) FROM " + VIS + "m LEFT JOIN depots d"
           " ON d.code = m.depot WHERE m.night = :run"
           " GROUP BY 1, 2",
    # an empty string is a value here, not a missing one
    "J04": "SELECT night, customer, COUNT(*) FROM " + VIS +
           "WHERE night = :run AND po IS NULL GROUP BY 1, 2",
    # whole-number division drops the fraction here
    "J05": "SELECT night, site, CAST(ROUND(1000 * SUM(pallets) /"
           " SUM(capacity)) AS INT) FROM " + VIS +
           "WHERE night = :run GROUP BY 1, 2",
    # ROUND() rounds a half away from zero here; half to even there
    "J06": "SELECT night, move, CAST(ROUND(mills / 10.0) AS INT) FROM "
           + VIS + "WHERE night = :run AND status = 'delivered'",
    # the lookback is two nights, not three partitions
    "J07": "SELECT night, site, SUM(pallets) FROM " + VIS +
           "WHERE night > date(:run, '-2 day') GROUP BY 1, 2",
    # joins credit notes to moves; a move with two notes counts twice
    "J08": "SELECT :run, m.customer, SUM(m.mills) -"
           " COALESCE(SUM(c.mills), 0) FROM " + VIS +
           "m LEFT JOIN credits c"
           " ON c.move = m.move AND c.night <= :run"
           " AND c.night >= date(:run, 'start of month')"
           " WHERE m.night BETWEEN date(:run, 'start of month')"
           " AND :run"
           " AND m.status = 'delivered' GROUP BY 2",
    # a cancelled move has no arrival; the legacy tool counted it on
    # time
    "J09": "SELECT night, customer, SUM(arrived IS NOT NULL AND"
           " arrived <= due + 15), COUNT(*) FROM " + VIS +
           "WHERE night = :run GROUP BY 1, 2",
    "J10": "SELECT night, site, SUM(pallets) FROM " + VIS +
           "WHERE night = :run GROUP BY 1, 2",
    "J11": "SELECT night, customer, COUNT(*) FROM " + VIS +
           "WHERE night = :run GROUP BY 1, 2",
    "J12": "SELECT night, site, MAX(stay) FROM " + VIS +
           "WHERE night = :run GROUP BY 1, 2",
}

# J09 again, after the gate's rule (migrate first, fix second): the
# legacy tool's default for a missing arrival copied, and said so.
J09_BUG_FOR_BUG = ("SELECT night, customer, SUM(COALESCE(arrived, 0)"
                   " <= due + 15), COUNT(*) FROM " + VIS +
                   "WHERE night = :run GROUP BY 1, 2")

JOBS = {
    "J01": ("detention charges", ("stay",), None),
    "J02": ("first scan of the night", ("scan",), "NULL order"),
    "J03": ("pallets by region", ("depot",), "trailing blanks"),
    "J04": ("moves with no PO", ("po",), "empty string"),
    "J05": ("trailer fill by site", ("pallets", "capacity"),
            "whole-number division"),
    "J06": ("billed amount per move", ("mills",), "rounding mode"),
    "J07": ("pallets by night, rebuilt", ("loaded",), "lookback"),
    "J08": ("customer balance to date", ("credits",), "fan-out"),
    "J09": ("on time by customer", ("arrived", "status"),
            "legacy bug not copied"),
    "J10": ("pallets by site", ("pallets",), None),
    "J11": ("moves by customer", ("customer",), None),
    "J12": ("longest stay by site", ("stay",), None),
}
COLS = ("move", "night", "loaded", "site", "depot", "customer", "po",
        "pallets", "capacity", "mills", "stay", "due", "arrived",
        "status", "scan")


def connect(data):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE moves (" + ", ".join(COLS) + ")")
    db.executemany("INSERT INTO moves VALUES (" +
                   ", ".join("?" * len(COLS)) + ")",
                   [tuple(m[c] for c in COLS) for m in data["moves"]])
    db.execute("CREATE TABLE credits (credit, move, customer, night,"
               " mills)")
    db.executemany("INSERT INTO credits VALUES (?, ?, ?, ?, ?)",
                   [(c["credit"], c["move"], c["customer"], c["night"],
                     c["mills"]) for c in data["credits"]])
    db.execute("CREATE TABLE depots (code, region)")
    db.executemany("INSERT INTO depots VALUES (?, ?)", REGION.items())
    return db


def translated(job, db, run, sql=None):
    rows = db.execute(sql or TRANSLATION[job], {"run": run}).fetchall()
    return {(r[0], r[1]): tuple(r[2:]) for r in rows}


# -------------------------------------------------- 4 replay and diff
def replay(job, data, nights, start=None, db=None, sql=None):
    """Run a job and its translation night by night over the captured
    inputs, each from the same starting state, and return both output
    tables. A partition a run writes replaces the one before it."""
    db = db or connect(data)
    old, new = dict(start or {}), dict(start or {})
    for run in nights:
        ms = [m for m in data["moves"] if seen(m, run)]
        cs = [c for c in data["credits"] if c["night"] <= run]
        for side, out in ((old, LEGACY[job](ms, cs, run)),
                          (new, translated(job, db, run, sql))):
            for night in {k[0] for k in out}:
                for k in [k for k in side if k[0] == night]:
                    del side[k]
            side.update(out)
    return old, new


def unequal(a, b, tol=0):
    if a is None or b is None:
        return (a is None) != (b is None)
    if isinstance(a, int) and isinstance(b, int):
        return abs(a - b) > tol
    return a != b


def diff(old, new, tol=0):
    """Keyed comparison of two output tables. Returns the keys only in
    the legacy output, only in the translation, and those whose values
    differ by more than tol in any column."""
    only_old = sorted(k for k in old if k not in new)
    only_new = sorted(k for k in new if k not in old)
    changed = sorted(k for k in old if k in new and any(
        unequal(a, b, tol) for a, b in zip(old[k], new[k])))
    return dict(only_old=only_old, only_new=only_new, changed=changed)


CAPTURES = {
    "last night": ("2027-03-23",),
    "seven nights": tuple(f"2027-03-{d:02d}" for d in range(17, 24)),
    "the month": tuple(f"2027-03-{d:02d}" for d in range(1, 32)),
}


def start_state(job, data, first):
    """The legacy output table as it stood before a capture's first
    night: both sides start from it."""
    state = {}
    for run in [n for n in data["nights"] if n < first]:
        ms = [m for m in data["moves"] if seen(m, run)]
        cs = [c for c in data["credits"] if c["night"] <= run]
        out = LEGACY[job](ms, cs, run)
        for night in {k[0] for k in out}:
            for k in [k for k in state if k[0] == night]:
                del state[k]
        state.update(out)
    return state


def run_capture(job, data, name, db=None, sql=None):
    nights = CAPTURES[name]
    return replay(job, data, nights, start_state(job, data, nights[0]),
                  db, sql)


def differs(d):
    return bool(d["only_old"] or d["only_new"] or d["changed"])


CHECKS = ("runs", "counts and sums, last night", "rows, last night",
          "rows, seven nights", "rows, seven nights and probes",
          "rows, the month")


def ladder(job, data, probes, db=None, dbp=None):
    """What each check shows for one job: True where the translation
    matches its legacy job, False where the check finds a difference."""
    db = db or connect(data)
    res = {"runs": True}
    try:
        translated(job, db, data["nights"][0])
    except sqlite3.Error:
        res["runs"] = False
    old, new = run_capture(job, data, "last night", db)
    res["counts and sums, last night"] = aggregates(old, new)
    res["rows, last night"] = not differs(diff(old, new))
    old, new = run_capture(job, data, "seven nights", db)
    res["rows, seven nights"] = not differs(diff(old, new))
    seven = res["rows, seven nights"]
    old, new = run_capture(job, data, "the month", db)
    res["rows, the month"] = not differs(diff(old, new))
    old, new = replay(job, probes, probes["nights"], None,
                      dbp or connect(probes))
    res["rows, seven nights and probes"] = seven and \
        not differs(diff(old, new))
    return res


def aggregates(old, new):
    """What a count-and-sum check sees: the number of rows and the sum
    of every numeric column. True if both agree."""
    def agg(t):
        sums = [sum(v[i] for v in t.values()
                    if isinstance(v[i], int))
                for i in range(len(next(iter(t.values()), ())))]
        return len(t), sums
    return agg(old) == agg(new)


def windows(data, k):
    """Every run of k consecutive nights in the month."""
    ns = data["nights"]
    return [tuple(ns[i:i + k]) for i in range(len(ns) - k + 1)]


# ----------------------------------------------------- 5 coverage
CONDITIONS = {
    "null scan time": ("scan", lambda m: m["scan"] is None),
    "padded depot code": ("depot", lambda m: m["depot"] !=
                          m["depot"].rstrip()),
    "empty-string PO": ("po", lambda m: m["po"] == ""),
    "fill with a fraction": ("capacity", lambda m: 1000 *
                             m["pallets"] % m["capacity"] != 0),
    "half-cent amount": ("mills", lambda m: m["mills"] % 10 == 5),
    "two nights late": ("loaded", lambda m: (
        day(m["loaded"]) - day(m["night"])).days >= 2),
    "cancelled move": ("status", lambda m: m["status"] ==
                       "cancelled"),
}


def conditions_in(data, nights):
    """Which conditions appear in the rows a capture replays, and
    whether a month-end night with credit notes is among them."""
    ms = [m for m in data["moves"] if m["loaded"] <= nights[-1]
          and m["night"] >= (day(nights[0]) -
                             dt.timedelta(2)).isoformat()]
    found = {c for c, (_, f) in CONDITIONS.items() if any(map(f, ms))}
    if any(month_end(n) and any(c["night"] == n for c in
                                data["credits"]) for n in nights):
        found.add("month end with credits")
    return found


def needs(job):
    """Conditions a job's inputs can carry, from the columns it
    reads."""
    cols = JOBS[job][1]
    out = {c for c, (col, _) in CONDITIONS.items() if col in cols}
    if "credits" in cols:
        out.add("month end with credits")
    return out


def coverage(job, present):
    """The coverage statement for one job and one capture."""
    need = needs(job)
    return sorted(need & present), sorted(need - present)


# ----------------------------------------------------- 6 sign-off
@dataclass
class SignOff:
    job: str
    captures: tuple          # names of the captures replayed
    needed: tuple            # conditions the job's inputs can carry
    covered: tuple           # conditions present in a capture or probe
    differences: int         # keys that differ after the replay
    accepted: tuple = ()     # (what differs, owner who accepted it)
    waived: tuple = ()       # (condition, who waived it, why)
    signer: str = ""
    date: str = ""

    def problems(self):
        out = []
        waived = {w[0] for w in self.waived}
        for c in self.needed:
            if c not in self.covered and c not in waived:
                out.append(f"not covered: {c}")
        if self.differences and not self.accepted:
            out.append(f"{self.differences} differences unexplained")
        for what, owner in self.accepted:
            if not owner:
                out.append(f"no owner for accepted: {what}")
        for c, who, why in self.waived:
            if not who:
                out.append(f"waiver without a name: {c}")
        if not self.signer:
            out.append("no signer")
        return out
