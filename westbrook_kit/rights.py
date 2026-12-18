"""Chapter 17: data rights as engineering: deadlines, retention,
erasure across stores, tokens for join keys, and linkage.

The law is not in this file. The periods are configuration, the
Westbrook retention numbers are assumed, and the deadlines follow the
statutes as Chapter 17 quotes them (one month and two more under
GDPR Article 12(3); 45 days and 45 more under California Civil Code
1798.130). The code is a model of the work, not of a legal duty.
"""
import calendar
import datetime as dt
import hashlib
import hmac
import re
from collections import Counter, defaultdict

from . import personal as PE

KEY = b"westbrook-demo-key-not-a-secret"      # invented, in the open


def add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def due_date(received, regime, extended=False):
    """Last day to respond to a request received on `received`."""
    if regime == "gdpr":
        return add_months(received, 3 if extended else 1)
    if regime == "ccpa":
        return received + dt.timedelta(days=90 if extended else 45)
    raise ValueError(regime)


RETENTION = {              # assumed periods in days, for the model
    "pod_image": 365,      # nine-month claim window plus three months
    "licence_copy": 30,    # checked at the dock, then not needed
    "extracted_values": 730,
    "review_queue": 90,
    "logs": 30,
    "backup": 35,
}


def sweep(records, today):
    """Records past their purpose's period: (id, kind, age_days)."""
    out = []
    for rid, kind, made in records:
        age = (today - made).days
        if age > RETENTION[kind]:
            out.append((rid, kind, age))
    return out


def normal_phone(s):
    t = {"O": "0", "o": "0", "l": "1", "I": "1", "B": "8", "S": "5",
         "G": "6"}
    d = "".join(t.get(c, c) for c in s if c.isalnum())
    return d[-10:] if len(d) >= 10 else d


def token(value, key=KEY):
    """Keyed token of a normalised value: the same input gives the
    same token (so it can join) and without the key it cannot be
    recomputed."""
    return hmac.new(key, normal_phone(value).encode(),
                    hashlib.sha256).hexdigest()[:16]


def plain_hash(value):
    return hashlib.sha256(normal_phone(value).encode()).hexdigest()[:16]


def phone_space():
    """All numbers an attacker needs to try when the exchange is
    known: 3 area codes with 555 and any four digits."""
    return [f"{a}555{n:04d}" for a in PE.AREA for n in range(10000)]


def reverse_hashes(hashes, fn=plain_hash):
    table = {fn(c): c for c in phone_space()}
    return {h: table[h] for h in hashes if h in table}


def unique_share(rows, keys):
    """Share of rows whose combination of `keys` occurs once, and the
    smallest group (k of k-anonymity)."""
    c = Counter(tuple(r[k] for k in keys) for r in rows)
    uniq = sum(1 for r in rows if c[tuple(r[k] for k in keys)] == 1)
    return uniq / len(rows), min(c.values())


def generalise(row):
    """Week for date, a band of five for pieces, three digits of zip."""
    d = row["date"]
    n = int(re.sub(r"\D", "", row["pieces"]) or 0)
    return dict(row, date=f"2026-W{d.isocalendar()[1]}",
                pieces=f"{(n - 1) // 5 * 5 + 1}-{(n - 1) // 5 * 5 + 5}",
                zip=row["zip"][:3] if row["zip"] else "")


def suppress_small(rows, keys, k):
    c = Counter(tuple(r[k2] for k2 in keys) for r in rows)
    return [r for r in rows if c[tuple(r[k2] for k2 in keys)] >= k]


_CONF = str.maketrans("OoIlBSG", "0011856")


def _digits_only(text):
    return re.sub(r"[^0-9]", "", re.sub(r"[^A-Za-z0-9]", "", text)
                  .translate(_CONF))


class Stores:
    """Live stores, a derived index and dated backups, each holding
    the text of the documents as stored (OCR text, with its errors).
    Erasure is a procedure over all of them."""

    def __init__(self, texts, today):
        self.today = today
        self.live = {s: dict(texts) for s in
                     ("pages", "ocr_cache", "extracted",
                      "review_queue")}
        self.index = {d: {"text": t, "deleted": False}
                      for d, t in texts.items()}
        self.backups = {today - dt.timedelta(days=b): dict(texts)
                        for b in (0, 14, 28)}
        self.suppress = set()

    @staticmethod
    def has(person, text, fuzzy=True):
        if person.email in text or person.name in text or \
                person.phone in text or person.licence in text:
            return True
        return fuzzy and normal_phone(person.phone) in \
            _digits_only(text)

    def hits(self, person, fuzzy=True):
        out = [(s, k) for s, d in self.live.items()
               for k, t in d.items() if self.has(person, t, fuzzy)]
        return out + [("index", k) for k, v in self.index.items()
                      if v["text"] and self.has(person, v["text"],
                                                fuzzy)]

    def erase(self, person, fuzzy=True, hard_index=True):
        found = self.hits(person, fuzzy)
        for s, k in found:
            if s == "index":
                if hard_index:
                    self.index[k]["text"] = ""
                self.index[k]["deleted"] = True      # soft: text stays
            else:
                del self.live[s][k]
        self.suppress.add(token(person.phone))
        return len(found), max(self.backups) + dt.timedelta(
            days=RETENTION["backup"])

    def backup_hits(self, person):
        return {d: sum(1 for t in v.values() if self.has(person, t))
                for d, v in sorted(self.backups.items())}

    def reingest(self, person, doc_id, text):
        """A resent copy of a document arrives after the erasure."""
        if token(person.phone) in self.suppress and \
                self.has(person, text):
            return False
        self.live["pages"][doc_id] = text
        return True
