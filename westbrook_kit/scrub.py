"""Two scrubbers and the measurement that tells them apart (previewed in Chapter 1, taught in Chapter 17)."""
from __future__ import annotations

import re
from dataclasses import dataclass

PHONE_ANY = re.compile(r"\(?\b\d{3}\)?[ -]\d{3}-\d{4}\b")
# context-aware: a phone-shaped string is personal data only when it is not labelled as a reference
REF_CONTEXT = re.compile(r"(Customer reference:|PO)\s*$", re.I)


def naive_scrub(text: str) -> tuple[str, list[str]]:
    removed = PHONE_ANY.findall(text)
    return PHONE_ANY.sub("[PHONE]", text), removed


def context_scrub(text: str) -> tuple[str, list[str]]:
    removed, out, last = [], [], 0
    for m in PHONE_ANY.finditer(text):
        prefix = text[max(0, m.start() - 24):m.start()]
        if REF_CONTEXT.search(prefix):
            continue  # a reference number that happens to look like a phone number
        removed.append(m.group(0))
        out.append(text[last:m.start()] + "[PHONE]")
        last = m.end()
    out.append(text[last:])
    return "".join(out), removed


@dataclass
class ScrubScore:
    name: str
    true_pos: int
    false_pos: int
    false_neg: int
    references_destroyed: int
    docs: int

    @property
    def precision(self) -> float:
        return self.true_pos / (self.true_pos + self.false_pos) if self.true_pos + self.false_pos else 1.0

    @property
    def recall(self) -> float:
        return self.true_pos / (self.true_pos + self.false_neg) if self.true_pos + self.false_neg else 1.0


def score(name, scrubber, docs) -> ScrubScore:
    tp = fp = fn = destroyed = 0
    for d in docs:
        _, removed = scrubber(d.text)
        pii = set(d.labels["pii_spans"]); refs = set(d.labels["reference_spans"])
        for span in removed:
            if span in pii:
                tp += 1
            else:
                fp += 1
                if span in refs:
                    destroyed += 1
        fn += len(pii - set(removed))
    return ScrubScore(name, tp, fp, fn, destroyed, len(docs))
