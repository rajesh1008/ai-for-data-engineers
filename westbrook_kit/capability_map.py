"""The capability map and the task-to-method baseline from Chapter 1.

Every task the data engineering function performs is placed in one of four
method classes before anyone proposes a model for it:

  D  deterministic code is sufficient (SQL, rules, schema checks)
  M  a model proposes, deterministic code validates, a person handles exceptions
  H  a named person decides; tools may prepare evidence
  N  never-list: no model output may trigger it, whatever the score

The baseline is the deterministic accuracy you can already get on the kit's
fixtures. A model has to beat the baseline on the same records to earn its place.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

TASKS = [
    # (task, boundary side, method class, why)
    ("Load WMS shipment status nightly", "AI-assisted engineering", "D", "a SQL extract with row-count and content checks"),
    ("Explain an undocumented 1990s ETL job", "AI-assisted engineering", "M", "a model drafts, the job's owner confirms against outputs"),
    ("Translate an ETL job to lakehouse SQL", "AI-assisted engineering", "M", "translated job is not signed until equivalence with stated coverage"),
    ("Sign off a migrated job", "AI-assisted engineering", "H", "a named engineer signs, with coverage stated"),
    ("Classify an inbound document", "Data systems for AI", "M", "rules first; a model for the residue"),
    ("Extract fields from a bill of lading", "Data systems for AI", "M", "extracted field becomes validated only against the TMS or a person"),
    ("Scrub personal data before indexing", "Data systems for AI", "M", "precision and recall measured on an audited sample"),
    ("Check freshness before serving a figure", "Data systems for AI", "D", "a deterministic check; no model judgement involved"),
    ("Answer a business question in English", "Data systems for AI", "M", "through the semantic layer, with declines"),
    ("Serve an on-time figure to a customer", "Data systems for AI", "H", "served only after freshness passes; exceptions to a person"),
    ("Grant an analyst access to a customer's rates", "Both", "N", "entitlement change is never actioned by a model"),
    ("Delete source documents", "Both", "N", "irreversible; named authority only"),
]

_RULES = [
    (re.compile(r"^BILL OF LADING", re.M), "bill_of_lading"),
    (re.compile(r"^RATE CONFIRMATION", re.M), "rate_confirmation"),
    (re.compile(r"^From: .+@", re.M), "email"),
]


def rule_classifier(text: str) -> str | None:
    for pattern, label in _RULES:
        if pattern.search(text):
            return label
    return None  # the residue a model or a person would handle


@dataclass
class Baseline:
    task: str
    records: int
    resolved: int
    correct: int

    @property
    def coverage(self) -> float:
        return self.resolved / self.records

    @property
    def accuracy_on_resolved(self) -> float:
        return self.correct / self.resolved if self.resolved else 0.0


def classification_baseline(docs) -> Baseline:
    resolved = correct = 0
    for d in docs:
        pred = rule_classifier(d.text)
        if pred is not None:
            resolved += 1
            correct += pred == d.doc_type
    return Baseline("Classify an inbound document", len(docs), resolved, correct)


def method_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for _, _, cls, _ in TASKS:
        counts[cls] = counts.get(cls, 0) + 1
    return counts
