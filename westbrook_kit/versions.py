"""Chapter 18: versions and provenance for pages, values and answers.

A small provenance store in the shape of W3C PROV: entities (a page
as it arrived, as it was read, as it was scrubbed; a value; an index
chunk; an answer), activities (receive, read, extract, scrub, index,
answer, erase) with the code version and configuration they ran, and
the relations between them (used, generated, derived, specialisation
of a document, invalidation). Entity ids are content addresses, so
the same bytes always get the same id and a changed page gets a new
one. Plain Python, no graph database; every record is invented.
"""
import difflib
import hashlib
import hmac
import json
from collections import defaultdict
from dataclasses import dataclass, field

KEY = b"westbrook-demo-prov-key-not-a-secret"   # invented, in the open


def content_id(text, kind, key=None):
    """Content address of one representation. With a key, an HMAC:
    needed when the content is short enough to guess (a telephone
    number), because a plain hash of it can be reversed."""
    b = f"{kind}\n{text}".encode()
    if key:
        return hmac.new(key, b, hashlib.sha256).hexdigest()[:16]
    return hashlib.sha256(b).hexdigest()[:16]


@dataclass
class Entity:
    eid: str
    kind: str          # arrived | read | scrubbed | value | chunk ...
    doc: str = ""      # the document it is a version or part of
    attrs: dict = field(default_factory=dict)


@dataclass
class Activity:
    aid: str
    name: str
    code: str          # code version, e.g. reader@standin-v1
    config: str = ""   # hash of the configuration it ran with
    at: str = ""       # ISO date


class ProvStore:
    """Entities, activities and the relations between them."""

    def __init__(self):
        self.ent, self.act = {}, {}
        self.gen = {}                      # eid -> aid
        self.used = defaultdict(list)      # aid -> [eid]
        self.src = defaultdict(list)       # eid -> [eid it came from]
        self.out = defaultdict(list)       # eid -> [eid made from it]
        self.inval = {}                    # eid -> aid

    def entity(self, kind, text, doc="", key=None, **attrs):
        eid = f"{kind}:{content_id(text, kind, key)}"
        if eid not in self.ent:
            self.ent[eid] = Entity(eid, kind, doc, attrs)
        return eid

    def activity(self, name, code, config="", at=""):
        aid = f"{name}:{content_id(code + config + at, 'act')}"
        self.act.setdefault(aid, Activity(aid, name, code, config, at))
        return aid

    def record(self, aid, used, made):
        """One run of an activity: what it read and what it wrote."""
        self.used[aid] += [u for u in used if u not in self.used[aid]]
        for m in made:
            self.gen.setdefault(m, aid)
            for u in used:
                if u not in self.src[m]:
                    self.src[m].append(u)
                    self.out[u].append(m)

    def ancestors(self, eid):
        seen, todo = [], [eid]
        while todo:
            for s in self.src[todo.pop()]:
                if s not in seen:
                    seen.append(s)
                    todo.append(s)
        return seen

    def descendants(self, eid):
        seen, todo = [], [eid]
        while todo:
            for d in self.out[todo.pop()]:
                if d not in seen:
                    seen.append(d)
                    todo.append(d)
        return seen

    def explain(self, eid):
        """Which code, with which configuration, made this entity, and
        from what: one line per step, back to what arrived."""
        rows, todo, seen = [], [eid], set()
        while todo:
            e = todo.pop(0)
            if e in seen:
                continue
            seen.add(e)
            a = self.act.get(self.gen.get(e))
            rows.append((e, a.code if a else "(arrived)",
                         a.config if a else "", self.src[e]))
            todo += self.src[e]
        return rows

    def invalidate(self, eids, aid):
        for e in eids:
            self.inval.setdefault(e, aid)

    def live(self, eid):
        return eid not in self.inval

    def by_kind(self, eids):
        out = defaultdict(int)
        for e in eids:
            out[self.ent[e].kind] += 1
        return dict(out)

    def size(self):
        """Records and bytes if written as JSON lines."""
        lines = [json.dumps(e.__dict__) for e in self.ent.values()]
        lines += [json.dumps(a.__dict__) for a in self.act.values()]
        lines += [json.dumps([m, s]) for m, ss in self.src.items()
                  for s in ss]
        return len(lines), sum(len(x) + 1 for x in lines)


def policy_hash(policy):
    """A configuration's identity: the same settings, the same hash,
    whatever order they were written in."""
    return content_id(json.dumps(policy, sort_keys=True), "config")


def word_diff(a, b):
    """Words kept, replaced, removed and added between two versions
    of a page's text."""
    sm = difflib.SequenceMatcher(None, a.split(), b.split(),
                                 autojunk=False)
    c = defaultdict(int)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            c["kept"] += i2 - i1
        elif op == "replace":
            c["replaced"] += max(i2 - i1, j2 - j1)
        elif op == "delete":
            c["removed"] += i2 - i1
        else:
            c["added"] += j2 - j1
    return dict(c)
