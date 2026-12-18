"""Chapter 45 exercises: obligations as records at four other sites.

45.1 Saltmarsh Freight: the record of processing and the customs
     records of a 300-person carrier with one analyst.
45.2 Harrow & Pike: the quarter's changes that touch the revenue
     figure, and the one that was not recorded.
45.3 A consumer lender in Lyon: Article 4a's six conditions as a gate
     on a bias check, refused and then allowed.
45.4 A non-bank lender in Pune: requests under India's DPDP Rules and
     an AI inventory read against the RBI committee's FREE-AI report.

Every company, figure and date is synthetic and assumed
(configs/ch45.yaml). Nothing here is legal advice.
Run: python -m westbrook_kit.ch45_exercises
"""

import datetime as dt

from . import regulation45 as Z


def head(n, t):
    print(f"\n======== Exercise 45.{n}: {t}")


# ------------------------------------------------------------- 45.1
SALT_STAFF = 300
ART30_UNDER = 250  # GDPR Article 30(5): fewer than 250 persons
SALT_RECORDS = (  # (record, rule, years)
    ("shipment file rows for an entry", "163.4(a)", 5),
    ("mailbox replies about an entry", "163.1(a): correspondence", 5),
    ("manifest of cargo exempt from entry", "163.4(b)(4)", 2),
)
SALT_ENTRY = "2028-08-07"


def ex1():
    head(1, "Saltmarsh Freight's records")
    exempt = SALT_STAFF < ART30_UNDER
    print(
        f"employees {SALT_STAFF}; Article 30(5) needs fewer than "
        f"{ART30_UNDER}: {'exempt' if exempt else 'not exempt'}"
    )
    print("the mailbox is read every day: processing not occasional")
    print(f"record kept for an entry or activity on {SALT_ENTRY}:")
    for rec, rule, y in SALT_RECORDS:
        until = Z.add_years(SALT_ENTRY, y)
        print(f"  {rec:<37} {rule}")
        print(f"  {'':<37} {y} years, to {until}")
    print("the assistant's sent replies are records: keep them 5 years")


# ------------------------------------------------------------- 45.2
HP_CHANGES = (  # (change, touches the revenue figure, recorded first)
    ("Pantry prompt wording for store managers", False, True),
    ("semantic layer: net revenue excludes tips", True, True),
    ("revenue table rebuilt on a new partition", True, True),
    ("Pantry model version moved", True, True),
    ("dashboard colours", False, False),
    ("refund feed latency alert", False, True),
    ("revenue reconciliation tolerance query", True, False),
    ("supplier review summaries", False, True),
    ("driver tips report", False, False),
)
HP_TOLERANCE = 25_000  # dollars a day (Rachel Dunne)


def ex2():
    head(2, "Harrow & Pike's quarter")
    touch = [c for c in HP_CHANGES if c[1]]
    print(f"changes in the quarter: {len(HP_CHANGES)}")
    print(f"touching the revenue figure: {len(touch)}")
    for name, _, rec in touch:
        mark = "recorded first" if rec else "NOT RECORDED"
        print(f"  {name:<44} {mark}")
    miss = [c for c in touch if not c[2]]
    print(
        f"for the quarterly evaluation: {len(touch)}; found only by "
        f"asking: {len(miss)}"
    )
    print(
        f"the unrecorded change is the query that tests the "
        f"${HP_TOLERANCE:,} tolerance"
    )


# ------------------------------------------------------------- 45.3
ART4A = (  # (condition, field of the proposal it reads)
    (
        "(a) other data, incl. synthetic, would not do",
        "synthetic_tried",
    ),
    ("(b) re-use limited; pseudonymised", "pseudonymised"),
    ("(c) access controlled and documented", "access_logged"),
    ("(d) not transmitted to other parties", "shared_with"),
    ("(e) deleted when corrected or at retention", "delete_when"),
    ("(f) reasons in the record of processing", "reasons_recorded"),
)
LYON_V1 = dict(
    synthetic_tried=True,
    pseudonymised=True,
    access_logged=True,
    shared_with=("scoring vendor",),
    delete_when="",
    reasons_recorded=True,
)
LYON_V2 = dict(LYON_V1, shared_with=(), delete_when="bias corrected")


def art4a(p):
    fails = []
    for cond, f in ART4A:
        v = p[f]
        ok = (not v) if f == "shared_with" else bool(v)
        if not ok:
            fails.append(cond)
    return fails


def ex3():
    head(3, "a Lyon lender's bias check under Article 4a")
    print("use: scoring the creditworthiness of natural persons")
    print("Annex III area 5(b): high-risk; applies from 2027-12-02")
    for name, p in (("first proposal", LYON_V1), ("second", LYON_V2)):
        f = art4a(p)
        print(f"{name}: {'REFUSE' if f else 'allow'}")
        for c in f:
            print(f"  fails {c}")
    print("the gate reads six fields; it does not decide necessity")


# ------------------------------------------------------------- 45.4
DPDP_FROM = "2027-05-13"  # rights and fiduciary obligations (R887)
DPDP_DAYS = 90  # the Rules' response time (R886)
PUNE_REQUESTS = (
    ("access", "2027-06-02"),
    ("correction", "2027-06-15"),
    ("erasure", "2027-07-01"),
    ("update", "2027-07-20"),
)
FIELDS = ("models", "use", "dependencies", "risk", "grievances")
PUNE_INVENTORY = (  # (system, fields present, last updated)
    ("credit scoring model", FIELDS, "2027-04-30"),
    ("collections call summaries", FIELDS[:4], "2027-04-30"),
    ("KYC document extraction", FIELDS, "2026-09-30"),
    ("customer chat assistant", FIELDS[:3] + FIELDS[4:], "2027-04-30"),
    ("fraud alerts", FIELDS, "2027-04-30"),
    ("staff coding assistant", FIELDS[:2], "2026-09-30"),
)
PUNE_ON = "2027-07-31"


def ex4():
    head(4, "a Pune lender under the DPDP Rules and FREE-AI")
    print(f"core DPDP provisions apply from {DPDP_FROM}")
    for kind, got in PUNE_REQUESTS:
        due = dt.date.fromisoformat(got) + dt.timedelta(DPDP_DAYS)
        print(f"  {kind:<11} received {got}  due by {due}")
    on = dt.date.fromisoformat(PUNE_ON)
    full = [s for s, f, _ in PUNE_INVENTORY if set(FIELDS) <= set(f)]
    old = [
        s
        for s, _, u in PUNE_INVENTORY
        if (on - dt.date.fromisoformat(u)).days > 183
    ]
    print(
        f"AI inventory on {PUNE_ON}: {len(PUNE_INVENTORY)} systems; "
        f"all five fields {len(full)}"
    )
    for s, f, _ in PUNE_INVENTORY:
        miss = [x for x in FIELDS if x not in f]
        if miss:
            print(f"  {s:<28} missing {', '.join(miss)}")
    print(f"not updated in the last half-year: {len(old)}")
    for s in old:
        print(f"  {s}")


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
