"""Chapter 25: embeddings and vector search from first principles.

Everything is synthetic and deterministic. The "embedding models" are
stand-ins: hashed character n-grams (v1), and the same plus a concept
vocabulary (v2, a stand-in for what a trained model learns). No model
is called. Search is real: exact cosine, an inverted-file index (IVF),
a navigable small-world graph (HNSW) and product quantisation (PQ),
each in plain Python and NumPy, with recall measured against the exact
answer. Seeds 250 and up.
"""
import hashlib
import heapq
import math
import random
import re
from functools import lru_cache

import numpy as np

from .fixtures import CARRIERS, WAREHOUSES

# ---------------------------------------------------------------- corpus
TOPICS = {
    "damage": ("damaged pallet", ["crushed cartons", "smashed corner",
               "torn wrap and dented cases"]),
    "short": ("short shipment", ["missing cartons",
              "count came up under", "fewer pallets than booked"]),
    "late": ("late delivery", ["arrived after the window",
             "missed the appointment slot", "truck turned up behind"]),
    "temperature": ("temperature excursion", ["reefer ran warm",
                    "probe read above range", "chilled load too warm"]),
    "customs": ("customs hold", ["border inspection delay",
                "entry flagged by the broker", "held at the port"]),
    "address": ("wrong address", ["delivered to the neighbouring unit",
                "consignee location mismatch", "driver went to old site"]),
    "refused": ("refused delivery", ["consignee turned the load away",
                "receiver would not sign", "rejected at the dock door"]),
    "detention": ("detention charge", ["driver waited hours to unload",
                  "extra waiting time billed", "truck stood at the door"]),
    "paperwork": ("missing paperwork", ["no signed receipt",
                  "bill of lading not in the pack",
                  "proof of delivery never came back"]),
    "overweight": ("overweight load", ["axle limit exceeded",
                   "scale ticket over the legal maximum",
                   "gross weight too high"]),
}
TOPIC_KEYS = list(TOPICS)
FILLERS = ["driver notified the desk", "photos attached",
           "carrier informed", "customer service called",
           "seal number checked", "dock supervisor signed off",
           "load re-checked", "follow-up booked"]
PRODUCTS = ["roof tiles", "paint tins", "frozen peas", "pharma totes",
            "hand tools", "garden chairs", "bottled water",
            "sofa frames", "breakfast cereal", "batteries", "tyres",
            "office desks", "yoghurt", "cable drums", "mattresses",
            "detergent"]
PER_CELL = 60


def make_notes(seed=250, per_cell=PER_CELL):
    """Exception notes: one short note per row. Each cell (topic x
    warehouse) has per_cell notes; half use the plain phrase, half one
    of three other wordings of the same event."""
    rng = random.Random(seed)
    notes = []
    for t in TOPIC_KEYS:
        plain, alts = TOPICS[t]
        for w in WAREHOUSES:
            for _ in range(per_cell):
                kind = "plain" if rng.random() < 0.5 else "alt"
                phrase = plain if kind == "plain" else rng.choice(alts)
                text = (f"{w}, {rng.choice(CARRIERS)}, "
                        f"PO-{rng.randrange(10000, 99999)}: "
                        f"{phrase} on {rng.choice(PRODUCTS)}, "
                        f"door {rng.randrange(1, 25)}; "
                        f"{rng.choice(FILLERS)}.")
                notes.append(dict(id=f"N{len(notes) + 1:04d}", topic=t,
                                  wh=w, kind=kind, text=text))
    rng.shuffle(notes)
    for i, n in enumerate(notes):
        n["id"] = f"N{i + 1:04d}"
    return notes


def make_queries():
    """100 judged queries: for each cell a plain-phrased query and one
    written in an alternative wording. Relevant = the cell's notes."""
    qs = []
    for ti, t in enumerate(TOPIC_KEYS):
        plain, alts = TOPICS[t]
        for wi, w in enumerate(WAREHOUSES):
            qs.append(dict(text=f"{plain} at {w}", topic=t, wh=w,
                           kind="plain"))
            qs.append(dict(text=f"{alts[(ti + wi) % 3]} at {w}",
                           topic=t, wh=w, kind="alt"))
    return qs


