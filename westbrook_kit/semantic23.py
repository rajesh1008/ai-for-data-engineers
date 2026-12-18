"""Chapter 23, revision B05: the model that runs inside the query.

A model called as a SQL function runs once for every row the query
reaches. This lab puts 40,000 invented claim notes through the same
yes or no question ("does the note describe physical damage to the
goods?") in four ways: a rule tier first, a model on every row, the
same with retries, and rules first with the model on what is left. The
model is a seeded stand-in: it answers correctly with an assumed
probability, otherwise gives the opposite answer, and sometimes
returns NULL, as a row-wise function does when it cannot process the
input. Nothing here measures any real model or any vendor's function,
and every price, rate and note is invented (configs/ch23.yaml,
semantic block).

Run: python -m westbrook_kit.semantic23
"""

import hashlib
import math
import random
import re
import textwrap
from collections import Counter
from functools import lru_cache

N = 40000
SEED = 234
GOLDEN = 600
PROMPT_TOKENS = 40  # the instruction wrapped around each note
USD_PER_MTOK = 1.00  # assumed price per million input tokens
P_OK = {"easy": 0.985, "medium": 0.93, "hard": 0.72}
P_ERR = 0.012  # a call that cannot process its input
P_ERR_LONG = 0.25  # the same, for a long forwarded chain
P_STUCK = 0.002  # a note that errors on every attempt
PERSON_SECONDS = 20  # as Chapter 23's person
PERSON_USD_HOUR = 31.40
REFRESHES_A_DAY = 20  # a dashboard over a view that holds the call
DAYS = 30
CATEGORIES = 12  # claim categories a join would test each note against

KINDS = [
    # name, weight, truth, difficulty
    ("clear damage", 0.17, True, "easy"),
    ("indirect damage", 0.07, True, "medium"),
    ("spanish damage", 0.02, True, "medium"),
    ("hedged damage", 0.04, True, "hard"),
    ("mixed", 0.03, True, "medium"),
    ("hedged, no claim", 0.03, False, "hard"),
    ("negated", 0.14, False, "easy"),
    ("spanish, none", 0.02, False, "medium"),
    ("keyword trap", 0.04, False, "medium"),
    ("other issue", 0.27, False, "easy"),
    ("routine", 0.15, False, "easy"),
    ("long chain", 0.02, None, "medium"),
]
SITES = ["STL-07", "CHI-04", "DAL-02", "ATL-11", "PHX-03", "MEM-05"]
CLEAR = [
    "pallet crushed at the dock, {n} cartons split",
    "{n} cartons torn open and leaking on arrival",
    "load shifted, {n} cartons broken, product spilled",
    "pallet soaked through, {n} cartons wet at the base",
    "stack caved in on the left side, {n} cartons crushed",
]
INDIRECT = [
    "forklift went through {n} cartons at unload",
    "cartons soft at the base after the rain, rewrapped",
    "corner of the pallet gave way in the trailer",
    "shrink wrap gone and the top layer on the floor",
    "reefer failed overnight, cartons soft and sagging at the base",
]
SPANISH = [
    "cajas mojadas, {n} paletas",
    "paleta aplastada en el muelle",
    "{n} cajas rotas al descargar",
]
HEDGED = [
    "{n} cartons look tired, maybe the forklift, driver unsure",
    "bottom layer slightly squashed, could be how it was loaded",
    "not sure if the wet patch came from the load or the trailer",
]
MIXED = [
    "no damage noted on the pallet, {n} cartons crushed at the back",
    "no visible damage outside, {n} cartons broken inside",
]
HEDGED_NONE = [
    "carton corner dented, product fine, consignee signed clean",
    "outer wrap marked, nothing inside affected",
]
NEGATED = [
    "no damage noted, {n} pallets checked in",
    "{n} pallets received undamaged",
    "no visible damage, consignee signed",
]
SPANISH_NONE = ["sin daños, {n} paletas", "sin daños en la entrega"]
TRAP = [
    "wet floor at the dock, pallets fine",
    "broken pallet jack at the site, load fine",
    "torn paperwork, pallets accepted",
]
OTHER = [
    "consignee closed, truck turned away",
    "short {n} pallets against the booking",
    "reefer at 9 C on arrival, temperature log attached",
    "paperwork late, delivery accepted next day",
    "appointment missed, rebooked for tomorrow",
]
ROUTINE = [
    "delivered, signed, {n} pallets",
    "unloaded without issues",
    "on time, no issues",
]
LONG = (
    "forwarded from the carrier: please see the thread below, the "
    "claims team asked for photographs and the driver's statement. "
)

