"""Language models from first principles, at pipeline scale (Chapter 3).

Everything here is standard-library Python and deterministic. Where a language model would be
called, a stand-in (`StandInReader`) produces next-token scores from fixed rules. The stand-in
does not measure any real model; it reproduces, by construction, behaviours that the studies
cited in Chapter 3 report, so that the pipeline around it can be built and tested.
"""
import math
import random
import re
from collections import Counter
from datetime import date

from . import pods as P

# ---------------------------------------------------------------- 1. tokens


def pre_split(text):
    """Split text into words and single punctuation marks, keeping a leading space on words,
    the way byte-level tokenisers pre-split before merging."""
    return re.findall(r" ?[A-Za-z]+| ?[0-9]| ?[^A-Za-z0-9\s]|\s+", text)


def merge_everywhere(words, pair):
    """Replace every adjacent occurrence of pair in every word with the merged symbol."""
    new = Counter()
    for w, n in words.items():
        out, i = [], 0
        while i < len(w):
            if i < len(w) - 1 and (w[i], w[i + 1]) == pair:
                out.append(w[i] + w[i + 1]); i += 2
            else:
                out.append(w[i]); i += 1
        new[tuple(out)] += n
    return new


def train_bpe(texts, n_merges=120):
    """Byte-pair encoding in its original form: start from characters and repeatedly merge the
    most frequent adjacent pair. Ties break alphabetically so that the result is reproducible."""
    words = Counter()
    for t in texts:
        for w in pre_split(t):              # words and punctuation, a leading space kept on words
            words[tuple(w)] += 1
    merges = []
    for _ in range(n_merges):
        pairs = Counter()
        for w, n in words.items():
            for a, b in zip(w, w[1:]):
                pairs[(a, b)] += n
        if not pairs:
            break
        best = min(pairs, key=lambda p: (-pairs[p], p))   # most frequent; ties broken alphabetically
        merges.append(best)
        words = merge_everywhere(words, best)
    return merges


def encode(text, merges):
    """Apply the learned merges, in the order they were learned, to each pre-split piece."""
    rank = {m: i for i, m in enumerate(merges)}
    tokens = []
    for w in pre_split(text):
        parts = list(w)
        while len(parts) > 1:
            pairs = [(rank.get((a, b), 10 ** 9), i) for i, (a, b) in enumerate(zip(parts, parts[1:]))]
            r, i = min(pairs)
            if r == 10 ** 9:
                break
            parts[i:i + 2] = [parts[i] + parts[i + 1]]
        tokens += parts
    return tokens


def training_texts(n=400, seed=7):
    """A small synthetic document set in the style of Westbrook's PODs and bills of lading."""
    r = random.Random(seed)
    words = ["Received", "in", "good", "order", "except", "as", "noted", "Delivered", "pallets", "cartons",
             "Shipment", "Customer", "Consignee", "Origin", "Ship", "date", "Driver", "Trailer", "Pieces",
             "weight", "Westbrook", "Logistics", "Proof", "of", "Delivery", "Bill", "Lading", "Shipper",
             "Halvorsen", "Home", "Pellham", "Foods", "Corrigan", "Tools", "store", "dock", "seal", "torn",
             "by", "Date", "Time", "Received", "by", "Date"]
    out = []
    for _ in range(n):
        k = r.randint(6, 14)
        line = " ".join(r.choice(words) for _ in range(k))
        line += f" WB-2026-{r.randint(100000, 199999)} {r.randint(1, 28):02d}/{r.randint(1, 12):02d}/26"
        out.append(line)
    return out


def real_tokens(text, encoding="o200k_base"):
    """Optional: the same text through a production tokeniser (tiktoken). This is a real
    tokeniser run, not a model run. Returns None when tiktoken is not installed."""
    try:
        import tiktoken
    except ImportError:
        return None
    enc = tiktoken.get_encoding(encoding)
    return [enc.decode([t]) for t in enc.encode(text)]


# ---------------------------------------------------------------- 2. attention

def softmax(xs, temperature=1.0):
    if temperature <= 0:                      # greedy: all mass on the largest score
        m = max(xs)
        hits = [1.0 if x == m else 0.0 for x in xs]
        s = sum(hits)
        return [h / s for h in hits]
    m = max(xs)
    e = [math.exp((x - m) / temperature) for x in xs]
    s = sum(e)
    return [v / s for v in e]


def attention(query, keys, values):
    """Scaled dot-product attention for one query: weights = softmax(q.k / sqrt(d)),
    output = the weighted sum of the values."""
    d = len(query)
    scores = [sum(q * k for q, k in zip(query, key)) / math.sqrt(d) for key in keys]
    w = softmax(scores)
    out = [sum(wi * v[j] for wi, v in zip(w, values)) for j in range(len(values[0]))]
    return scores, w, out