def make_reports(n=600, seed=251):
    """Long exception reports: four sentences, four distinct topics,
    one warehouse and date. Used for chunking."""
    rng = random.Random(seed)
    reps = []
    for i in range(n):
        wh = rng.choice(WAREHOUSES)
        sents = []
        for t in rng.sample(TOPIC_KEYS, 4):
            plain, alts = TOPICS[t]
            phrase = plain if rng.random() < 0.5 else rng.choice(alts)
            sents.append(dict(topic=t, text=(
                f"{phrase.capitalize()} on trailer "
                f"T{rng.randrange(1000, 9999)}, "
                f"{rng.choice(FILLERS)}.")))
        reps.append(dict(id=f"RPT-{i + 1:04d}", wh=wh,
                         date=f"2027-07-{rng.randrange(1, 29):02d}",
                         sents=sents))
    return reps


def chunk_report(rep, grain):
    """Chunks of one report. Every chunk carries the report header
    (warehouse and date), as Chapter 18's provenance advises."""
    head = f"{rep['wh']} {rep['date']}: "
    s = rep["sents"]
    if grain == "report":
        groups = [s]
    elif grain == "pair":
        groups = [s[0:2], s[2:4]]
    elif grain == "sentence":
        groups = [[x] for x in s]
    else:
        raise ValueError(grain)
    return [dict(id=f"{rep['id']}#{k}", src=rep["id"], grain=grain,
                 topics=[x["topic"] for x in g],
                 text=head + " ".join(x["text"] for x in g))
            for k, g in enumerate(groups)]


# ------------------------------------------------------- embedding models
def _concepts():
    """Words that occur in exactly one topic's phrases map to that
    topic's concept token: a stand-in for learned meaning."""
    seen = {}
    for t in TOPIC_KEYS:
        plain, alts = TOPICS[t]
        for ph in [plain] + alts:
            for w in re.findall(r"[a-z]+", ph):
                seen.setdefault(w, set()).add(t)
    return {w: next(iter(ts)) for w, ts in seen.items() if len(ts) == 1
            and len(w) > 3}


CONCEPTS = _concepts()
MODELS = {
    "ngram-v1": dict(dim=256, ns=(3, 4), salt="a", concepts=False),
    "ngram-v2": dict(dim=384, ns=(3, 4, 5), salt="a", concepts=True),
    "ngram-v1b": dict(dim=256, ns=(3, 4), salt="b", concepts=False),
    "ngram-v1-d32": dict(dim=32, ns=(3, 4), salt="a", concepts=False),
}


def _bucket(token, dim, salt):
    d = hashlib.blake2b(f"{salt}|{token}".encode(),
                        digest_size=8).digest()
    return int.from_bytes(d[:4], "big") % dim, 1.0 if d[4] & 1 else -1.0


@lru_cache(maxsize=None)
def embed_one(text, model="ngram-v1", dim=None):
    """One text to a unit vector: hash every character n-gram of every
    word (padded with spaces) into one of `dim` signed buckets, add
    concept tokens for v2, scale to length 1."""
    spec = MODELS[model]
    dim = dim or spec["dim"]
    v = np.zeros(dim)
    words = re.findall(r"[a-z0-9-]+", text.lower())
    for w in words:
        p = f" {w} "
        for n in spec["ns"]:
            for i in range(len(p) - n + 1):
                b, s = _bucket(p[i:i + n], dim, spec["salt"])
                v[b] += s
        if spec["concepts"] and w in CONCEPTS:
            b, s = _bucket("concept:" + CONCEPTS[w], dim, spec["salt"])
            v[b] += 2 * s
    norm = float(np.linalg.norm(v))
    return v / norm if norm else v


def embed(texts, model="ngram-v1"):
    return np.array([embed_one(t, model) for t in texts])