DAMAGE = re.compile(
    r"\b(crush\w*|split|torn|broken|leaking|soaked|wet|caved|spilled)\b"
)
NEG = re.compile(
    r"\b(no|nil|without) (visible |noted )?(damage|leaks?|wet)\b"
    r"|\bundamaged\b|\bsin da[ñn]os\b|\b(goods|load) (dry|intact)\b"
)
CONTRA = re.compile(r"\b(fine|dry|accepted|intact)\b")
OTHERKW = re.compile(
    r"\b(closed|turned away|short|late|reefer|temperature|appointment"
    r"|signed|delivered|issues)\b"
)


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(
        textwrap.fill(
            s, 72, subsequent_indent="    ", break_on_hyphens=False
        )
    )


def u(*key):
    """A uniform number in [0, 1) from a key; no hash(), so the
    output does not depend on PYTHONHASHSEED."""
    h = hashlib.sha256("|".join(map(str, key)).encode()).hexdigest()
    return int(h[:8], 16) / 2**32


def pick(rng, pool):
    return rng.choice(pool).format(n=rng.randint(2, 9))


@lru_cache(maxsize=None)
def make_notes():
    rng = random.Random(SEED)
    weights = [k[1] for k in KINDS]
    pools = {
        "clear damage": CLEAR,
        "indirect damage": INDIRECT,
        "spanish damage": SPANISH,
        "hedged damage": HEDGED,
        "mixed": MIXED,
        "hedged, no claim": HEDGED_NONE,
        "negated": NEGATED,
        "spanish, none": SPANISH_NONE,
        "keyword trap": TRAP,
        "other issue": OTHER,
        "routine": ROUTINE,
    }
    notes = []
    for i in range(N):
        name, _, truth, diff = rng.choices(KINDS, weights)[0]
        if name == "long chain":
            truth = rng.random() < 0.4
            body = pick(rng, CLEAR if truth else ROUTINE)
            text = LONG * rng.randint(3, 6) + body
        else:
            text = pick(rng, pools[name])
        site = rng.choice(SITES)
        notes.append(
            dict(
                i=i,
                kind=name,
                truth=truth,
                diff=diff,
                text=f"{site}: {text}",
            )
        )
    return notes


def tokens(note):
    return math.ceil(len(note["text"].split()) * 1.4) + PROMPT_TOKENS


def call_usd(note):
    return tokens(note) * USD_PER_MTOK / 1e6


def person_usd():
    return PERSON_SECONDS * PERSON_USD_HOUR / 3600


def rule_tier(note):
    """True, False, or None when the rules abstain."""
    t = note["text"].lower()
    hit = DAMAGE.search(t)
    if hit and (NEG.search(t) or CONTRA.search(t)):
        return None  # a damage word and a denial: do not guess
    if NEG.search(t):
        return False
    if hit:
        return True
    if OTHERKW.search(t):
        return False
    return None


def model_filter(note, run, attempt):
    """The stand-in for AI_FILTER-style row-wise calls: True, False
    or None (NULL) when the row cannot be processed."""
    i = note["i"]
    if u("stuck", i) < P_STUCK:
        return None
    long = note["kind"] == "long chain"
    if u(run, i, attempt, "e") < (P_ERR_LONG if long else P_ERR):
        return None
    right = u(run, i, attempt, "v") < P_OK[note["diff"]]
    return note["truth"] if right else not note["truth"]


