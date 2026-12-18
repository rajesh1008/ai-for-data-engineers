"""Chapter 42: what the claims-desk assistant costs, in tokens, in
scans and in people, and the cost of a validated field.

Four ledgers over fixtures the book already owns. (1) Tokens: the
twenty days of Chapter 40's quiet traffic, priced at Chapter 39's
card. (2) Prompt caching: the same calls replayed against a cache
with a minimum length and a lifetime. (3) Scans: the tables of
Chapter 29's warehouse, with the bytes each query shape would be
billed for, and a per-second warehouse billed for the same
cadence. (4) People: Chapter 23's receipts and its seven strategies,
costed by the validated field. A cost card, a six-row gate and two
register lines (gate 42) put the numbers on the same discipline as
a manifest.

Nothing here calls a model, a warehouse or a billing API. Every
price, multiplier, scale, minute and limit is assumed and listed in
configs/ch42.yaml. Earlier fixtures are read from their own modules
and are not edited.
"""

import datetime as dt
import statistics

from . import deterministic as D
from . import gates37 as P
from . import pods as K
from . import release40 as R
from . import sqlgov as Q
from . import surface41 as V
from . import trace39 as T

GATE = 42
ASKED_ON = "2028-06-26"  # Monday: the finance side asks for a number
ALLOWED_ON = "2028-06-27"  # Tuesday: the limits are allowed
RECORDED_ON = "2028-06-28"  # Wednesday: the card, before it is read

# ------------------------------------------------ assumed (ch42.yaml)
PRICES = {  # dollars per million tokens (input, output)
    "claims-model-a@2028-02": (T.PRICE_IN, T.PRICE_OUT),
    "claims-model-b@2028-06": (T.PRICE_IN * 1.2, T.PRICE_OUT * 1.2),
}
CACHE_WRITE = {5: 1.25, 60: 2.0}  # multiples of the input price
CACHE_READ = 0.1
SYSTEM_TOKENS = 280  # the stable start of every call (assumed)
V8_ADD = 900  # policy text a prompt v8 would add to every call
MINIMA = (512, 1024, 2048, 4096)  # minimum cacheable lengths listed
MANUAL_MIN = 12.0  # minutes to handle a claim query unaided
REVIEW_MIN = {"act": 2.0, "ask": 4.0}  # minutes to review a proposal
REWORK_MIN = 15.0  # minutes to put right a wrong proposal
SCALE = 3000  # production is this many fixture rows per fixture row
USD_PER_TIB = 6.25  # assumed on-demand price per tebibyte scanned
MIN_BILLED = 10 * 10**6  # bytes: the least charged per table
BLOCK = 2**20  # bytes a clustered lookup is assumed to read
WH_CREDITS_HR = 2.0  # a Small warehouse (the doc's own example)
CREDIT_USD = 3.0  # assumed
WH_MIN_S, SUSPEND_S, QUERY_S = 60, 60, 4  # assumed except the minute
FIELD_TOKENS = (1000, 100)  # input, output per field call (assumed)
ERROR_USD = 2.5  # assumed cost of one wrong accepted field
EMBED_USD_PER_M = 0.10  # assumed price of embedding a million tokens

COST_CARD = dict(
    run_usd_p95_max=0.0200,
    scan_gib_day_max=2.0,
    field_usd_max=0.0150,
    error_usd=ERROR_USD,
    priced_routes=tuple(sorted(PRICES)),
)
AUTHORITY42 = dict(
    run_usd_p95_max="Martin Hollings",
    scan_gib_day_max="Erik Lundgren",
    field_usd_max="Martin Hollings",
    error_usd="Martin Hollings",
    priced_routes="Erik Lundgren",
)


def card_digest(card=None):
    return P.digest(card or COST_CARD)


# ------------------------------------------------------- 1 the meter
def traffic():
    """The twenty days of the control (M2), 600 runs."""
    return R.release_stream()[0]