# ------------------------------------------------------------ exact search
def exact(Q, X, k=10):
    """Brute force: cosine = dot product of unit vectors, all n
    candidates for every query. Returns ids (best first) and the
    distance computations per query."""
    S = Q @ X.T
    ids = np.argsort(-S, axis=1, kind="stable")[:, :k]
    return ids, X.shape[0]


def recall_at_k(found, truth):
    """Share of the exact top-k that an approximate search returned."""
    return float(np.mean([len(set(f) & set(t)) / len(t)
                          for f, t in zip(found, truth)]))


def similar_queries(n_notes, n=200, seed=256):
    """Query-by-example: indices of notes used as queries for 'find
    the notes most like this one' (the note itself is dropped)."""
    return sorted(random.Random(seed).sample(range(n_notes), n))


def drop_self(rows, idx):
    return [[j for j in row if j != i][:len(row) - 1]
            for row, i in zip(rows, idx)]


def precision_at_k(ids, queries, labels, k=10):
    """Share of the top k whose label equals the query's judged cell."""
    hit = [np.mean([labels[j] == (q["topic"], q["wh"])
                    for j in row[:k]])
           for row, q in zip(ids, queries)]
    return float(np.mean(hit))


def r_precision(ids_full, queries, labels):
    """Precision at R, R = the number of relevant notes in the cell."""
    out = []
    for row, q in zip(ids_full, queries):
        cell = (q["topic"], q["wh"])
        r = sum(1 for lab in labels if lab == cell)
        out.append(np.mean([labels[j] == cell for j in row[:r]]))
    return float(np.mean(out))


# --------------------------------------------------------------- IVF index
def kmeans(X, k, seed, iters=8):
    """Spherical k-means (unit centroids), a fixed number of passes."""
    rng = random.Random(seed)
    C = X[rng.sample(range(len(X)), k)].copy()
    for _ in range(iters):
        a = np.argmax(X @ C.T, axis=1)
        for j in range(k):
            m = X[a == j]
            if len(m):
                c = m.sum(axis=0)
                C[j] = c / np.linalg.norm(c)
    return C, np.argmax(X @ C.T, axis=1)


class IVF:
    """Inverted-file index: k-means centroids; each vector is filed
    under its nearest centroid. A query scans only the `nprobe` lists
    whose centroids are closest."""

    def __init__(self, X, nlist=64, seed=253):
        self.X, self.nlist = X, nlist
        self.C, a = kmeans(X, nlist, seed)
        self.lists = [np.where(a == j)[0] for j in range(nlist)]

    def search(self, q, k=10, nprobe=1):
        order = np.argsort(-(self.C @ q), kind="stable")[:nprobe]
        cand = np.concatenate([self.lists[j] for j in order])
        s = self.X[cand] @ q
        top = np.argsort(-s, kind="stable")[:k]
        return cand[top], self.nlist + len(cand)

    def search_all(self, Q, k=10, nprobe=1):
        res = [self.search(q, k, nprobe) for q in Q]
        ids = [r[0] for r in res]
        return ids, float(np.mean([r[1] for r in res]))


