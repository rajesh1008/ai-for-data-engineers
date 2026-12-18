"""Chapter 55: billing figures with freshness and lineage. Westbrook's
second-quarter 2029 billing for its five contracted customers is built
from shipments, rates, a keyed rate amendment, warehouse accessorials
and the on-time scorecard; the service credits follow from the
scorecard. Every pipeline run is recorded as an OpenLineage-shaped run
event, and the figure page is assembled from those events: lineage by
pipeline, contracts and owners, freshness at close, exceptions open and
the figure that still depended on a keyed document. An auditor's
walkthrough is reperformed on a sample, and the board pack is checked
line by line before the audit committee reads it.

The event shapes follow the OpenLineage run cycle, Lineage Job Facet
and Ownership facets as documented (read 2026-12-11). Nothing calls a
model, a network or a vendor. Every shipment, rate, time, owner, rule
and date is assumed (configs/ch55.yaml). It reuses Chapter 53's
on-time rule and fixture names and Chapter 54's register, and edits
none of them.
"""

import datetime as dt
import functools
import hashlib
from decimal import ROUND_HALF_UP, Decimal

from . import exit54 as E
from . import fixtures as F
from . import gates37 as P
from . import slice53 as X

SEED = 550
GATE = 55
QUARTER = ("2029-04-01", "2029-06-30")
N = 6000  # contracted-customer deliveries in the quarter
CUTOFF = dt.datetime(2029, 6, 30, 23, 59, 59)  # close, Chicago time
READY_BY = dt.datetime(2029, 7, 2, 6, 0)  # Monday: first assembly
REASSEMBLED = dt.datetime(2029, 7, 2, 8, 0)  # after the re-run
PAGE_ON = "2029-07-02"  # Monday: figure page FP-55 issued
WALK_ON = "2029-07-17"  # Tuesday: walkthrough WT-55
COMMITTEE_ON = "2029-07-24"  # Tuesday: audit committee
BOARD_ON = "2029-08-02"  # Thursday: board meeting
SAMPLE = 25  # invoice lines the auditor traces

RATE = {  # dollars per delivered shipment, rate master
    "Halvorsen Home": Decimal("412.00"),
    "Pellham Foods": Decimal("388.50"),
    "Corrigan Tools": Decimal("455.00"),
    "Ashby Outdoor": Decimal("367.25"),
    "Verity Pharma": Decimal("498.75"),
}
AMENDED = "Corrigan Tools"  # rate amendment signed on paper
AMEND_FROM = dt.date(2029, 6, 1)
SIGNED_AMENDMENT = Decimal("462.50")  # what the signed page says
KEYED_AMENDMENT = Decimal("462.50")  # what billing operations keyed
ACCESSORIAL = {
    "liftgate": Decimal("75.00"),
    "detention": Decimal("120.00"),
}
LEVEL = Decimal("0.90")  # contracted quarterly on-time level
CREDIT_PER_POINT = Decimal("0.015")  # of gross, per point or part
CREDIT_CAP = Decimal("0.06")
POD_OPEN_SHARE = 0.006  # deliveries whose POD is in the queue at close


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


