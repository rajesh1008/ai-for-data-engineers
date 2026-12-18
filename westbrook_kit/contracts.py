"""Data contracts and schema evolution (Chapter 11).

Ridgeway Haulage's October change to its arrival estimates (times gain
a zone; the appointment field is renamed), replayed on Chapter 10's
estimate day; a schema-compatibility checker with the registry modes;
the census of who reads each field; a contract checked at the gateway;
contract cards; the Q02 estimate-column contract and its validation.
Deterministic and synthetic; no model is called. `draft_contract` is a
rule-based stand-in for a model asked to draft a contract from samples.

Sections: 1 payloads; 2 the gateway's parsers; 3 replay against the
consumers; 4 compatibility; 5 the census; 6 the contract and its
checks; 7 contract cards; 8 Q02's columns and validation; 9 a drafted
contract; 10 Harrow & Pike; 11 Saltmarsh.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

from . import feeds as F
from . import streams as S

RIDGEWAY = "Ridgeway Haulage"
CDT = -300                     # Central Daylight Time, minutes from UTC
DAY0 = "2026-10-01"            # the 12 August day replayed on 1 October
OFFSET = re.compile(r"(Z|[+-]\d\d:\d\d)$")


# ----------------------------------------------------- 1. payloads
def iso(minute, utc=False, date=DAY0):
    """A minute of the fixture day as text: local wall time with no
    zone (version 1) or the same instant in UTC with 'Z' (version 2)."""
    m = minute - CDT if utc else minute
    d, m = divmod(m, 1440)
    day = int(date[-2:]) + d
    txt = f"{date[:-2]}{day:02d}T{m // 60:02d}:{m % 60:02d}:00"
    return txt + ("Z" if utc else "")


def payload(m, version=1, phone=False):
    """Ridgeway's JSON for one estimate. Version 2 (from 1 October)
    sends instants in UTC, renames appt_time, adds a window end and,
    from its driver app, the driver's mobile number."""
    if version == 1:
        return {"load_ref": m.load, "status_time": iso(m.sent),
                "eta": iso(m.eta), "appt_time": iso(m.appt)}
    p = {"load_ref": m.load, "status_time": iso(m.sent, True),
         "eta": iso(m.eta, True),
         "appointment_window_start": iso(m.appt, True),
         "appointment_window_end": iso(m.appt + 60, True)}
    if phone:
        p["driver_mobile"] = "+1-555-0100"
    return p


def october(seed=11, phone_share=0.4):
    """Chapter 10's estimate day with Ridgeway on version 2: each
    Ridgeway message becomes (message, payload); other carriers are
    unchanged and pass as they are."""
    r = random.Random(seed)
    out = []
    for m in S.estimate_day():
        if m.carrier == RIDGEWAY:
            out.append((m, payload(m, 2, r.random() < phone_share)))
        else:
            out.append((m, None))
    return out


# --------------------------------------------- 2. the gateway's parsers
def minute(txt, honour_zone):
    """Minutes of the fixture day in Central time. The July parser
    keeps the first 16 characters, which is right for local time and
    wrong for any other zone; the version 2 parser converts."""
    day = int(txt[8:10]) - int(DAY0[-2:])
    m = day * 1440 + int(txt[11:13]) * 60 + int(txt[14:16])
    z = OFFSET.search(txt)
    if honour_zone and z:
        off = 0 if z.group(1) == "Z" else \
            (1 if txt[-6] == "+" else -1) * (int(txt[-5:-3]) * 60
                                             + int(txt[-2:]))
        m = m - off + CDT
    return m