# -------------------------------------------------------------- HNSW graph
class HNSW:
    """A compact hierarchical navigable small-world graph after
    Malkov and Yashunin (R623): each vector gets a random top layer
    (exponentially fewer in higher layers); insertion searches down
    from the entry point and links the vector to its M nearest found
    at each layer; a query descends greedily and runs a best-first
    search of width `ef` on layer 0. The neighbour choice is the
    simple closest-M rule, not the paper's heuristic."""

    def __init__(self, X, M=12, ef_construction=60, seed=252):
        self.X, self.M, self.efc = X, M, ef_construction
        self.links, self.entry, self.top, self.ndist = [], -1, -1, 0
        rng = random.Random(seed)
        mL = 1.0 / math.log(M)
        for i in range(len(X)):
            self._insert(i, int(-math.log(1.0 - rng.random()) * mL))
        self.build_dist = self.ndist

    def _d(self, q, ids):
        self.ndist += len(ids)
        return 1.0 - self.X[ids] @ q

    def _layer(self, q, entries, ef, layer):
        seen = set(entries)
        d0 = self._d(q, list(entries))
        cand = list(zip(d0, entries))
        heapq.heapify(cand)
        best = [(-d, e) for d, e in cand]
        heapq.heapify(best)
        while cand:
            d, c = heapq.heappop(cand)
            if len(best) >= ef and d > -best[0][0]:
                break
            nb = [e for e in self.links[c][layer] if e not in seen]
            if not nb:
                continue
            seen.update(nb)
            for dd, e in zip(self._d(q, nb), nb):
                if len(best) < ef or dd < -best[0][0]:
                    heapq.heappush(cand, (dd, e))
                    heapq.heappush(best, (-dd, e))
                    if len(best) > ef:
                        heapq.heappop(best)
        return sorted((-d, e) for d, e in best)

    def _insert(self, i, lvl):
        self.links.append([[] for _ in range(lvl + 1)])
        if self.entry < 0:
            self.entry, self.top = i, lvl
            return
        q, ep = self.X[i], [self.entry]
        for layer in range(self.top, lvl, -1):
            ep = [self._layer(q, ep, 1, layer)[0][1]]
        for layer in range(min(lvl, self.top), -1, -1):
            found = self._layer(q, ep, self.efc, layer)
            cap = 2 * self.M if layer == 0 else self.M
            chosen = [e for _, e in found[:self.M]]
            self.links[i][layer] = chosen
            for j in chosen:
                lk = self.links[j][layer]
                lk.append(i)
                if len(lk) > cap:
                    keep = np.argsort(self._d(self.X[j], lk),
                                      kind="stable")[:cap]
                    self.links[j][layer] = [lk[t] for t in keep]
            ep = [e for _, e in found]
        if lvl > self.top:
            self.entry, self.top = i, lvl

    def search(self, q, k=10, ef=40):
        before = self.ndist
        ep = [self.entry]
        for layer in range(self.top, 0, -1):
            ep = [self._layer(q, ep, 1, layer)[0][1]]
        found = self._layer(q, ep, max(ef, k), 0)[:k]
        return [e for _, e in found], self.ndist - before

    def search_all(self, Q, k=10, ef=40):
        res = [self.search(q, k, ef) for q in Q]
        return [r[0] for r in res], float(np.mean([r[1] for r in res]))


# ------------------------------------------------- product quantisation
class PQ:
    """Product quantisation after Jegou, Douze and Schmid (R624): cut
    each vector into m pieces, learn 256 centroids per piece, store
    one byte per piece. A query keeps full precision (asymmetric
    distance): one table of piece-to-centroid dot products, then each
    stored vector costs m table look-ups."""

    def __init__(self, X, m=16, seed=254):
        self.m, self.d = m, X.shape[1] // m
        self.books, codes = [], []
        for p in range(m):
            sub = X[:, p * self.d:(p + 1) * self.d]
            C, a = self._km(sub, 256, seed + p)
            self.books.append(C)
            codes.append(a)
        self.codes = np.array(codes, dtype=np.uint8).T

    @staticmethod
    def _km(S, k, seed, iters=8):
        rng = random.Random(seed)
        C = S[rng.sample(range(len(S)), k)].copy()
        for _ in range(iters):
            a = PQ._near(S, C)
            for j in range(k):
                mem = S[a == j]
                if len(mem):
                    C[j] = mem.mean(axis=0)
        return C, PQ._near(S, C)

    @staticmethod
    def _near(S, C):
        return np.argmin((C ** 2).sum(1)[None] - 2 * S @ C.T, axis=1)

    def scores(self, q):
        s = np.zeros(len(self.codes))
        for p in range(self.m):
            tab = self.books[p] @ q[p * self.d:(p + 1) * self.d]
            s += tab[self.codes[:, p]]
        return s

    def search(self, q, k=10, rerank=0, X=None):
        s = self.scores(q)
        if rerank:
            cand = np.argsort(-s, kind="stable")[:rerank]
            top = np.argsort(-(X[cand] @ q), kind="stable")[:k]
            return cand[top]
        return np.argsort(-s, kind="stable")[:k]

    @property
    def bytes_per_vector(self):
        return self.m