def _money(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ------------------------------------------------ 1. the quarter
def deliveries():
    return list(_deliveries())


@functools.lru_cache(maxsize=None)
def _deliveries():
    """Second quarter 2029, five contracted customers. Promise and
    delivery times as Chapter 53 builds them; the on-time rule is
    Chapter 53's 1,800 seconds."""
    rows = []
    start = dt.date.fromisoformat(QUARTER[0])
    days = (dt.date.fromisoformat(QUARTER[1]) - start).days + 1
    for i in range(N):
        origin = F.WAREHOUSES[int(_u(i, "o") * len(F.WAREHOUSES))]
        cust = F.CUSTOMERS[int(_u(i, "c") * len(F.CUSTOMERS))]
        day = start + dt.timedelta(days=int(_u(i, "d") * days))
        promised = dt.datetime.combine(
            day, dt.time(6, 0)
        ) + dt.timedelta(minutes=int(_u(i, "p") * 14 * 60))
        if _u(i, "t") < X.ON_TIME[origin]:
            late = int(_u(i, "e") * 151) - 120
        else:
            late = 31 + int(_u(i, "l") ** 2 * 480)
        delivered = promised + dt.timedelta(minutes=late)
        acc = None
        a = _u(i, "a")
        if a < 0.08:
            acc = "liftgate"
        elif a < 0.11:
            acc = "detention"
        rows.append(
            dict(
                sid=f"WB-2Q{i:05d}",
                origin=origin,
                customer=cust,
                day=day.isoformat(),
                promised=promised,
                delivered=delivered,
                accessorial=acc,
                pod_open=_u(i, "q") < POD_OPEN_SHARE,
            )
        )
    return tuple(rows)


def on_time(rows=None):
    rows = rows or deliveries()
    out = {}
    for c in F.CUSTOMERS:
        mine = [r for r in rows if r["customer"] == c]
        ok = sum(
            1
            for r in mine
            if (r["delivered"] - r["promised"]).total_seconds()
            <= X.GRACE_SECONDS
        )
        out[c] = (ok, len(mine))
    return out


def rate_for(r, keyed=None):
    keyed = KEYED_AMENDMENT if keyed is None else keyed
    if (
        r["customer"] == AMENDED
        and dt.date.fromisoformat(r["day"]) >= AMEND_FROM
    ):
        return keyed, "amendment (keyed)"
    return RATE[r["customer"]], "rate master"


def invoice_lines(rows=None, keyed=None):
    rows = rows or deliveries()
    out = []
    for r in rows:
        rate, src = rate_for(r, keyed)
        acc = ACCESSORIAL[r["accessorial"]] if r["accessorial"] else 0
        out.append(
            dict(
                sid=r["sid"],
                customer=r["customer"],
                rate=rate,
                rate_source=src,
                accessorial=Decimal(acc),
                amount=_money(rate + Decimal(acc)),
            )
        )
    return out


def credits(lines=None, ot=None):
    lines = lines or invoice_lines()
    ot = ot or on_time()
    out = {}
    for c in F.CUSTOMERS:
        gross = sum(
            (x["amount"] for x in lines if x["customer"] == c),
            Decimal(0),
        )
        ok, n = ot[c]
        rate = Decimal(ok) / Decimal(n)
        short = LEVEL - rate
        if short > 0:
            points = (short * 100).to_integral_value(
                rounding="ROUND_CEILING"
            )
            share = min(CREDIT_PER_POINT * points, CREDIT_CAP)
        else:
            share = Decimal(0)
        out[c] = dict(
            gross=gross,
            rate=rate,
            share=share,
            credit=_money(gross * share),
        )
    return out


def margin(c, ot=None, lines=None):
    """Deliveries that would have to turn late, for a customer above the
    level, before a credit is due; and that credit."""
    ot = ot or on_time()
    lines = lines or invoice_lines()
    ok, n = ot[c]
    k = int(Decimal(ok) - LEVEL * Decimal(n)) + 1
    gross = sum(
        (x["amount"] for x in lines if x["customer"] == c), Decimal(0)
    )
    short = LEVEL - Decimal(ok - k) / Decimal(n)
    points = (short * 100).to_integral_value(rounding="ROUND_CEILING")
    return k, _money(gross * min(CREDIT_PER_POINT * points, CREDIT_CAP))


def figure(keyed=None):
    lines = invoice_lines(keyed=keyed)
    cr = credits(lines)
    gross = sum((v["gross"] for v in cr.values()), Decimal(0))
    credit = sum((v["credit"] for v in cr.values()), Decimal(0))
    return dict(gross=gross, credits=credit, net=gross - credit)


# --------------------------------- 2. run events and lineage
NS = "westbrook://lakehouse"
OWNERS = {  # dataset -> owner id (Ownership facet, type MAINTAINER)
    "tms.shipments": "E-1031",
    "dock.delivery_events": "E-1188",
    "rates.rate_master": "E-2042",
    "rates.amendments_keyed": "E-2117",
    "wms.accessorials": "E-1460",
    "docs.pod_validated": "E-1305",
    "lake.on_time_quarter": "E-1188",
    "billing.invoice_lines": "E-2042",
    "billing.service_credits": "E-2042",
    "finance.q2_net_billed": "E-0907",
}
ROLE = {  # owner id -> role (no names in the fixture)
    "E-1031": "transport systems lead",
    "E-1188": "principal data engineer",
    "E-2042": "billing data owner",
    "E-2117": "billing operations analyst",
    "E-2209": "billing operations lead",
    "E-1460": "warehouse systems lead",
    "E-1305": "document pipeline owner",
    "E-0907": "corporate controller",
}
LEFT = {"E-2117": "2029-06-14"}  # owner id -> last working day
REASSIGNED = {"rates.amendments_keyed": ("E-2209", "2029-06-15")}
CONTRACT = (
    {  # dataset -> (contract id, covers through cut-off, lands by)
        "tms.shipments": ("DC-07", "first working day 06:00"),
        "dock.delivery_events": ("DC-02", "first working day 06:00"),
        "rates.rate_master": ("DC-19", "first working day 06:00"),
        "rates.amendments_keyed": ("DC-31", "first working day 06:00"),
        "wms.accessorials": ("DC-24", "first working day 06:00"),
        "docs.pod_validated": ("DC-11", "first working day 06:00"),
    }
)
JOBS = (  # job, inputs, explicit entries (target -> sources)
    ("ld_tms_shipments", ("tms",), {"tms.shipments": ("tms",)}),
    ("ld_dock_events", ("dock",), {"dock.delivery_events": ("dock",)}),
    ("ld_rate_master", ("rates",), {"rates.rate_master": ("rates",)}),
    (
        "key_rate_amendments",
        ("signed amendment PDF",),
        {"rates.amendments_keyed": ("signed amendment PDF",)},
    ),
    ("ld_accessorials", ("wms",), {"wms.accessorials": ("wms",)}),
    (
        "doc_pod_validate",
        ("proof-of-delivery scans",),
        {"docs.pod_validated": ("proof-of-delivery scans",)},
    ),
    (
        "build_on_time_q",
        ("tms.shipments", "dock.delivery_events"),
        {
            "lake.on_time_quarter": (
                "tms.shipments",
                "dock.delivery_events",
            )
        },
    ),
    (
        "bill_quarter",
        (
            "tms.shipments",
            "rates.rate_master",
            "rates.amendments_keyed",
            "wms.accessorials",
            "docs.pod_validated",
            "lake.on_time_quarter",
        ),
        {
            "billing.invoice_lines": (
                "tms.shipments",
                "rates.rate_master",
                "rates.amendments_keyed",
                "wms.accessorials",
                "docs.pod_validated",
            ),
            "billing.service_credits": (
                "lake.on_time_quarter",
                "billing.invoice_lines",
            ),
        },
    ),
    (
        "build_q2_net_billed",
        ("billing.invoice_lines", "billing.service_credits"),
        {
            "finance.q2_net_billed": (
                "billing.invoice_lines",
                "billing.service_credits",
            )
        },
    ),
)
# last runs before the first assembly: job -> list of (state, time)
RUNS = {
    "ld_tms_shipments": [("COMPLETE", "2029-07-01T02:14")],
    "ld_dock_events": [("COMPLETE", "2029-07-01T02:31")],
    "ld_rate_master": [("COMPLETE", "2029-07-01T01:05")],
    "key_rate_amendments": [("COMPLETE", "2029-06-01T10:22")],
    "ld_accessorials": [
        ("COMPLETE", "2029-06-29T05:12"),
        ("FAIL", "2029-07-02T05:10"),
    ],
    "doc_pod_validate": [("COMPLETE", "2029-07-01T04:40")],
    "build_on_time_q": [("COMPLETE", "2029-07-01T03:02")],
    "bill_quarter": [("COMPLETE", "2029-07-01T05:21")],
    "build_q2_net_billed": [("COMPLETE", "2029-07-01T05:33")],
}
RERUN = {  # the failed load re-run, then everything downstream of it
    "ld_accessorials": ("COMPLETE", "2029-07-02T07:41"),
    "bill_quarter": ("COMPLETE", "2029-07-02T07:48"),
    "build_q2_net_billed": ("COMPLETE", "2029-07-02T07:52"),
}
STATIC_ON = "2029-06-01"  # the keyed table changes only when keyed


def _run_id(job, t):
    return hashlib.sha256(f"{SEED}:{job}:{t}".encode()).hexdigest()[:12]


def events(rerun=False, owners=None, reassigned=None):
    """OpenLineage-shaped run events, one per recorded run state."""
    owners = OWNERS if owners is None else owners
    reassigned = REASSIGNED if reassigned is None else reassigned
    runs = {k: list(v) for k, v in RUNS.items()}
    if rerun:
        for k, v in RERUN.items():
            runs[k].append(v)
    out = []
    for job, ins, entries in JOBS:
        for state, t in runs[job]:
            outs = []
            for ds in entries:
                own = reassigned.get(ds, (owners.get(ds),))[0]
                outs.append(
                    dict(
                        namespace=NS,
                        name=ds,
                        facets=dict(
                            ownership=dict(
                                owners=[
                                    dict(name=own, type="MAINTAINER")
                                ]
                            )
                        ),
                    )
                )
            out.append(
                dict(
                    eventType=state,
                    eventTime=t,
                    run=dict(runId=_run_id(job, t)),
                    job=dict(
                        namespace=NS,
                        name=job,
                        facets=dict(
                            lineage=dict(
                                entries=[
                                    dict(
                                        name=tgt,
                                        type="DATASET",
                                        inputs=[
                                            dict(name=s, type="DATASET")
                                            for s in srcs
                                        ],
                                    )
                                    for tgt, srcs in entries.items()
                                ]
                            )
                        ),
                    ),
                    inputs=[dict(namespace=NS, name=s) for s in ins],
                    outputs=outs,
                )
            )
    return out


def edges(evs=None, explicit=True):
    """Lineage edges (source, target). Explicit: the Lineage Job Facet's
    entries. Naive: every input of an event feeds every output."""
    evs = evs or events()
    got = set()
    for e in evs:
        if explicit:
            for en in e["job"]["facets"]["lineage"]["entries"]:
                for s in en["inputs"]:
                    got.add((s["name"], en["name"]))
        else:
            for s in e["inputs"]:
                for o in e["outputs"]:
                    got.add((s["name"], o["name"]))
    return got


def upstream(target="finance.q2_net_billed", es=None):
    es = es if es is not None else edges()
    seen, todo = set(), [target]
    while todo:
        t = todo.pop()
        for s, d in es:
            if d == t and s not in seen:
                seen.add(s)
                todo.append(s)
    return seen


def producer(ds):
    for job, _ins, entries in JOBS:
        if ds in entries:
            return job
    return None


# ------------------------------------- 3. freshness at close
def last_complete(job, evs):
    ts = [
        e["eventTime"]
        for e in evs
        if e["job"]["name"] == job and e["eventType"] == "COMPLETE"
    ]
    return max(ts) if ts else None


def freshness(at=READY_BY, rerun=False):
    """Each contracted input of the figure: the last COMPLETE
    run of its producer must start after the cut-off (covering the whole
    quarter) and before the assembly. The keyed table is static: its
    last keying must be on or after the amendment's date."""
    evs = events(rerun=rerun)
    out = []
    for ds in sorted(CONTRACT):
        job = producer(ds)
        t = last_complete(
            job, [e for e in evs if e["eventTime"] <= at.isoformat()]
        )
        if ds == "rates.amendments_keyed":
            ok = t is not None and t >= STATIC_ON
            why = "static; keyed on change" if ok else "missing"
        else:
            ok = t is not None and t > CUTOFF.isoformat()
            why = (
                "covers the quarter"
                if ok
                else "last run before cut-off"
            )
        out.append(dict(dataset=ds, job=job, last=t, fresh=ok, why=why))
    return out


def out_of_order(at=READY_BY, rerun=False):
    """Jobs whose last COMPLETE run is older than the last COMPLETE run
    of a job that produces one of their inputs: built before an input
    was refreshed, so the output does not contain the fresh input."""
    evs = [
        e
        for e in events(rerun=rerun)
        if e["eventTime"] <= at.isoformat()
    ]
    bad = []
    for job, ins, _entries in JOBS:
        mine = last_complete(job, evs)
        for ds in ins:
            up = producer(ds)
            if up is None:
                continue
            theirs = last_complete(up, evs)
            if theirs and (mine is None or mine < theirs):
                bad.append((job, ds))
    return bad


# ------------------------------- 4. owners, contracts, exceptions
def owners_check(owners=None, reassigned=None, left=None):
    owners = OWNERS if owners is None else owners
    reassigned = REASSIGNED if reassigned is None else reassigned
    left = LEFT if left is None else left
    out = []
    for ds in sorted(CONTRACT):
        own = owners[ds]
        status = "active"
        if own in left:
            if ds in reassigned:
                own, on = reassigned[ds]
                status = f"reassigned {on}"
            else:
                status = f"vacant since {left[own]}"
        out.append(
            dict(
                dataset=ds,
                contract=CONTRACT[ds][0],
                owner=own,
                role=ROLE[own],
                status=status,
            )
        )
    return out


def exceptions(rows=None, lines=None, keyed=None):
    keyed = KEYED_AMENDMENT if keyed is None else keyed
    rows = rows or deliveries()
    lines = lines or invoice_lines(rows, keyed)
    amt = {x["sid"]: x["amount"] for x in lines}
    open_ = [r for r in rows if r["pod_open"]]
    kl = [x for x in lines if x["rate_source"].startswith("amendment")]
    return dict(
        pod_open=len(open_),
        pod_amount=sum((amt[r["sid"]] for r in open_), Decimal(0)),
        keyed_lines=len(kl),
        keyed_amount=sum((x["amount"] for x in kl), Decimal(0)),
        keyed_check=keyed == SIGNED_AMENDMENT,
    )


# ------------------------------------------- 5. the figure page
def page(at=READY_BY, rerun=False, reassigned=None, keyed=None):
    fr = freshness(at, rerun)
    ow = owners_check(reassigned=reassigned)
    ex = exceptions(lines=invoice_lines(keyed=keyed), keyed=keyed)
    fig = figure(keyed)
    blocks = []
    for f in fr:
        if not f["fresh"]:
            blocks.append(f"stale: {f['dataset']} ({f['why']})")
    for job, ds in out_of_order(at, rerun):
        blocks.append(f"built before its input: {job} ({ds})")
    for o in ow:
        if o["status"].startswith("vacant"):
            blocks.append(f"no owner: {o['dataset']} ({o['status']})")
    if not ex["keyed_check"]:
        blocks.append("keyed amendment differs from the signed page")
    return dict(
        figure=fig,
        lineage=sorted(upstream()),
        freshness=fr,
        owners=ow,
        exceptions=ex,
        blocks=blocks,
        served=not blocks,
    )


# ---------------------------------------------- 6. walkthrough
def sample(lines=None, k=SAMPLE):
    lines = lines or invoice_lines()
    key = lambda x: hashlib.sha256(  # noqa: E731
        f"{SEED}:walk:{x['sid']}".encode()
    ).hexdigest()
    return sorted(lines, key=key)[:k]


def walk(keyed=None):
    """Trace each sampled line to its sources and reperform the amount
    from the documents: the shipment, the delivery event, the rate (the
    signed page for amended lines) and the accessorial."""
    rows = {r["sid"]: r for r in deliveries()}
    out = []
    for x in sample(invoice_lines(keyed=keyed)):
        r = rows[x["sid"]]
        doc_rate, _src = rate_for(r, SIGNED_AMENDMENT)
        acc = ACCESSORIAL[r["accessorial"]] if r["accessorial"] else 0
        redo = _money(doc_rate + Decimal(acc))
        hops = [
            "invoice line",
            "shipment (tms.shipments)",
            "delivery event (dock.delivery_events)",
            "rate (" + x["rate_source"] + ")",
            "accessorial (wms.accessorials)",
        ]
        out.append(
            dict(
                sid=x["sid"],
                customer=x["customer"],
                billed=x["amount"],
                reperformed=redo,
                agrees=redo == x["amount"],
                amended=x["rate_source"].startswith("amendment"),
                hops=len(hops),
            )
        )
    return out


# ------------------------------------------------ 7. board pack
def _line(page_no, label, value, claim, gate, owner, baseline, data):
    return dict(
        page=page_no,
        label=label,
        value=value,
        claim=claim,
        gate=gate,
        owner=owner,
        baseline=baseline,
        data=data,
    )


ARCS = (  # arc, gate status on the register (assumed for the pack)
    ("documents", "Approved"),
    ("migration", "Approved with a condition"),
    ("questions", "Approved"),
    ("claims-desk assistant", "Open"),
    ("customer-facing agent", "Not approved"),
)


def pack(version=3):
    fig = figure()
    p = page(REASSEMBLED, rerun=True)
    ex = p["exceptions"]
    lines = [
        _line(
            1,
            "net billed, five contracted customers, Q2",
            f"${fig['net']:,}",
            "Verified",
            None,
            "corporate controller",
            "Q1 2029",
            True,
        ),
        _line(
            1,
            "service credits, Q2",
            f"${fig['credits']:,}",
            "Verified",
            None,
            "billing data owner",
            "Q1 2029",
            True,
        ),
        _line(
            1,
            "figures served during a freshness breach",
            "0",
            "Verified",
            None,
            "principal data engineer",
            "0",
            True,
        ),
        _line(
            3,
            "PODs open at close",
            str(ex["pod_open"]),
            "Verified",
            None,
            "document pipeline owner",
            "Q1 2029",
            True,
        ),
        _line(
            3,
            "billed from a keyed amendment",
            f"${ex['keyed_amount']:,}",
            "Verified",
            None,
            "billing operations lead",
            "none",
            True,
        ),
        _line(
            5,
            "keying hours saved, documents arc",
            "1,410 a month",
            "Assumed",
            None,
            "product owner, data products",
            "Q2 2028",
            False,
        ),
    ]
    for arc, g in ARCS:
        lines.append(
            _line(
                2,
                f"gate: {arc}",
                g,
                "Verified",
                g,
                "chief digital officer",
                "last quarter",
                False,
            )
        )
    if version == 1:
        lines[0]["claim"] = None
        lines[5]["baseline"] = None
    if version == 2:
        lines = [x for x in lines if x["gate"] != "Not approved"]
    return lines


def check_pack(lines, register_gates=ARCS):
    """The rules the audit committee asked for. Returns the failures."""
    bad = []
    for x in lines:
        for k in ("claim", "owner", "baseline"):
            if not x[k]:
                bad.append(f"page {x['page']}: {x['label']}: no {k}")
    shown = {
        x["label"][6:] for x in lines if x["label"].startswith("gate: ")
    }
    for arc, g in register_gates:
        if g == "Not approved" and arc not in shown:
            bad.append(f"page 2: refused gate missing: {arc}")
    return bad


# ------------------------------------------------- 8. register
def _rline(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register55():
    """Chapter 54's 72 lines, then three: the figure page, the
    walkthrough and the audit committee's acceptance. Lines 73-75."""
    es = E.register54()
    p = page(REASSEMBLED, rerun=True)
    es = _rline(
        es,
        PAGE_ON,
        f"figure page FP-55, Q2 net billed: {len(p['lineage'])} upstream "
        f"nodes, {sum(f['fresh'] for f in p['freshness'])} of "
        f"{len(p['freshness'])} inputs fresh at 08:00; "
        f"{'served' if p['served'] else 'withheld'}",
        P.digest(
            dict(
                fig={k: str(v) for k, v in p["figure"].items()},
                lineage=p["lineage"],
                blocks=p["blocks"],
            )
        ),
    )
    w = walk()
    es = _rline(
        es,
        WALK_ON,
        f"walkthrough WT-55: {sum(x['agrees'] for x in w)} of {len(w)} "
        "sampled lines reperformed from documents; "
        + (
            "controls operating"
            if all(x["agrees"] for x in w)
            else "a deviation to evaluate"
        ),
        P.digest([(x["sid"], str(x["billed"])) for x in w]),
    )
    es = _rline(
        es,
        COMMITTEE_ON,
        f"audit committee: board pack version 3 accepted, "
        f"{len(check_pack(pack(3)))} failures; keyed amendment disclosed",
        P.digest(
            [sorted((k, str(v)) for k, v in x.items()) for x in pack(3)]
        ),
    )
    return es
