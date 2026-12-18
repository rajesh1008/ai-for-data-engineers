"""Chapter 26: ways of finding what an assistant should read, and the
context built from what is found.

Four finders over the Chapter 25 claims-desk notes: a lexical scorer
(BM25), the exact vector search of Chapter 25, reciprocal rank fusion
of ranked lists, and a structured query on claim-line columns. Then a
context builder: a token budget, an order, and provenance on every
passage. Everything is synthetic and deterministic; no model and no
search engine is called. Seeds 260 and up.
"""
import math
import random
import re
from collections import Counter, defaultdict

import numpy as np

from . import vectors as V
from .fixtures import WAREHOUSES

TOKEN = re.compile(r"[a-z0-9-]+")


def tokens(text):
    """Lower-case runs of letters, digits and hyphens: the analyser."""
    return TOKEN.findall(text.lower())


def tokens_split(text):
    """An analyser that also splits at hyphens, so PO-16849 becomes
    po and 16849."""
    return re.findall(r"[a-z0-9]+", text.lower())


# ------------------------------------------------------------- lexical
class BM25:
    """An inverted index with Okapi BM25 scoring (Robertson and
    Zaragoza, 2009): for each query term, an idf weight times
    tf*(k1+1) / (tf + k1*(1 - b + b*dl/avdl)), summed over terms.
    The idf is the Lucene form ln(1 + (N-df+0.5)/(df+0.5)), which is
    never negative."""

    def __init__(self, texts, k1=1.2, b=0.75, analyser=None):
        self.k1, self.b = k1, b
        self.an = analyser or tokens
        self.n = len(texts)
        self.post = defaultdict(list)
        self.dl = np.zeros(self.n)
        for i, t in enumerate(texts):
            c = Counter(self.an(t))
            self.dl[i] = sum(c.values())
            for w, f in c.items():
                self.post[w].append((i, f))
        self.avdl = float(self.dl.mean())

    def idf(self, w):
        df = len(self.post.get(w, ()))
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def scores(self, query):
        s = np.zeros(self.n)
        for w in set(self.an(query)):
            if w not in self.post:
                continue
            idf = self.idf(w)
            for i, f in self.post[w]:
                norm = self.k1 * (1 - self.b + self.b * self.dl[i]
                                  / self.avdl)
                s[i] += idf * f * (self.k1 + 1) / (f + norm)
        return s

    def search(self, query, k=10):
        """Ids best first. Documents with a score of zero matched no
        query term and are not returned."""
        s = self.scores(query)
        order = np.argsort(-s, kind="stable")[:k]
        return [int(i) for i in order if s[i] > 0]


# -------------------------------------------------------------- fusion
def rrf(rankings, k=60, window=100, top=None):
    """Reciprocal rank fusion (Cormack, Clarke and Buettcher, 2009):
    each document scores the sum over lists of 1/(k + rank), rank
    starting at 1, using only the first `window` of each list. Ties
    break by the smaller id so the result is deterministic."""
    score = defaultdict(float)
    for lst in rankings:
        for r, d in enumerate(lst[:window], start=1):
            score[d] += 1.0 / (k + r)
    out = sorted(score, key=lambda d: (-score[d], d))
    return out[:top] if top else out


# ---------------------------------------------------------- structured
def make_claim_lines(notes, seed=260, coded=0.45, wrong=0.07):
    """The structured side of each note: warehouse and a date always,
    and a reason code that handlers filled in for `coded` of the lines
    (a share of `wrong` of those with the wrong code). The rest are
    blank, as they are on a busy desk."""
    rng = random.Random(seed)
    lines = []
    for n in notes:
        code = None
        if rng.random() < coded:
            code = n["topic"]
            if rng.random() < wrong:
                code = rng.choice([t for t in V.TOPIC_KEYS
                                   if t != n["topic"]])
        day = rng.randrange(0, 180)
        po = re.search(r"PO-\d+", n["text"]).group(0)
        lines.append(dict(id=n["id"], wh=n["wh"], reason=code, day=day,
                          po=po))
    return lines


def glossary():
    """What the structured path knows about words: the plain name of
    each reason code and the first other wording the desk has seen."""
    g = {}
    for t, (plain, alts) in V.TOPICS.items():
        g[plain] = t
        g[alts[0]] = t
    return g


def parse_query(q, gloss=None):
    """Warehouse and reason code found in a query by exact lookup."""
    gloss = gloss or glossary()
    low = q.lower()
    wh = next((w for w in WAREHOUSES if w.lower() in low), None)
    reason = next((gloss[p] for p in sorted(gloss, key=len,
                                            reverse=True)
                   if p in low), None)
    return wh, reason