def run_filter(rows, run, retries=0):
    """One pass of the function over rows; a NULL is retried up to
    `retries` times. Returns verdicts by note id, calls and dollars."""
    verdicts, calls, usd = {}, 0, 0.0
    for n in rows:
        v = None
        for a in range(retries + 1):
            calls += 1
            usd += call_usd(n)
            v = model_filter(n, run, a)
            if v is not None:
                break
        verdicts[n["i"]] = v
    return verdicts, calls, usd


def cascade(rows, retries=2):
    """Rules first; the model only on the rows the rules abstain on;
    a row still NULL after its retries is queued for a person."""
    settled, queue, calls, usd = {}, [], 0, 0.0
    left = []
    for n in rows:
        v = rule_tier(n)
        if v is None:
            left.append(n)
        else:
            settled[n["i"]] = v
    got, calls, usd = run_filter(left, "C", retries)
    for n in left:
        v = got[n["i"]]
        if v is None:
            queue.append(n["i"])
        else:
            settled[n["i"]] = v
    return settled, queue, calls, usd


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def wrong(rows, verdicts):
    return sum(
        1
        for n in rows
        if verdicts.get(n["i"]) is not None
        and verdicts[n["i"]] != n["truth"]
    )


def s1(notes):
    rule("1. the notes")
    kinds = Counter(n["kind"] for n in notes)
    pos = sum(n["truth"] for n in notes)
    print(f"{'claim notes':<34}{len(notes):>8}")
    print(f"{'describe damage to the goods':<34}{pos:>8}")
    toks = sum(tokens(n) for n in notes)
    print(f"{'tokens per call, average':<34}{toks / len(notes):>8.1f}")
    print(
        f"{'cost of one pass at $1 per Mtok':<34}"
        f"{'$' + format(toks * USD_PER_MTOK / 1e6, '.2f'):>8}"
    )
    for k, c in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f"  {k:<32}{c:>8}")


def s2(notes):
    rule("2. deterministic first: three rules and an abstention")
    v = {n["i"]: rule_tier(n) for n in notes}
    settled = [n for n in notes if v[n["i"]] is not None]
    left = [n for n in notes if v[n["i"]] is None]
    w = wrong(notes, v)
    lp = sum(n["truth"] for n in left)
    print(f"{'settled by the rules':<34}{len(settled):>8}")
    print(
        f"{'  share of all notes':<34}{len(settled) / len(notes):>8.1%}"
    )
    print(f"{'  wrong':<34}{w:>8}")
    print(
        f"{'  wrong, share of those settled':<34}{w / len(settled):>8.1%}"
    )
    print(f"{'left for a model or a person':<34}{len(left):>8}")
    print(f"{'  of them describing damage':<34}{lp:>8}")
    top = Counter(n["kind"] for n in left).most_common(3)
    for k, c in top:
        print(f"  left: {k:<26}{c:>8}")
    bad = Counter(n["kind"] for n in settled if v[n["i"]] != n["truth"])
    for k, c in bad.most_common():
        print(f"  wrong: {k:<25}{c:>8}")