def chat_spans(t):
    return [s for s in t.spans if s.name.startswith("chat")]


def run_usd(t, model="claims-model-a@2028-02"):
    pi, po = PRICES[model]
    return (t.tokens_in * pi + t.tokens_out * po) / 1e6


def ledger(trs, key=lambda t: t.stratum):
    """Per group: runs, mean tokens in and out, mean dollars."""
    out = {}
    for t in trs:
        out.setdefault(key(t), []).append(t)
    return {
        k: dict(
            runs=len(v),
            tin=statistics.mean(t.tokens_in for t in v),
            tout=statistics.mean(t.tokens_out for t in v),
            usd=statistics.mean(run_usd(t) for t in v),
        )
        for k, v in sorted(out.items())
    }


def split(trs):
    """Share of tokens and of dollars that are output."""
    ti = sum(t.tokens_in for t in trs)
    to = sum(t.tokens_out for t in trs)
    di, do = ti * T.PRICE_IN, to * T.PRICE_OUT
    return to / (ti + to), do / (di + do)


# ------------------------------------------------------ 2 the cache
def timeline(trs):
    """Every model call in time order: (absolute minute, run number,
    position in the run, kind, input tokens)."""
    out = []
    for t, k, m in V.model_calls(trs):
        cs = chat_spans(t)
        s = t.spans[k]
        i = cs.index(s)
        kind = (
            "plan"
            if i == 0
            else "final" if i == len(cs) - 1 else "step"
        )
        day = t.day.toordinal() * 1440
        out.append(
            (
                day + m,
                t.n,
                k,
                kind,
                s.attrs["gen_ai.usage.input_tokens"],
            )
        )
    return sorted(out)


def cache_study(trs, add=0, ttl=None, minimum=1024):
    """The model calls of the traffic against a cache of one prefix.
    `add` tokens of policy text are put in front of every call; the
    prefix is SYSTEM_TOKENS plus `add`. A call whose prefix is shorter
    than the minimum is not cached. A cache entry lives `ttl` minutes
    from its last use. Returns dollars, calls, hits and writes."""
    pi, po = PRICES["claims-model-a@2028-02"]
    prefix = SYSTEM_TOKENS + add
    live = prefix >= minimum and ttl is not None
    last, usd, hits, writes, eligible = None, 0.0, 0, 0, 0
    per_run = {}
    for m, n, k, kind, tin in timeline(trs):
        tin += add
        c = tin * pi
        if live:
            eligible += 1
            if last is not None and m - last <= ttl:
                c = (tin - prefix) * pi + prefix * pi * CACHE_READ
                hits += 1
            else:
                c = (tin - prefix) * pi + prefix * pi * CACHE_WRITE[ttl]
                writes += 1
            last = m
        per_run[n] = per_run.get(n, 0.0) + c / 1e6
        usd += c / 1e6
    outp = sum(t.tokens_out for t in trs) * po / 1e6
    for t in trs:
        per_run[t.n] += t.tokens_out * po / 1e6
    return dict(
        usd=usd + outp,
        input_usd=usd,
        calls=len(timeline(trs)),
        eligible=eligible,
        hits=hits,
        writes=writes,
        per_run=[per_run[t.n] for t in trs],
    )


def reads_to_repay(ttl):
    """Reads of a cached prefix that repay one write."""
    return (CACHE_WRITE[ttl] - 1.0) / (1.0 - CACHE_READ)


# ------------------------------------------------------- 3 the scans
def widths():
    """Mean billed bytes of each column of each table, as a columnar
    warehouse counts them: 8 for a number or a date, 2 plus the UTF-8
    length for a string. Measured on the fixture's rows."""
    D0 = Q.make_data()
    out = {}
    for tab in ("loads", "orders", "claims", "notes"):
        rows = D0[tab]
        out[tab] = dict(rows=len(rows), cols={})
        for c in rows[0]:
            if c.endswith("_date") or isinstance(
                rows[0][c], (int, float)
            ):
                w = 8.0
            else:
                w = statistics.mean(
                    2 + len(str(r[c]).encode()) for r in rows
                )
            out[tab]["cols"][c] = w
    return out


