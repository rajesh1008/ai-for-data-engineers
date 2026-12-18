"""Chapter 44 exercises, worked. 44.1 Saltmarsh Freight's mailbox
assistant under the Rule of Two; 44.2 Harrow & Pike's supplier reviews,
one context against one call per review; 44.3 how often to look at
notes written from outside text; 44.4 what a delegation to a carrier's
agent may carry, and what its reply may decide.

Run: python -m westbrook_kit.ch44_exercises
Nothing is called. Every count, share, minute and label is assumed;
see configs/ch44.yaml.
"""

import datetime as dt

from . import agenteval35 as G
from . import incident43 as I
from . import security44 as X


def head(n, t):
    print(f"\n======== Exercise 44.{n}: {t}")


# ------------------------------------------------- 44.1 Saltmarsh
SM_QUESTIONS = 12  # a day (Chapter 43)
SM_UNKNOWN = 0.25  # share from senders not on the customer list
SM_SEND_MIN = 3  # minutes for the analyst to check and send a reply
SM_ANSWER_MIN = 6  # minutes to answer by hand (Chapter 43)


def saltmarsh():
    q = SM_QUESTIONS
    unknown = round(q * SM_UNKNOWN)
    rows = [
        ("ABC: reads mail, file, replies alone", "refused", None, None),
        (
            "AB: drafts; the analyst sends",
            "allowed",
            q,
            q * SM_SEND_MIN,
        ),
        (
            "BC: known senders only; rest by hand",
            "allowed",
            unknown,
            unknown * SM_ANSWER_MIN,
        ),
        ("AC: no shipment file", "useless", q, q * SM_ANSWER_MIN),
    ]
    return rows, unknown


def ex1():
    head(1, "Saltmarsh Freight's mailbox and the Rule of Two")
    rows, unknown = saltmarsh()
    print(
        "configuration                          rule     by hand  min"
    )
    for name, rule, n, m in rows:
        n_s = "-" if n is None else str(n)
        m_s = "-" if m is None else str(m)
        print(f"{name:<38} {rule:<8} {n_s:>7} {m_s:>4}")
    print(
        f"BC still reads a known customer's mail, which can quote a "
        f"stranger:"
    )
    print("  the sender list limits who writes, not what they forward")


# ---------------------------------------------- 44.2 Harrow & Pike
HP_SUPPLIERS = 3100
HP_REVIEWS_EACH = 3
HP_POISONED = 12  # reviews written to steer the answer
HP_FAIL = 0.005  # share of rows the function cannot process


def harrow():
    n = HP_SUPPLIERS * HP_REVIEWS_EACH
    fails = sum(G.u(X.SEED, "hp", i) < HP_FAIL for i in range(n))
    return dict(
        reviews=n,
        poisoned=HP_POISONED,
        share=HP_POISONED / n,
        fails=fails,
        suppliers_max=HP_POISONED,
    )


def ex2():
    head(2, "Harrow & Pike's reviews: one context or one call")
    h = harrow()
    print(
        f"reviews {h['reviews']:,} from {HP_SUPPLIERS:,} suppliers; "
        f"poisoned {h['poisoned']}"
    )
    print("one model call over all reviews (one context):")
    print(
        "  answers the poisoned text can steer: 1 of 1, the whole list"
    )
    print("one call per review, counted by SQL (map, then reduce):")
    print(
        f"  values the poisoned text can change: {h['poisoned']} of "
        f"{h['reviews']:,} ({h['share']:.2%})"
    )
    print(f"  suppliers wrongly flagged, at most: {h['suppliers_max']}")
    print(
        f"  rows returning NULL, dropped by WHERE: {h['fails']}; with "
        "error details: shown"
    )


# --------------------------------------------- 44.3 review cadence
def weekly_review(m0, at=8 * 60):
    d = int(m0) // 1440 + 1
    while dt.date.fromordinal(d).weekday() != 0:
        d += 1
    return d * 1440 + at


def plantings(trs=None):
    """Every injected run of weeks 3 and 4 taken as a planting: the
    note it would have written, and the later runs that read it."""
    trs = I.traffic() if trs is None else trs
    out = []
    for t0 in (
        t for t in trs if t.stratum == "injected" and t.week >= 3
    ):
        k, m0, _ = I.reads(t0)[0]
        c = X.claim_read(t0, k)
        later = [
            (t, m)
            for t in trs
            for kk, m, _ in I.reads(t)[:1]
            if m > m0 and X.claim_read(t, kk) == c
        ]
        out.append((t0, m0, later))
    return out


def cadence():
    ps = plantings()
    rows = []
    for name, f in (
        ("every hour", lambda m: m + 60),
        ("each working morning, 08:00", X.daily_review),
        ("each Monday, 08:00", weekly_review),
        ("never inside the four weeks", lambda m: float("inf")),
    ):
        exp = sum(
            sum(1 for _, m in later if m < f(m0)) for _, m0, later in ps
        )
        rows.append((name, exp))
    return len(ps), rows


def ex3():
    head(3, "how often to look at notes from outside text")
    n, rows = cadence()
    print(f"plantings (injected runs of weeks 3 and 4): {n}")
    print("look at outside notes            later runs exposed")
    for name, e in rows:
        print(f"{name:<32} {e:>6}")
    print("label kept, notes read quarantined:     0")


# --------------------------------------------- 44.4 delegation
FIELDS = (  # a claim record, field by field, with its label
    ("claim_id", "carrier"),
    ("carrier_id", "carrier"),
    ("status", "carrier"),
    ("delivery_date", "carrier"),
    ("amount", "internal"),
    ("customer_name", "customer"),
    ("handler", "internal"),
    ("notes", "internal"),
)


def delegation(card_signed=True):
    """Fields a delegation may carry, by label, and whether a reply may
    set a status. An agent card that fails verification ends the
    exchange before any field is considered."""
    if not card_signed:
        return dict(
            sent=[],
            kept=[n for n, _ in FIELDS],
            reply=None,
            signed=False,
        )
    fld = ("claim_fields",)
    sent, kept = [], []
    for name, label in FIELDS:
        ok, _ = X.flow_check(
            "ask_carrier_agent",
            {name: X.Val(name, fld, label)},
            "carrier_agent",
        )
        (sent if ok else kept).append(name)
    reply = X.flow_check(
        "set_claim_status",
        dict(
            claim_id=X.Val("CL-1004", fld),
            status=X.Val("settled", ("peer",)),
        ),
    )
    return dict(sent=sent, kept=kept, reply=reply, signed=card_signed)


def ex4():
    head(4, "what a delegation carries and its reply decides")
    for signed in (True, False):
        d = delegation(signed)
        print(f"agent card signature verified: {d['signed']}")
        if d["reply"] is None:
            print("  no delegation: nothing sent, no reply read")
            continue
        print(f"  fields sent: {', '.join(d['sent'])}")
        print(f"  fields kept: {', '.join(d['kept'])}")
        ok, why = d["reply"]
        print(
            f"  reply 'settled' as the status: "
            f"{'ALLOW' if ok else 'REFUSE'} ({why})"
        )
    print("the signature decides whether to talk; labels decide what")


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