def parse(m, p, mapping="july"):
    """The gateway's translation to the internal estimate record.
    'july': reads appt_time and slices times (the code in production);
    'renamed': the quick fix, reads the new name, still slices;
    'v2': reads the new name with the old as an alias and honours the
    zone. Returns an Estimate whose appt may be None."""
    if p is None:
        return m
    zone = mapping == "v2"
    appt = p.get("appt_time")
    if mapping in ("renamed", "v2"):
        appt = p.get("appointment_window_start", appt)
    return S.Estimate(m.load, m.carrier, minute(p["status_time"], zone),
                      m.recv, minute(p["eta"], zone),
                      None if appt is None else minute(appt, zone))


# ------------------------------------- 3. replay against the consumers
def alerts(msgs):
    """Brightline's job as built: a message with no appointment is
    skipped ('no appointment, no alert'), so a missing field is quiet."""
    return S.run_alerts([m for m in msgs if m.appt is not None])


def gate_missed(appt_shift=0, appt_missing=False):
    # Chapter 10's gate day (20 July) stands in for an October day
    """Missed appointments at Joliet on the gate day for Ridgeway's
    crossings, when the appointment the gate job reads is shifted or
    missing (a missing appointment is never missed)."""
    n = 0
    for a in S.gate_day():
        if a.carrier != RIDGEWAY or appt_missing:
            continue
        n += a.event > a.appt + appt_shift + S.GRACE
    return n


def eta_rows_wrong(msgs, ref):
    """Rows of carrier_eta (Q02's column) whose estimate differs from
    the reference, and by how much (minutes, set of distinct values)."""
    bad = [(a.eta - b.eta) for a, b in zip(msgs, ref) if a.eta != b.eta]
    return len(bad), sorted(set(bad))


def replay(mapping="july", contract=None):
    """October through the gateway. With a contract, a payload that
    fails it is quarantined and never reaches a reader; fields the
    contract does not name are dropped. Returns (records, reference
    records for the same messages, quarantined, fields dropped)."""
    out, ref, held, dropped = [], [], 0, 0
    for m, p in october():
        if p is not None and contract is not None:
            v, extra = contract.check(p)
            if v:
                held += 1
                continue
            dropped += len(extra)
        out.append(parse(m, p, mapping))
        ref.append(m)
    return out, ref, held, dropped


SCENARIOS = (("A July gateway", "july", None),
             ("B read the new name", "renamed", None),
             ("C contract v1, fail closed", "july", "1"),
             ("D contract v2 and parser", "v2", "2"))


def scenario(mapping="july", version=None):
    """What each reader would have seen on an October day."""
    contract = ridgeway_contract(version) if version else None
    msgs, ref, held, dropped = replay(mapping, contract)
    full = S.run_alerts(S.estimate_day())
    got = alerts(msgs)
    want = {(t.load, t.kind, t.t) for t in full}
    have = {(t.load, t.kind, t.t) for t in got}
    rid = {m.load for m in S.estimate_day() if m.carrier == RIDGEWAY}
    wrong_text = sum(1 for t in got if t.load in rid
                     and t.eta != _true_eta(t))
    eta_bad, _ = eta_rows_wrong(msgs, ref)
    loads_now = {m.load for m in msgs}
    if version == "1":
        missed = None                     # appointments unknown, said
    elif mapping == "july":
        missed = gate_missed(appt_missing=True)
    elif mapping == "renamed":
        missed = gate_missed(-CDT)
    else:
        missed = gate_missed()
    return {"held": held, "no_appt": sum(m.appt is None for m in msgs),
            "lost": len(want - have), "extra": len(have - want),
            "wrong_text": wrong_text, "eta_wrong": eta_bad,
            "no_estimate": len(rid - loads_now), "missed": missed,
            "dropped": dropped,
            "ridgeway_tickets": sum(t.load in rid for t in full)}


_TRUE = {}


def _true_eta(t):
    if not _TRUE:
        for m in S.estimate_day():
            _TRUE[(m.load, m.recv)] = m.eta
    return _TRUE.get((t.load, t.t), t.eta)


# ------------------------------------------------ 4. compatibility
@dataclass(frozen=True)
class Fld:
    name: str
    type: str
    default: bool = False          # has a default value
    aliases: tuple = ()


