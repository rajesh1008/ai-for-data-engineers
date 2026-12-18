"""Chapter 19: service-centre email threads as a channel.

A synthetic month of threads between Westbrook's service centre and
consignee contacts about refused, damaged, short and late deliveries.
Every message has headers (Message-ID, In-Reply-To, References), new
text, the text it quotes and the photographs it carries, and the
fixture knows the true thread, reference and pallet count. The
defects are assumed rates (configs/ch19.yaml): replies from clients
that drop the reply headers, generic subjects, relay duplicates,
mistyped references, forwarded attachments and later corrections.
"""
import datetime as dt
import random
import re
from collections import defaultdict
from dataclasses import dataclass, field

from . import personal as PE
from . import versions as V

START = dt.datetime(2026, 11, 16, 8, 0)       # Monday, local time
AGENTS = PE.STAFF[:6]
CUSTOMERS = PE.PEOPLE[:60]
REASONS = ("refused", "damaged", "short", "late")
GENERIC = ("Delivery problem", "Problem with delivery",
           "Refused pallets", "Damaged delivery")
RATES = dict(threads=240, generic_subject=0.45, drop_headers=0.12,
             quote=0.85, relay_dupe=0.04, typo=0.07, correction=0.30,
             forward=0.15, attach=0.60, names_driver=0.10)
SIZES = ((1, 0.15), (2, 0.30), (3, 0.25), (4, 0.15), (5, 0.10),
         (6, 0.05))
REF = re.compile(r"WB-\d{7}")
COUNT = re.compile(r"\b(\d+) pallets?\b")


def order_refs(n=5000, seed=190):
    """The order table: the references that exist."""
    r, out = random.Random(seed), set()
    while len(out) < n:
        out.add(f"WB-{r.randint(1000000, 9999999)}")
    return sorted(out)


ORDERS = order_refs()


def typo(ref, r):
    d = list(ref[3:])
    i = r.randrange(6)
    if r.random() < 0.5:
        d[i], d[i + 1] = d[i + 1], d[i]
    if d == list(ref[3:]) or r.random() >= 0.5:
        d[i] = str((int(d[i]) + r.randint(1, 9)) % 10)
    return "WB-" + "".join(d)


@dataclass
class Msg:
    mid: str
    thread: int
    sender: str
    when: dt.datetime
    subject: str
    irt: str = ""
    refs: tuple = ()
    new: str = ""
    quoted: str = ""
    attach: tuple = ()
    customer: bool = False

    @property
    def body(self):
        return self.new + ("\n\n" + self.quoted if self.quoted else "")


@dataclass
class Thread:
    tid: int
    customer: object
    ref: str
    reason: str
    pallets: list = field(default_factory=list)   # stated, in order
    msgs: list = field(default_factory=list)
    driver: object = None


def _quote(m):
    head = f"On {m.when:%d %b %Y %H:%M}, {m.sender} wrote:"
    return head + "\n" + "\n".join("> " + x for x in
                                   m.body.splitlines())