def window_share(days=14):
    """The share of loads in the last `days` days of the fixture's
    ship dates: what a partition filter on ship_date leaves."""
    ds = sorted(r["ship_date"] for r in Q.make_data()["loads"])
    last = dt.date.fromisoformat(ds[-1])
    cut = (last - dt.timedelta(days=days - 1)).isoformat()
    return sum(d >= cut for d in ds) / len(ds)


SHAPES = (  # name, table, columns, pruning
    (
        "claim lookup, columns named, clustered",
        "claims",
        ("claim_id", "load_id", "kind", "amount", "filed_date"),
        "cluster",
    ),
    ("claim lookup, SELECT *, not clustered", "claims", "*", "none"),
    ("notes of a load, SELECT *", "notes", "*", "none"),
    ("notes of a load, SELECT * LIMIT 10", "notes", "*", "none"),
    (
        "notes of a load, id and kind, clustered",
        "notes",
        ("note_id", "load_id", "kind"),
        "cluster",
    ),
    (
        "scorecard, fortnight, partitioned",
        "loads",
        ("load_id", "carrier_id", "ship_date"),
        "partition",
    ),
    (
        "scorecard, fortnight, not partitioned",
        "loads",
        ("load_id", "carrier_id", "ship_date"),
        "none",
    ),
)
SHAPE = {s[0]: s for s in SHAPES}
FOUND = {  # queries a day in the log of 19 to 23 June (assumed)
    "claim lookup, SELECT *, not clustered": None,  # the tool's own
    "notes of a load, SELECT * LIMIT 10": 12,
    "scorecard, fortnight, not partitioned": 1,
}
FIXED = {
    "claim lookup, columns named, clustered": None,
    "notes of a load, id and kind, clustered": 12,
    "scorecard, fortnight, partitioned": 1,
}


def lookups_a_day(trs=None):
    """get_claim calls a working day in the traffic."""
    trs = trs or traffic()
    n = sum(
        s.attrs["gen_ai.tool.name"] == "get_claim"
        for t in trs
        for s in t.tools
    )
    return round(n / len({t.day for t in trs}))


def mix_bytes(mix, w=None, trs=None):
    """Bytes billed in a working day for a mix of query shapes."""
    w = w or widths()
    n = lookups_a_day(trs)
    return sum(
        bytes_billed(SHAPE[k], w) * (n if v is None else v)
        for k, v in mix.items()
    )


def bytes_billed(shape, w=None, scale=SCALE):
    name, tab, cols, prune = shape
    w = w or widths()
    t = w[tab]
    names = list(t["cols"]) if cols == "*" else cols
    full = t["rows"] * scale * sum(t["cols"][c] for c in names)
    if prune == "cluster":
        full = min(full, BLOCK)
    elif prune == "partition":
        full = full * window_share()
    return max(MIN_BILLED, full)


def scan_usd(b):
    return b / 2**40 * USD_PER_TIB


def warehouse_usd(times_min, query_s=QUERY_S, suspend=SUSPEND_S):
    """Dollars for queries starting at the given minutes on a
    warehouse billed per second with a one-minute minimum on each
    resume and `suspend` seconds of idle before it suspends."""
    secs, end = 0.0, None
    cur_start = None
    spans = []
    for m in sorted(times_min):
        s = m * 60.0
        if end is not None and s <= end:
            end = max(end, s + query_s + suspend)
        else:
            if end is not None:
                spans.append((cur_start, end))
            cur_start, end = s, s + query_s + suspend
    if end is not None:
        spans.append((cur_start, end))
    secs = sum(max(WH_MIN_S, b - a) for a, b in spans)
    return secs / 3600 * WH_CREDITS_HR * CREDIT_USD, len(spans), secs