# Hand-set three-dimensional vectors for four context tokens, chosen to show the mechanism.
# Dimension 0 ~ "is a date", 1 ~ "is about delivery", 2 ~ "is about shipping".
ATTN_TOKENS = ["Ship date", "2026-03-31", "Received by ... Date", "03/04/26"]
ATTN_KEYS = [[0.9, 0.1, 1.6], [1.4, 0.0, 1.2], [0.9, 1.7, 0.1], [1.5, 1.4, 0.0]]
ATTN_VALUES = [[0.0, 0.0, 1.0], [1.0, 0.0, 1.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]]
ATTN_QUERY_DELIVERY = [1.2, 1.8, 0.0]     # "the delivery date is ..."
ATTN_QUERY_SHIP = [1.2, 0.0, 1.8]         # "the ship date is ..."


# ---------------------------------------------------------------- 3. the stand-in and sampling

MONTH_TOKENS = ["03", "04", "3", "4", "12"]


class StandInReader:
    """Deterministic stand-in for a model reading one handwritten date.

    It returns scores (logits) for the month token of an ISO date. With no context about the
    consignee, it prefers the month-first reading most of its training text would suggest; the
    instruction that Canadian and Mexican receivers write day first, together with the printed
    ship date, moves the scores. The numbers are fixed by hand; they illustrate the mechanism and
    are not measurements of any model."""

    def month_logits(self, written, day_first_hint=False, ship_date=None):
        a, b = written.split("/")[:2]
        scores = {t: -3.0 for t in MONTH_TOKENS}
        scores[a] = 2.0                        # month-first reading of a/b
        scores[b] = 1.3                        # day-first reading
        if day_first_hint:
            scores[b] += 1.6
            scores[a] -= 0.4
        if ship_date and day_first_hint:       # a delivery cannot precede the ship date
            ship_month = ship_date[5:7]
            if a < ship_month:
                scores[a] -= 0.8
        return scores


def sample(dist, r):
    x, acc = r.random(), 0.0
    for tok, p in dist:
        acc += p
        if x < acc:
            return tok
    return dist[-1][0]


def distribution(scores, temperature=1.0, top_p=1.0):
    toks = list(scores)
    probs = softmax([scores[t] for t in toks], temperature)
    ranked = sorted(zip(toks, probs), key=lambda tp: -tp[1])
    if top_p < 1.0:                            # nucleus: keep the smallest set with mass >= top_p
        kept, acc = [], 0.0
        for t, p in ranked:
            kept.append((t, p)); acc += p
            if acc >= top_p:
                break
        s = sum(p for _, p in kept)
        ranked = [(t, p / s) for t, p in kept]
    return ranked


def sample_counts(scores, temperature, n=1_000, seed=3, top_p=1.0):
    r = random.Random(seed)
    dist = distribution(scores, temperature, top_p)
    return Counter(sample(dist, r) for _ in range(n)), dist


# ---------------------------------------------------------------- 4. constrained decoding

DATE_VOCAB = ["2026", "2025", "26", "-", "/", "03", "04", "31", "n/a", "March", " "]
ISO_STATES = [{"2026", "2025"}, {"-"}, {"03", "04"}, {"-"}, {"03", "04", "31"}]   # YYYY-MM-DD as tokens


def next_scores(prefix, written, day_first_hint=False, ship_date=None):
    """The stand-in's scores for the next token of the delivery date, given what it has written
    so far. Left alone it prefers to copy the page ("03/04/26"); once it has started an ISO date,
    the month and day scores come from StandInReader."""
    a, b, yy = written.split("/")
    s = {t: -3.0 for t in DATE_VOCAB}
    n = len(prefix)
    if n == 0:
        s.update({a: 1.4, "2026": 1.0})               # copying the page is the likeliest start
    elif prefix[0] != "2026":                          # copying: a / b / yy
        s.update({"/": 1.5, "-": 0.2} if n in (1, 3) else {b: 1.8} if n == 2 else {yy: 1.6})
    elif n in (1, 3):
        s.update({"-": 1.5, "/": 0.5})
    elif n == 2:
        s.update(StandInReader().month_logits(written, day_first_hint, ship_date))
    else:
        s[b if prefix[2] == a else a] = 2.0           # the day is whichever number is not the month
    return s