def s3(notes):
    rule("3. the model on every row, as a WHERE clause would")
    A, calls, usd = run_filter(notes, "A")
    t = sum(1 for v in A.values() if v is True)
    f = sum(1 for v in A.values() if v is False)
    nl = sum(1 for v in A.values() if v is None)
    print(f"{'calls':<34}{calls:>8}")
    print(f"{'cost':<34}{'$' + format(usd, '.2f'):>8}")
    print(f"{'TRUE':<34}{t:>8}")
    print(f"{'FALSE':<34}{f:>8}")
    print(f"{'NULL (the query still succeeds)':<34}{nl:>8}")
    print(f"{'  share of all rows':<34}{nl / len(notes):>8.1%}")
    print(f"{'rows with the filter':<34}{t:>8}")
    print(f"{'rows with NOT the filter':<34}{f:>8}")
    print(f"{'rows in neither':<34}{nl:>8}")
    nlp = sum(1 for n in notes if A[n["i"]] is None and n["truth"])
    print(f"{'  NULL rows that describe damage':<34}{nlp:>8}")
    wr = wrong(notes, A)
    fp = sum(1 for n in notes if A[n["i"]] is True and not n["truth"])
    fn = sum(1 for n in notes if A[n["i"]] is False and n["truth"])
    print(f"{'wrong answers (FALSE or TRUE)':<34}{wr:>8}")
    print(f"{'  TRUE where no damage':<34}{fp:>8}")
    print(f"{'  FALSE where damage':<34}{fn:>8}")
    B, _, _ = run_filter(notes, "B")
    diff = [n for n in notes if A[n["i"]] != B[n["i"]]]
    tb = sum(1 for v in B.values() if v is True)
    print(f"\nthe same query run again:")
    print(f"{'  rows whose answer changed':<34}{len(diff):>8}")
    print(
        f"{'  of them hedged or long':<34}"
        f"{sum(1 for n in diff if n['diff'] == 'hard' or n['kind'] == 'long chain'):>8}"
    )
    print(
        f"{'  NULL in one run, not the other':<34}"
        f"{sum(1 for n in diff if (A[n['i']] is None) != (B[n['i']] is None)):>8}"
    )
    print(f"{'  rows with the filter, first run':<34}{t:>8}")
    print(f"{'  rows with the filter, second run':<34}{tb:>8}")
    bk = Counter(n["kind"] for n in diff).most_common(3)
    for k, c in bk:
        print(f"  changed: {k:<23}{c:>8}")


def s4(notes):
    rule("4. retries, and what they do to the answer")
    print(
        f"{'retries':<9}{'calls':>8}{'cost':>9}{'NULL':>7}"
        f"{'TRUE':>7}{'wrong':>7}"
    )
    base = None
    for r in (0, 1, 2, 3):
        V, calls, usd = run_filter(notes, "A", r)
        nl = sum(1 for v in V.values() if v is None)
        t = sum(1 for v in V.values() if v is True)
        print(
            f"{r:<9}{calls:>8}{'$' + format(usd, '.2f'):>9}"
            f"{nl:>7}{t:>7}{wrong(notes, V):>7}"
        )
        if r == 0:
            base = V
        if r == 2:
            two = V
    res = [
        n
        for n in notes
        if base[n["i"]] is None and two[n["i"]] is not None
    ]
    gained = sum(1 for n in res if two[n["i"]] is True)
    stuck = sum(1 for n in notes if u("stuck", n["i"]) < P_STUCK)
    print(f"\n{'rows a retry rescued (2 retries)':<36}{len(res):>6}")
    print(f"{'  that joined the TRUE rows':<36}{gained:>6}")
    print(f"{'rows NULL on every attempt':<36}{stuck:>6}")
    B, _, _ = run_filter(notes, "B", 2)
    diff = sum(1 for n in notes if two[n["i"]] != B[n["i"]])
    nb = sum(1 for v in B.values() if v is None)
    print(f"{'two retries, run again: changed':<36}{diff:>6}")
    print(f"{'  NULL in the second run':<36}{nb:>6}")