def structured(q, lines, gloss=None):
    """A query on columns, newest first. A purchase-order number in
    the query is an exact key lookup. Otherwise the query must name a
    reason the glossary knows (a warehouse narrows it if named). A
    query that states no filter returns nothing, because a filter that
    cannot be stated is not guessed."""
    m = re.search(r"PO-\d+", q.upper())
    if m:
        hit = [i for i, l in enumerate(lines) if l["po"] == m.group(0)]
    else:
        wh, reason = parse_query(q, gloss)
        if reason is None:
            return []
        hit = [i for i, l in enumerate(lines)
               if l["reason"] == reason and wh in (None, l["wh"])]
    return sorted(hit, key=lambda i: (-lines[i]["day"], i))


# ------------------------------------------------------------- context
def count_tokens(text):
    """A deterministic stand-in for a tokeniser: words and
    punctuation marks. It is not a model's token count."""
    return len(re.findall(r"\w+|[^\w\s]", text))


def signature(text):
    """The note with its reference numbers removed: two notes with
    the same signature say the same thing about the same kind of
    event, which a context should not repeat."""
    t = re.sub(r"PO-\d+", "PO", text)
    t = re.sub(r"door \d+", "door", t)
    return t


def order_passages(ids, how, scores=None, lines=None):
    """Re-order the chosen passages: `rank` keeps retrieval order;
    `ends` puts the best at the start and the second best at the end
    and works inwards, since models use the middle of a long context
    least well (Liu et al., 2023); `date` puts the newest last."""
    if how == "rank":
        return list(ids)
    if how == "ends":
        front, back = [], []
        for j, d in enumerate(ids):
            (front if j % 2 == 0 else back).append(d)
        return front + back[::-1]
    if how == "date":
        return sorted(ids, key=lambda d: (lines[d]["day"], d))
    raise ValueError(how)


def build_context(ranked, notes, budget, order="rank", lines=None,
                  version="", method="", dedupe=True):
    """Walk the ranked ids, skip repeats of the same signature, stop
    when the next passage would pass the token budget. Every passage
    keeps its provenance: note id, rank, text hash, table version and
    the finder that returned it. Returns the ordered passages and a
    manifest of what was left out and why."""
    kept, used, seen, left = [], 0, set(), []
    for r, d in enumerate(ranked, start=1):
        text = notes[d]["text"]
        sig = signature(text)
        cost = count_tokens(text) + 12
        if dedupe and sig in seen:
            left.append((notes[d]["id"], "duplicate"))
            continue
        if used + cost > budget:
            left.append((notes[d]["id"], "budget"))
            break
        seen.add(sig)
        used += cost
        kept.append(dict(idx=d, id=notes[d]["id"], rank=r,
                         hash=V.text_hash(text), table=version,
                         finder=method, tokens=cost, text=text))
    pos = order_passages([p["idx"] for p in kept], order, lines=lines)
    by = {p["idx"]: p for p in kept}
    return [by[i] for i in pos], dict(used=used, budget=budget,
                                      left_out=left)


def render_context(passages):
    """The text the assistant reads: each passage under a numbered
    tag carrying its provenance."""
    rows = []
    for j, p in enumerate(passages, start=1):
        rows.append(f"[{j}] note {p['id']} hash {p['hash']} "
                    f"table {p['table']}\n{p['text']}")
    return "\n".join(rows)


def check_citations(cited, passages):
    """An answer may cite only passages that were in its context.
    Returns the tags that were not."""
    return sorted(c for c in cited if not 1 <= c <= len(passages))


# ------------------------------------------------- the judged slices
def topic_queries():
    """Slice B: 40 questions that name a kind of event and no site,
    one plain and three other wordings for each of the ten topics.
    Relevant = every note of the topic."""
    out = []
    for t in V.TOPIC_KEYS:
        plain, alts = V.TOPICS[t]
        out.append(dict(text=plain, topic=t, kind="plain"))
        out += [dict(text=a, topic=t, kind="alt") for a in alts]
    return out


def id_queries(notes, n=100, seed=262):
    """Slice C: purchase-order numbers pasted into the box. Relevant =
    every note that carries the number (a few numbers repeat)."""
    rng = random.Random(seed)
    idx = sorted(rng.sample(range(len(notes)), n))
    out = []
    for i in idx:
        po = re.search(r"PO-\d+", notes[i]["text"]).group(0)
        rel = {j for j, x in enumerate(notes) if po in x["text"]}
        out.append(dict(text=po, rel=rel, kind="id"))
    return out


def retrieval_gate(base, cand, max_drop=0.02, slices=("A", "B", "C")):
    """A release check for a retrieval change across judged slices:
    no slice may fall by more than max_drop against the current
    system. Returns (passed, reasons)."""
    why = [f"slice {s}: {cand[s]:.3f} < {base[s]:.3f} - {max_drop}"
           for s in slices if cand[s] < base[s] - max_drop]
    return (not why), why