def make_threads(seed=191, drivers=()):
    r = random.Random(seed)
    out, inbox, k = [], [], 0
    for t in range(RATES["threads"]):
        c = r.choice(CUSTOMERS)
        ref, reason = r.choice(ORDERS), r.choice(REASONS)
        p0 = r.randint(1, 6)
        th = Thread(t, c, ref, reason, [p0])
        if drivers:
            th.driver = r.choice(drivers)
        subj = r.choice(GENERIC) if r.random() < \
            RATES["generic_subject"] else f"Delivery {ref}"
        when = START + dt.timedelta(minutes=r.randint(0, 25 * 24 * 60))
        n = r.choices([s for s, _ in SIZES], [w for _, w in SIZES])[0]
        typed = typo(ref, r) if r.random() < RATES["typo"] else ref
        photo = (f"img-{t:03d}-0.jpg",) if r.random() < \
            RATES["attach"] else ()
        msgs = []
        for i in range(n):
            cust = i % 2 == 0
            agent = "" if cust else r.choice(AGENTS).split()[0].lower()
            sender = c.email if cust else f"{agent}@westbrook.example"
            mid = f"<{t}.{i}.{V.content_id(f'{t}/{i}', 'mid')[:8]}" \
                  f"@{'mail.example' if cust else 'westbrook.example'}>"
            if i == 0:
                new = (f"Hello, our delivery {typed} today: "
                       f"{p0} pallets {reason}."
                       + (" Photo attached." if photo else ""))
                att = photo
            elif cust:
                att = ()
                if r.random() < RATES["correction"]:
                    p1 = r.choice([p for p in range(1, 8)
                                   if p != th.pallets[-1]])
                    th.pallets.append(p1)
                    new = (f"Correction: it was {p1} pallets, not "
                           f"{th.pallets[-2]}. Sorry for the "
                           "confusion.")
                else:
                    new = "Any update on this please?"
                if photo and r.random() < RATES["forward"]:
                    att = photo
                    new += " Sending the photo again."
            else:
                att = ()
                new = (f"Thank you. We have logged {ref} with "
                       f"{th.pallets[-1]} pallets {reason}.")
                if th.driver and r.random() < RATES["names_driver"] * 3:
                    new += f" Driver {th.driver.name} has confirmed."
            prev = msgs[-1] if msgs else None
            irt, refs, quoted = "", (), ""
            if prev:
                irt, refs = prev.mid, prev.refs + (prev.mid,)
                if cust and r.random() < RATES["drop_headers"]:
                    irt, refs = "", ()
                if r.random() < RATES["quote"]:
                    quoted = _quote(prev)
            when = when + dt.timedelta(minutes=r.randint(20, 1440))
            m = Msg(mid, t, sender, when,
                    subj if i == 0 else "Re: " + subj, irt, refs,
                    new, quoted, att, cust)
            msgs.append(m)
            inbox.append(m)
            if r.random() < RATES["relay_dupe"]:
                inbox.append(m)        # the same message, twice
        th.msgs = msgs
        out.append(th)
    inbox.sort(key=lambda m: m.when)
    return out, inbox


def dedupe(inbox):
    """One copy per Message-ID: a message identifier names exactly one
    version of a message (RFC 5322)."""
    seen, out = set(), []
    for m in inbox:
        if m.mid not in seen:
            seen.add(m.mid)
            out.append(m)
    return out


def base_subject(s):
    return re.sub(r"^((re|fwd?):\s*)+", "", s, flags=re.I).strip()


def thread_by(msgs, use_headers=True, use_subject=False, key=False):
    """Group messages into threads. Headers link a reply to its
    parent; subjects merge what is left; with key=True a subject merge
    also needs the same order reference in the text."""
    parent = {m.mid: m.mid for m in msgs}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(a, b):
        parent[root(a)] = root(b)
    if use_headers:
        for m in msgs:
            p = (m.refs[-1] if m.refs else m.irt)
            if p in parent:
                join(m.mid, p)
    if use_subject:
        first = {}
        for m in sorted(msgs, key=lambda m: m.when):
            s = base_subject(m.subject)
            if key:
                refs = REF.findall(m.body)
                s = (s, refs[0] if refs else "")
            if s in first:
                if root(m.mid) == m.mid or not use_headers:
                    join(m.mid, first[s])
            else:
                first[s] = m.mid
    groups = defaultdict(set)
    for m in msgs:
        groups[root(m.mid)].add(m.mid)
    return list(groups.values())


def score(groups, threads):
    truth = {frozenset(m.mid for m in t.msgs) for t in threads}
    got = {frozenset(g) for g in groups}
    exact = len(truth & got)
    merged = sum(1 for g in got
                 if sum(1 for t in truth if t & g) > 1)
    split = sum(1 for t in truth
                if sum(1 for g in got if t & g) > 1)
    return exact, merged, split


def strip_quotes(body):
    """The text a message added: drop quoted lines and the line that
    introduces them, as a quotation parser does."""
    keep = []
    for line in body.splitlines():
        if line.startswith(">") or re.match(r"^On .* wrote:$", line):
            continue
        keep.append(line)
    return "\n".join(keep).strip()


def words(s):
    return len(s.split())


def count_first(th):
    m = COUNT.search(th.msgs[0].body)
    return int(m.group(1)) if m else None


def count_last_in_body(th):
    """The stand-in reader of Chapter 4: the last figure in the latest
    message, quotes and all."""
    xs = COUNT.findall(th.msgs[-1].body)
    return int(xs[-1]) if xs else count_first(th)


def count_latest_customer(th):
    """The latest figure the customer wrote, in new text only."""
    for m in reversed(th.msgs):
        if m.customer:
            xs = COUNT.findall(strip_quotes(m.body))
            if xs:
                return int(xs[-1])
    return None


def thread_versions(th):
    """A thread changes with every message; each prefix is a version,
    named by its content."""
    out, text = [], ""
    for m in th.msgs:
        text += m.mid + "\n" + m.new + "\n"
        out.append(V.content_id(text, "thread"))
    return out