PROMOTE = {("int", "long"), ("int", "float"), ("int", "double"),
           ("long", "float"), ("long", "double"), ("float", "double"),
           ("string", "bytes"), ("bytes", "string")}


def can_read(reader, writer):
    """Avro's resolution rules, reduced to flat records: fields match
    by name or by a reader alias; a reader field the writer lacks needs
    a default; types must match or promote; writer extras are ignored.
    Returns the problems (empty when the reader can read)."""
    w = {f.name: f for f in writer}
    out = []
    for f in reader:
        src = w.get(f.name) or next((w[a] for a in f.aliases if a in w),
                                    None)
        if src is None:
            if not f.default:
                out.append(f"{f.name}: missing, no default")
        elif src.type != f.type and (src.type, f.type) not in PROMOTE:
            out.append(f"{f.name}: {src.type} to {f.type}")
    return out


MODES = ("BACKWARD", "FORWARD", "FULL", "BACKWARD_TRANSITIVE", "NONE")


def compatible(new, history, mode="BACKWARD"):
    """Would a registry accept `new` after `history` (oldest first)?"""
    if mode == "NONE":
        return True, []
    against = history if mode.endswith("TRANSITIVE") else history[-1:]
    probs = []
    for old in against:
        if mode.startswith(("BACKWARD", "FULL")):
            probs += can_read(new, old)
        if mode.startswith(("FORWARD", "FULL")):
            probs += can_read(old, new)
    return not probs, probs


def _canon(appt, eta_type="string"):
    base = [Fld("load_ref", "string", True), Fld("carrier", "string", True),
            Fld("status_time", "string", True), Fld("eta", eta_type, True)]
    return base + appt


V1 = _canon([Fld("appt_time", "string", True)])          # all nullable
V1_STRICT = _canon([Fld("appt_time", "string")])         # no defaults
CHANGES = {
    "zone added to the time text": V1,
    "rename, nullable fields": _canon(
        [Fld("appointment_window_start", "string", True)]),
    "rename, no default": _canon(
        [Fld("appointment_window_start", "string")]),
    "rename with alias": _canon(
        [Fld("appointment_window_start", "string", True,
             ("appt_time",))]),
    "eta as epoch millis": _canon(
        [Fld("appt_time", "string", True)], eta_type="long"),
}


def compatibility_table(base=V1):
    rows = []
    for name, new in CHANGES.items():
        hist = [V1_STRICT] if name == "rename, no default" else [base]
        rows.append((name, [compatible(new, hist, md)[0]
                            for md in MODES[:3]]))
    return rows


HISTORY = [  # the topic's versions, oldest first (Exercise 11.1)
    ("v1 July", V1),
    ("v2 rename with alias", CHANGES["rename with alias"]),
    ("v3 alias removed, no default", _canon(
        [Fld("appointment_window_start", "string")])),
]


def history_check(modes=("BACKWARD", "BACKWARD_TRANSITIVE", "FULL")):
    """Each version after the first against the registry's modes."""
    out = []
    for i in range(1, len(HISTORY)):
        hist = [h for _, h in HISTORY[:i]]
        out.append((HISTORY[i][0],
                    [compatible(HISTORY[i][1], hist, m) for m in modes]))
    return out


# ---------------------------------------------------- 5. the census
READERS = [  # (reader, owner, how found, fields read)
    ("Joliet gate job", "Erik Lundgren", "known",
     ("load_ref", "appt_time")),
    ("Delay alerts (Flink)", "Kasia Dziedzic", "known",
     ("load_ref", "status_time", "eta", "appt_time")),
    ("carrier_eta loader (Q02)", "Erik Lundgren", "known",
     ("load_ref", "carrier", "status_time", "eta")),
    ("Lakehouse copy, select *", "Erik Lundgren", "consumer groups",
     ("load_ref", "carrier", "status_time", "eta", "appt_time")),
    ("Brightline shadow dashboard", None, "consumer groups",
     ("eta", "appt_time")),
    ("Pellham monthly scorecard", "Kasia Dziedzic", "query log",
     ("load_ref", "eta", "appt_time")),
    ("Finance on-time notebook", None, "query log",
     ("load_ref", "appt_time")),
]