def s5(notes):
    rule("5. the golden set: a filter is a classifier")
    rng = random.Random(SEED + 1)
    gs = rng.sample(notes, GOLDEN)
    A, _, _ = run_filter(notes, "A")
    pos = [n for n in gs if n["truth"]]
    tp = sum(1 for n in pos if A[n["i"]] is True)
    nl = sum(1 for n in gs if A[n["i"]] is None)
    said = [n for n in gs if A[n["i"]] is True]
    ok = sum(1 for n in said if n["truth"])
    lo, hi = wilson(tp, len(pos))
    print(f"{'golden set (a person read each)':<34}{GOLDEN:>8}")
    print(f"{'  describing damage':<34}{len(pos):>8}")
    print(
        f"{'  cost of a person reading them':<34}"
        f"{'$' + format(GOLDEN * person_usd(), '.2f'):>8}"
    )
    print(f"{'  NULL from the function':<34}{nl:>8}")
    print(
        f"{'  precision (TRUE that are damage)':<34}"
        f"{ok / len(said):>8.3f}"
    )
    print(
        f"{'  recall (damage that came back TRUE)':<34}"
        f"{tp / len(pos):>8.3f}"
    )
    print(f"{'  recall, 95% interval':<34}{lo:>8.3f}{hi:>8.3f}")
    allp = [n for n in notes if n["truth"]]
    atp = sum(1 for n in allp if A[n["i"]] is True)
    allsaid = [n for n in notes if A[n["i"]] is True]
    print("on all 40,000 (fixture only):")
    print(
        f"{'  precision':<34}"
        f"{sum(1 for n in allsaid if n['truth']) / len(allsaid):>8.3f}"
    )
    print(f"{'  recall':<34}{atp / len(allp):>8.3f}")
    print("recall by kind, all notes where damage is described:")
    for name, _, truth, _ in KINDS:
        k = [n for n in notes if n["kind"] == name and n["truth"]]
        if not k:
            continue
        r = sum(1 for n in k if A[n["i"]] is True) / len(k)
        g = sum(1 for n in gs if n["kind"] == name and n["truth"])
        print(f"  {name:<22}{r:>6.3f}{len(k):>8}  in golden: {g}")


def s6(notes):
    rule("6. four ways to answer the question")
    pu = person_usd()

    def line(name, calls, usd, held, bad, unseen):
        print(
            f"{name:<27}{calls:>6}{usd:>8.2f}{held:>6}{bad:>6}"
            f"{unseen:>7}{held * pu:>9.2f}"
        )

    print(
        f"{'':<27}{'calls':>6}{'model $':>8}{'held':>6}"
        f"{'wrong':>6}{'unseen':>7}{'person $':>9}"
    )
    A, calls, usd = run_filter(notes, "A")
    nl = sum(1 for v in A.values() if v is None)
    line("a. model on every row", calls, usd, 0, wrong(notes, A), nl)
    R = {n["i"]: rule_tier(n) for n in notes}
    held = sum(1 for v in R.values() if v is None)
    line("b. rules, rest to a person", 0, 0, held, wrong(notes, R), 0)
    S, q, c_calls, c_usd = cascade(notes)
    line(
        "c. rules, model, queue",
        c_calls,
        c_usd,
        len(q),
        wrong(notes, S),
        0,
    )
    line("d. a person reads all", 0, 0, len(notes), 0, 0)
    print(f"\n{'a person, per note':<36}{'$' + format(pu, '.4f'):>8}")
    print(
        f"{'cost of c with its queue':<36}"
        f"{'$' + format(c_usd + len(q) * pu, '.2f'):>8}"
    )
    qs = set(q)
    print(
        f"{'queued rows that describe damage':<36}"
        f"{sum(1 for n in notes if n['i'] in qs and n['truth']):>8}"
    )
    refreshes = REFRESHES_A_DAY * DAYS
    print("a view that holds the call:")
    print(
        f"{'  read ' + str(REFRESHES_A_DAY) + ' times a day for 30 days':<36}"
        f"{'$' + format(usd * refreshes, ',.2f'):>8}"
    )
    print(
        f"{'  verdicts stored once':<36}{'$' + format(usd, '.2f'):>8}"
    )
    jc = len(notes) * CATEGORIES
    jt = sum(tokens(n) for n in notes) * CATEGORIES
    print(f"{'a join to 12 categories, calls':<36}{jc:>8}")
    print(
        f"{'  cost':<36}"
        f"{'$' + format(jt * USD_PER_MTOK / 1e6, '.2f'):>8}"
    )
    out(
        "Strategy a leaves its NULL rows in no result at all and says "
        "nothing; b and c put every row they cannot settle in front of "
        "a person, so no row is unseen."
    )


def main():
    notes = make_notes()
    s1(notes)
    s2(notes)
    s3(notes)
    s4(notes)
    s5(notes)
    s6(notes)


if __name__ == "__main__":
    main()