def decode_date(written, constrained, day_first_hint=False, ship_date=None):
    """Greedy decoding of a five-token date. Unconstrained, the highest-scoring token wins at each
    step. Constrained, tokens the grammar does not allow in the current state are masked
    (probability zero) before the choice, which is how grammar-constrained decoders work (R045)."""
    out = []
    for i in range(5):
        scores = next_scores(out, written, day_first_hint, ship_date)
        allowed = ISO_STATES[i] if constrained else set(scores)
        out.append(max((v, t) for t, v in scores.items() if t in allowed)[1])
    return "".join(out)


# ---------------------------------------------------------------- 5. schemas and validation

POD_SCHEMA_REQUIRED = {
    "type": "object", "additionalProperties": False,
    "required": ["pod_id", "delivered_date", "received_by", "pieces"],
    "properties": {
        "pod_id": {"type": "string", "pattern": r"^POD-[0-9]{4}$"},
        "delivered_date": {"type": "string", "format": "date"},
        "received_by": {"type": "string"},
        "pieces": {"type": "integer"},
    },
}
POD_SCHEMA_NULLABLE = {
    **POD_SCHEMA_REQUIRED,
    "properties": {**POD_SCHEMA_REQUIRED["properties"],
                   "received_by": {"type": ["string", "null"]},
                   "received_by_evidence": {"type": ["string", "null"]}},
    "required": POD_SCHEMA_REQUIRED["required"] + ["received_by_evidence"],
}


def schema_errors(obj, schema):
    """A small JSON Schema subset: type, required, additionalProperties, pattern, format=date."""
    errs = []
    props = schema["properties"]
    for k in schema["required"]:
        if k not in obj:
            errs.append(f"missing {k}")
    for k, v in obj.items():
        if k not in props:
            errs.append(f"unexpected {k}"); continue
        spec = props[k]
        types = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        ok = any((t == "string" and isinstance(v, str)) or (t == "integer" and isinstance(v, int))
                 or (t == "null" and v is None) for t in types)
        if not ok:
            errs.append(f"{k} type"); continue
        if isinstance(v, str) and "pattern" in spec and not re.match(spec["pattern"], v):
            errs.append(f"{k} pattern")
        if isinstance(v, str) and spec.get("format") == "date":
            try:
                date.fromisoformat(v)
            except ValueError:
                errs.append(f"{k} format")
    return errs


def business_errors(obj, pod):
    """Rules the schema cannot express: a delivery is not before the ship date or after the scan."""
    errs = []
    d = obj["delivered_date"]
    if d < pod.ship_date:
        errs.append("delivered before shipped")
    if d > pod.scanned:
        errs.append("delivered after scanned")
    if obj["received_by"] is None:
        errs.append("no receiver on the page")
    return errs


def tms_errors(obj, pod):
    errs = []
    if obj["delivered_date"] != pod.tms_delivered:
        errs.append("date differs from TMS delivery event")
    if obj["pieces"] != pod.pieces_tms:
        errs.append("pieces differ from TMS")
    return errs


def standin_extract(pod, schema, day_first_rule=False):
    """The stand-in's structured output for one POD under a schema, decoded under a grammar that
    allows only months 01 to 12. The day-first rule ("Canadian and Mexican receivers write the day
    first") applies only to Canadian and Mexican consignees. With a required string for
    received_by and a blank receiver line, the stand-in fills the field with the nearest name on
    the page (the driver's), the behaviour R051 reports for required fields; with a nullable field
    and an evidence field, it returns null."""
    a, b, yy = pod.written_date.split("/")
    hint = day_first_rule and pod.consignee_country in ("CA", "MX")
    scores = StandInReader().month_logits(pod.written_date, hint, pod.ship_date if hint else None)
    valid = {t: v for t, v in scores.items() if t.isdigit() and 1 <= int(t) <= 12}   # the grammar's mask
    m = max(valid, key=valid.get)
    day = b if m == a else a
    delivered = f"20{yy}-{m.zfill(2)}-{day.zfill(2)}"
    nullable = "null" in str(schema["properties"]["received_by"]["type"])
    if pod.receiver is None:
        receiver, evidence = (None, None) if nullable else ("R. Okafor", None)
    else:
        receiver, evidence = pod.receiver, f"Received by: {pod.receiver}"
    obj = {"pod_id": pod.pod_id, "delivered_date": delivered, "received_by": receiver, "pieces": pod.pieces_written}
    if nullable:
        obj["received_by_evidence"] = evidence
    return obj


def wrong_fields(obj, pod):
    """Fields whose value differs from the reference (the TMS event and the receiver on the page)."""
    return [k for k, ok in (("delivered_date", obj["delivered_date"] == pod.tms_delivered),
                            ("received_by", obj["received_by"] == pod.receiver),
                            ("pieces", obj["pieces"] == pod.pieces_tms)) if not ok]