def census(fields=("appt_time", "status_time", "eta")):
    """Readers affected by a change to `fields`, by how they were
    found, and those with no owner."""
    hit = [r for r in READERS if set(r[3]) & set(fields)]
    by = {}
    for r in hit:
        by[r[2]] = by.get(r[2], 0) + 1
    return hit, by, [r[0] for r in hit if r[1] is None]


# ------------------------------------- 6. the contract and its checks
@dataclass
class FieldSpec:
    name: str
    required: bool = True
    instant: bool = False          # an instant: must carry an offset
    aliases: tuple = ()


@dataclass
class Contract:
    name: str
    version: str
    producer: str
    owner: str | None
    consumers: list
    fields: list
    notice_days: int = 30
    unknown: str = "drop and log"  # Carmen's condition: no new fields

    def check(self, p):
        """(violations, unknown fields dropped)."""
        v = []
        names = set()
        for f in self.fields:
            names |= {f.name, *f.aliases}
            key = next((k for k in (f.name, *f.aliases) if k in p),
                       None)
            if key is None:
                if f.required:
                    v.append(f"{f.name}: missing")
                continue
            if f.instant and not OFFSET.search(str(p[key])):
                v.append(f"{f.name}: no offset")
        extra = [k for k in p if k not in names]
        return v, extra


def ridgeway_contract(version="1"):
    t = dict(instant=True)
    if version == "1":
        fs = [FieldSpec("load_ref"), FieldSpec("status_time"),
              FieldSpec("eta"), FieldSpec("appt_time")]
    else:
        fs = [FieldSpec("load_ref"), FieldSpec("status_time", **t),
              FieldSpec("eta", **t),
              FieldSpec("appointment_window_start", aliases=("appt_time",),
                        **t),
              FieldSpec("appointment_window_end", required=False, **t)]
    return Contract("Ridgeway estimates to the EDI gateway", version,
                    "Ridgeway Haulage (Owen Pryce)", "Erik Lundgren",
                    [r[0] for r in READERS if r[1]], fs)


def ridgeway_samples(n=400, seed=21, legacy_share=0.03):
    """Ridgeway's test file of 21 September: version 2 payloads, of
    which a share come from its old depot system with no zone."""
    r = random.Random(seed)
    ms = [m for m in S.estimate_day() if m.carrier == RIDGEWAY]
    out = []
    for m in r.sample(ms, n):
        p = payload(m, 2, r.random() < 0.4)
        if r.random() < legacy_share:
            for k in ("status_time", "eta", "appointment_window_start",
                      "appointment_window_end"):
                p[k] = p[k].rstrip("Z")
        out.append(p)
    return out


def sample_report(samples, contract):
    bad = [contract.check(p)[0] for p in samples]
    failing = sum(1 for b in bad if b)
    kinds = {}
    for b in bad:
        for x in b:
            kinds[x] = kinds.get(x, 0) + 1
    phones = sum(1 for p in samples if "driver_mobile" in p)
    return failing, kinds, phones


# ------------------------------------------------- 7. contract cards
CONTRACT_PROMISES = ("schema", "semantics", "quality", "freshness",
                     "change", "readers")


@dataclass
class ContractCard(F.Card):
    """A feed card (Chapter 9) whose promises are a contract's."""
    promises: dict = field(default_factory=dict)

    def gaps(self):
        g = [p for p in CONTRACT_PROMISES
             if self.promises.get(p) is False]
        return (["owner"] if not self.owner else []) + g