# ------------------------------------------------- 4 validated fields
def field_bill(res, tier="middle tier", batch=False, err=None):
    err = ERROR_USD if err is None else err
    """What the month of receipts cost under one strategy's result,
    with the model priced from a card and a person from Chapter 23."""
    c = K.PRICE_CARDS[tier]
    tin, tout = FIELD_TOKENS
    per = (tin * c["input"] + tout * c["output"]) / 1e6
    mult = K.BATCH_MULTIPLIER if batch else 1.0
    model = res["calls"] * per * mult
    person = (
        res["held"]
        * D.PERSON["seconds"]
        / 3600
        * D.PERSON["usd_per_hour"]
    )
    n, wrong, held = res["fields"], res["wrong"], res["held"]
    usd = model + person
    return dict(
        usd=usd,
        model=model,
        person=person,
        per_call=per * mult,
        per_field=usd / n,
        per_accepted=usd / (n - held) if n > held else float("inf"),
        per_correct=usd / (n - wrong),
        all_in=(usd + wrong * err) / n,
        wrong=wrong,
        held=held,
        calls=res["calls"],
    )


def strategies(data=None):
    data = data or D.make_receipts()
    return {s: D.run(data, s) for s in D.STRATEGIES}


def break_even_wrong(a, b, n=5000):
    """Extra wrong fields in 5,000 that the cheaper bill `a` can
    afford before it costs as much as `b`, at ERROR_USD each."""
    return (b["usd"] - a["usd"]) / ERROR_USD


# ------------------------------------------- 5 a claim, all in
def claim_usd(t, rate=D.PERSON["usd_per_hour"]):
    review = REVIEW_MIN[t.decision] * rate / 60
    rework = 0.0 if t.good else REWORK_MIN * rate / 60
    return dict(
        tokens=run_usd(t),
        review=review,
        rework=rework,
        total=run_usd(t) + review + rework,
    )


def manual_usd(rate=D.PERSON["usd_per_hour"]):
    return MANUAL_MIN * rate / 60


def break_even_wrong_share(trs, rate=D.PERSON["usd_per_hour"]):
    """The share of wrong proposals at which the assisted claim
    costs as much as the manual one, other costs as measured."""
    base = statistics.mean(
        run_usd(t) + REVIEW_MIN[t.decision] * rate / 60 for t in trs
    )
    return (manual_usd(rate) - base) / (REWORK_MIN * rate / 60)


# ------------------------------------------------ 6 a migration
def re_embed(
    chunks=48_000, tokens=190, per_hour=2_000_000, batch=False
):
    tok = chunks * tokens
    usd = tok / 1e6 * EMBED_USD_PER_M * (0.5 if batch else 1.0)
    return dict(tokens=tok, usd=usd, hours=tok / per_hour)


def replay_usd(trs, model="claims-model-b@2028-06"):
    """The stream of twenty days replayed once on another route."""
    return sum(run_usd(t, model) for t in trs)


# ----------------------------------------------- 7 performance
def latency(trs):
    ms = [t.ms for t in trs]
    chat = statistics.mean(
        sum(s.ms for s in chat_spans(t)) for t in trs
    )
    tool = statistics.mean(sum(s.ms for s in t.tools) for t in trs)
    return dict(
        p50=statistics.median(ms),
        p95=T.p95(ms),
        mean=statistics.mean(ms),
        chat=chat,
        tool=tool,
    )


def concurrency(trs, per_day=30, hours=8):
    """Mean number of runs in flight across a working day."""
    mean_s = statistics.mean(t.ms for t in trs) / 1000
    return per_day * mean_s / (hours * 3600)