def route(pod, schema, day_first_rule=False):
    obj = standin_extract(pod, schema, day_first_rule)          # constrained output from the stand-in
    s = schema_errors(obj, schema)                              # 1. shape: types, required, format
    b = [] if s else business_errors(obj, pod)                  # 2. rules the schema cannot express
    t = [] if (s or b) else tms_errors(obj, pod)                # 3. agreement with the system of record
    outcome = "schema" if s else "business rule" if b else "TMS check" if t else "accepted"
    return obj, outcome, s + b + t, wrong_fields(obj, pod)


# ---------------------------------------------------------------- 6. context budgets

def count_tokens(text, merges=None):
    """Token count for budgeting. The lab uses the kit's trained BPE so that counts are
    deterministic; production code should count with the provider's tokeniser or token-counting
    endpoint for the exact model, because counts differ between tokenisers (R066)."""
    return len(encode(text, merges)) if merges else len(pre_split(text))


class ContextOverflow(Exception):
    pass


def assemble(parts, window, reserve_output, mode="fail_closed"):
    """Assemble a request from (name, tokens) parts in priority order. fail_closed raises when the
    parts plus the output reserve exceed the window; truncate drops whatever does not fit, which
    is what a naive client does, and reports what it dropped only if asked."""
    used, kept, dropped = 0, [], []
    budget = window - reserve_output
    for name, n in parts:
        if used + n <= budget:
            kept.append(name); used += n
        else:
            if mode == "fail_closed":
                raise ContextOverflow(f"{name} needs {n:,} tokens; {budget - used:,} left of {budget:,}")
            dropped.append(name)
    return used, kept, dropped


# ---------------------------------------------------------------- 7. cost per token

def doc_cost(row, card, batch=False, cache_prefix=False, token_factor=1.0):
    """Dollar cost of reading one document: (input + output) tokens x price, per attempt.
    Reasoning tokens are billed as output tokens (R060). token_factor models a tokeniser that
    produces more tokens for the same text (R066 reports about 30% for one model change)."""
    c = P.PRICE_CARDS[card] if isinstance(card, str) else card
    mult = P.BATCH_MULTIPLIER if batch else 1.0
    text_in = (row["text"] + (0 if cache_prefix else row["prefix"])) * token_factor
    cached_in = row["prefix"] * token_factor if cache_prefix else 0
    image_in = row["image"]                                # visual tokens do not depend on the text tokeniser
    out = (row["output"] + row["reasoning"]) * token_factor
    per_attempt = ((text_in + image_in) * c["input"] + cached_in * c["cached"] + out * c["output"]) / 1e6
    return per_attempt * row["attempts"] * mult


def cost_summary(rows, card, **kw):
    by = {}
    for r in rows:
        by.setdefault(r["doc_type"], []).append(doc_cost(r, card, **kw))
    allc = [x for v in by.values() for x in v]
    return {k: sum(v) / len(v) for k, v in by.items()}, sum(allc) / len(allc)


def cost_components(rows, card, doc_type="proof_of_delivery"):
    """Mean cost of one document split by what the tokens were."""
    c = P.PRICE_CARDS[card]
    sel = [r for r in rows if r["doc_type"] == doc_type]
    n = len(sel)
    parts = {
        "instructions and schema (prefix)": sum(r["prefix"] * r["attempts"] for r in sel) * c["input"],
        "OCR text": sum(r["text"] * r["attempts"] for r in sel) * c["input"],
        "page image": sum(r["image"] * r["attempts"] for r in sel) * c["input"],
        "JSON output": sum(r["output"] * r["attempts"] for r in sel) * c["output"],
        "reasoning": sum(r["reasoning"] * r["attempts"] for r in sel) * c["output"],
    }
    return {k: v / 1e6 / n for k, v in parts.items()}


def visual_tokens(width, height, max_edge=1_568, max_tokens=1_568, patch=28):
    """Visual-token count for an image under a provider rule of the form ceil(w/28) x ceil(h/28),
    after downscaling (aspect ratio kept) to a long-edge limit and a token limit (R068). The
    provider's reference implementation is authoritative; this reproduces the token counts in its
    published table for every size the tests check."""
    def tokens(s):
        return math.ceil(width * s / patch) * math.ceil(height * s / patch)
    s = min(1.0, max_edge / max(width, height))
    if tokens(s) > max_tokens:
        lo, hi = 0.0, s
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if tokens(mid) <= max_tokens else (lo, mid)
        s = lo
    return tokens(s), (int(width * s), int(height * s))