def contract_cards(stage="8 September"):
    A = dict
    out = [
        ContractCard("Ridgeway estimates to gateway", "carrier API, JSON",
                     None, A(schema=False, semantics=False, quality=False,
                             freshness=True, change=False, readers=None)),
        ContractCard("Gateway to carrier_estimate topic",
                     "Avro, registry BACKWARD", "Erik Lundgren",
                     A(schema=True, semantics=False, quality=False,
                       freshness=True, change=False, readers=False)),
        ContractCard("carrier_eta on the replica (Q02)",
                     "loader from the topic", "Erik Lundgren",
                     A(schema=True, semantics=False, quality=False,
                       freshness=False, change=False, readers=False)),
        ContractCard("Geofence crossings to gate job",
                     "one event type, by agreement", "Erik Lundgren",
                     A(schema=True, semantics=True, quality=True,
                       freshness=True, change=False, readers=True)),
    ]
    if stage == "30 September":
        out[0].owner = "Erik Lundgren"
        out[0].mechanism = "carrier API, JSON, contract v2 at gateway"
        out[1].mechanism = "Avro v2 with alias, BACKWARD_TRANSITIVE"
        for c in out[:3]:
            c.promises.update({k: True for k in CONTRACT_PROMISES})
        out[0].promises["readers"] = None
    return out


# ----------------------------------- 8. Q02's columns and validation
Q02_COLUMNS = ("load_ref", "carrier", "carrier_time", "received_at",
               "eta", "appt")
EA1_MAX_AGE = 240                     # EA-1: at most four hours old
WITHIN = 30                           # validation: within 30 minutes
OFFER_SHARE = 0.80                    # carrier's share needed to offer


def actual_arrivals(msgs, seed=25):
    """Gate crossings for the loads of the estimate day: the truck
    arrives near its final estimate (synthetic, seeded); one carrier in
    the fixture is noisier, as carriers are."""
    r = random.Random(seed)
    last = {}
    for m in sorted(msgs, key=lambda m: (m.sent, m.recv)):
        last[m.load] = m
    sd = {"Lakeshore Line": 9, RIDGEWAY: 11, "Prairie Express": 26,
          "Kestrel Freight": 12}
    return {k: m.eta + int(r.gauss(0, sd[m.carrier]))
            for k, m in sorted(last.items())}