# ------------------------------------------------------ concentration
def concentration(dims=(2, 8, 32, 128, 512), n=1000, nq=50, seed=255):
    """Nearest-to-farthest distance ratio of random Gaussian points, as
    in Beyer et al. (R631): it climbs towards 1 as dimension grows."""
    rs = np.random.RandomState(seed)
    out = []
    for d in dims:
        X = rs.randn(n, d)
        r = []
        for _ in range(nq):
            dist = np.linalg.norm(X - rs.randn(d), axis=1)
            r.append(dist.min() / dist.max())
        out.append((d, float(np.mean(r))))
    return out


# -------------------------------------------- versioned vector table
def text_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def plan_refresh(rows, chunks):
    """Which chunk ids must be embedded (new, or the text hash
    changed) and which stored rows must go (no longer in the source).
    Everything else is reused as it is."""
    embed = [c for c, (_, text) in chunks.items()
             if c not in rows or rows[c]["hash"] != text_hash(text)]
    delete = [c for c in rows if c not in chunks]
    return embed, delete


def table_version(model, chunker, rows):
    """A version for the whole table: a hash over the model id, the
    chunker id and every row's key and text hash."""
    h = hashlib.sha256(f"{model}|{chunker}".encode())
    for cid in sorted(rows):
        h.update(f"{cid}|{rows[cid]['hash']}".encode())
    return h.hexdigest()[:12]


class VectorTable:
    """A table of vectors treated like any derived table: one row per
    chunk, keyed by chunk id, with the source id, a hash of the exact
    text embedded, the model id and the chunker id. `refresh` embeds
    only rows whose text hash changed; a model or chunker change
    re-embeds everything. `version` is a hash over the rows, so any
    index built from the table can say which table version it came
    from."""

    def __init__(self, model, chunker):
        self.model, self.chunker, self.rows = model, chunker, {}

    def refresh(self, chunks):
        """chunks: {chunk_id: (source_id, text)}. Returns counts."""
        embed, delete = plan_refresh(self.rows, chunks)
        for cid in delete:
            del self.rows[cid]
        for cid in embed:
            src, text = chunks[cid]
            self.rows[cid] = dict(src=src, hash=text_hash(text),
                                  vec=embed_one(text, self.model))
        return dict(embedded=len(embed),
                    reused=len(chunks) - len(embed),
                    deleted=len(delete))

    def version(self):
        return table_version(self.model, self.chunker, self.rows)

    def ids(self):
        return sorted(self.rows)

    def matrix(self):
        return np.array([self.rows[c]["vec"] for c in self.ids()])

    def lineage(self, src):
        return [c for c in self.ids() if self.rows[c]["src"] == src]

    def erase(self, src):
        gone = self.lineage(src)
        for c in gone:
            del self.rows[c]
        return gone


class IndexBuild:
    """An index as a derived table: it records the table version it
    was built from, its kind and parameters, and the chunk ids it
    holds. It is stale when the table has moved on."""

    def __init__(self, table, kind="hnsw", **params):
        self.kind, self.params = kind, params
        self.table_version = table.version()
        self.ids = table.ids()
        X = table.matrix()
        self.index = (HNSW(X, **params) if kind == "hnsw"
                      else IVF(X, **params))
        self.id = text_hash(f"{kind}|{params}|{self.table_version}")

    def stale(self, table):
        return table.version() != self.table_version


# ----------------------------------------------------- the retrieval gate
def gate(base, cand, floor_recall=0.95, max_drop=0.02):
    """A release check for a new embedding configuration: the judged
    precision@10 must not fall by more than max_drop against the
    current one, and the approximate index must keep recall@10 at or
    above the floor. Returns (passed, reasons)."""
    why = []
    if cand["p10"] < base["p10"] - max_drop:
        why.append(f"precision@10 {cand['p10']:.3f} < "
                   f"{base['p10']:.3f} - {max_drop}")
    if cand["recall"] < floor_recall:
        why.append(f"index recall@10 {cand['recall']:.3f} < "
                   f"{floor_recall}")
    return (not why), why