# ----------------------------------------- 8 the card and the gate
def world(
    add=0,
    ttl=None,
    minimum=1024,
    model="claims-model-a@2028-02",
    mix=None,
    strategy="rules, model, validators",
    trs=None,
    strat=None,
):
    """The numbers a cost card is read against."""
    trs = trs or traffic()
    cs = cache_study(trs, add, ttl, minimum)
    runs = sorted(cs["per_run"])
    mix = FIXED if mix is None else mix
    res = (strat or strategies())[strategy]
    return dict(
        model=model,
        run_p95=runs[min(len(runs) - 1, int(0.95 * len(runs)))],
        run_mean=statistics.mean(runs),
        scan_gib_day=mix_bytes(mix, None, trs) / 2**30,
        field=field_bill(res)["all_in"],
        selects_star=[k for k in mix if SHAPE[k][2] == "*"],
        strategy=strategy,
    )


ROW_NAMES = (
    "every route has a price on the card",
    "p95 dollars of a run within the card's limit",
    "bytes billed a day within the card's limit",
    "all-in dollars per field within the card's limit",
    "no daily query selects every column of a table",
    "the card is on the register after the allowances",
)


def gate_rows(card, w, es):
    """Six rows over a world, the card and the register."""
    on_register = any(e.get("digest") == card_digest(card) for e in es)
    allowed = {
        e["kind"].split(":")[1].split()[0]
        for e in es
        if e["gate"] == GATE and e["kind"].startswith("proposal")
    }
    needs = {
        "run_usd_p95_max",
        "scan_gib_day_max",
        "field_usd_max",
        "error_usd",
    }
    rows = [
        (
            ROW_NAMES[0],
            w["model"] in card["priced_routes"],
            f"route {w['model']}",
        ),
        (
            ROW_NAMES[1],
            w["run_p95"] <= card["run_usd_p95_max"],
            f"{w['run_p95']:.4f} against {card['run_usd_p95_max']:.4f}",
        ),
        (
            ROW_NAMES[2],
            w["scan_gib_day"] <= card["scan_gib_day_max"],
            f"{w['scan_gib_day']:.2f} GiB against "
            f"{card['scan_gib_day_max']:.2f}",
        ),
        (
            ROW_NAMES[3],
            w["field"] <= card["field_usd_max"],
            f"{w['field']:.5f} against {card['field_usd_max']:.5f}",
        ),
        (
            ROW_NAMES[4],
            not w["selects_star"],
            f"{len(w['selects_star'])} found",
        ),
        (
            ROW_NAMES[5],
            on_register and needs <= allowed,
            f"recorded {on_register}; allowed {sorted(allowed)}",
        ),
    ]
    return rows


def passes(rows):
    return all(r[1] for r in rows)


def register42():
    """Chapter 41's twenty-four lines, then the allowances of the
    four limits (four lines) and the card recorded (one line):
    lines 25 to 29."""
    es = V.register41()
    for key, old, new in (
        ("run_usd_p95_max", "none", COST_CARD["run_usd_p95_max"]),
        ("scan_gib_day_max", "none", COST_CARD["scan_gib_day_max"]),
        ("field_usd_max", "none", COST_CARD["field_usd_max"]),
        ("error_usd", "none", COST_CARD["error_usd"]),
    ):
        es = P.append_event(
            es,
            GATE,
            key,
            old,
            new,
            ALLOWED_ON,
            f"allowed by {AUTHORITY42[key]}",
        )
    body = dict(
        gate=GATE,
        recorded=RECORDED_ON,
        kind="cost card recorded before it is read",
        digest=card_digest(),
    )
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def prefix_multiplier(times, ttl, prefix=1180, minimum=1024):
    """The mean cost, as a multiple of the uncached price, of the
    prefix of calls made at the given minutes against one entry of
    lifetime `ttl` minutes (None: no cache)."""
    if ttl is None or prefix < minimum:
        return 1.0
    last, total = None, 0.0
    for m in sorted(times):
        if last is not None and m - last <= ttl:
            total += CACHE_READ
        else:
            total += CACHE_WRITE[ttl]
        last = m
    return total / len(times)