def validate(msgs, actual, horizon=120):
    """For each carrier, the estimate in force `horizon` minutes before
    the truck arrived, against the arrival: rows checked, median
    absolute error, share within 30 minutes."""
    best = {}
    for m in sorted(msgs, key=lambda m: (m.sent, m.recv)):
        a = actual.get(m.load)
        if a is not None and m.recv <= a - horizon:
            best[m.load] = m
    out = {}
    for c in S.CARRIERS:
        errs = sorted(abs(m.eta - actual[m.load])
                      for m in best.values() if m.carrier == c)
        if errs:
            out[c] = (len(errs), errs[len(errs) // 2],
                      sum(e <= WITHIN for e in errs) / len(errs))
    return out


def offer(val):
    """Q02 is offered for a carrier whose share within 30 minutes
    meets the bar; otherwise it is declined with the reason."""
    return {c: v[2] >= OFFER_SHARE for c, v in val.items()}


Q02_CELLS = {"Pellham Foods": 28, "Halvorsen Home": 22}   # Ch7 pinned
READY_CELLS, READY_CONTACTS, SAMPLED = 8, 175, 400


# ------------------------------------------- 9. a drafted contract
def draft_contract(samples):
    """Stand-in for a model asked to 'write a data contract from these
    samples': it infers names, types and presence from what it sees,
    and nothing it cannot see."""
    keys = {}
    for p in samples:
        for k, v in p.items():
            keys.setdefault(k, [0, v])[0] += 1
    fields = []
    for k, (n, v) in keys.items():
        typ = "date-time" if re.match(r"\d{4}-\d\d-\d\dT", str(v)) \
            else "string"
        fields.append((k, typ, n == len(samples)))
    return {"fields": fields, "owner": None, "readers": None,
            "semantics": None, "change": None, "quality": None}


def grade_draft(d, samples):
    """Which of the seven things a contract must say (an owner and
    the six promises) the draft says, and how many of its date-time
    values would fail if 'format' were asserted (RFC 3339 requires an
    offset). JSON Schema treats format as an annotation by default."""
    said = [k for k in ("owner",) + CONTRACT_PROMISES
            if k == "schema" or d.get(k)]
    dt = [f for f, t, _ in d["fields"] if t == "date-time"]
    fail = sum(1 for p in samples for f in dt
               if f in p and not OFFSET.search(p[f]))
    return said, len(dt), fail


def first_messages(n=3, contract_version="2"):
    """The first Ridgeway messages of the October day through the
    version 2 contract and parser: (received, load, verdict, eta as
    sent, eta read, appointment read, fields dropped)."""
    c = ridgeway_contract(contract_version)
    out = []
    for m, p in october():
        if p is None:
            continue
        v, extra = c.check(p)
        e = parse(m, p, "v2")
        out.append((m.recv, m.load, "held" if v else "accepted",
                    p["eta"], e.eta, e.appt, extra))
        if len(out) == n:
            break
    return out


# ---------------------------------------------- 10. Harrow & Pike
TAX = 0.06875                    # Minnesota state sales tax rate
TOLERANCE = 25_000               # Rachel Dunne's daily reconciliation


def harrow_tax_change(deploy=1080):
    """rev_orders_daily after the order service starts sending
    order_total without sales tax at `deploy` (minute): same column
    name, same type, so the dbt contract passes; reconciliation with
    Finance's extract does not. Dollars."""
    orders = F.harrow_orders()
    truth = sum(a + j for t, a, j, g, l in orders if not g)
    after = sum(a + j for t, a, j, g, l in orders if not g and t >= deploy)
    got = truth - after + after / (1 + TAX)
    return truth / 100, got / 100, (truth - got) / 100


def dbt_contract_check(old, new):
    """dbt's breaking-change rules for a contracted model: removing a
    column or changing its data_type. Returns the breaking changes."""
    o, n = dict(old), dict(new)
    return [f"removed {c}" for c in o if c not in n] + \
        [f"{c}: {o[c]} to {n[c]}" for c in o if c in n and o[c] != n[c]]


REV_COLUMNS = [("order_id", "bigint"), ("fulfilment_centre", "varchar"),
               ("order_total", "numeric(12,2)"), ("ordered_at",
                                                  "timestamptz")]


# ---------------------------------------------------- 11. Saltmarsh
SALTMARSH_CONTRACT = """\
contract: dispatch.deliveries v1
producer: dispatch database (Saltmarsh)
owner: Dana Whitcombe
readers: mailbox assistant; weekly customer report
fields:
  load_ref: text, required, unique per delivery
  delivered_at: timestamp with time zone, required
  pod_signed_by: text, may be empty
promises:
  freshness: replica at most 5 minutes behind
  delivered_at is never in the future and never before pickup
change: one week's notice by email to the readers above
on failure: the assistant says 'delivery records are being checked'
"""


def saltmarsh_test(seed=40, rows=1_200):
    """The contract's one test over a week of deliveries: delivered_at
    has a zone, is not in the future and is not before pickup."""
    r = random.Random(seed)
    bad = []
    for i in range(rows):
        pick = r.randint(0, 9000)
        dl = pick + r.randint(60, 900)
        zone = r.random() > 0.004
        if r.random() < 0.002:
            dl = pick - r.randint(5, 60)
        if not zone or dl < pick:
            bad.append((f"SM-{i + 1:05d}", "no zone" if not zone
                        else "before pickup"))
    return rows, bad
