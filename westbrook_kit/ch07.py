"""Chapter 7 lab: the question bank and the data readiness register.

Run: python -m westbrook_kit.ch07
Sections: 1 the contacts and the sample; 2 the question bank; 3 coding agreement; 4 bank entries for
Pellham Foods; 5 the readiness register; 6 scores and blocks; 7 the projection.
No model is called. The contacts are a synthetic record with planted counts (question_bank.py); the
register, checker, readiness rules and scores are real code (readiness.py, built on register.py).
"""
from collections import Counter

from . import question_bank as Q
from . import readiness as D


def short(c):
    return c.split()[0]


def main():
    pop = sum(Q.POPULATION.values())
    print(f"== 1. The contacts and the sample ({Q.PERIOD[0]} to {Q.PERIOD[1]}, {Q.WORKING_DAYS} working days)")
    print(f"population {pop:,} contacts: " + ", ".join(f"{k} {v}" for k, v in Q.POPULATION.items()))
    al = Q.allocate(Q.POPULATION, Q.SAMPLE_SIZE)
    print(f"sample {Q.SAMPLE_SIZE}, stratified by channel: " + ", ".join(f"{k} {v}" for k, v in al.items()))
    s = Q.sample_contacts()
    by = Counter(x[2] for x in s)
    print("by customer: " + ", ".join(f"{c} {by[c]}" for c in Q.CUSTOMERS))

    print("== 2. The question bank: 16 question types (contacts in the sample; share, 95% CI; est. per fortnight)")
    for q in Q.QUESTION_TYPES:
        k = Q.total(q)
        lo, hi = Q.wilson(k, Q.SAMPLE_SIZE)
        print(f"{q.qid} {q.family:<11} P {q.counts['Pellham Foods']:>2} H {q.counts['Halvorsen Home']:>2} = {k:>2}  "
              f"{100 * k / Q.SAMPLE_SIZE:4.1f}% ({100 * lo:4.1f} to {100 * hi:4.1f})  ~{Q.fortnight_estimate(k):>3}  "
              f"{q.kind:<6} {q.text}")

    print(f"== 3. Coding agreement ({Q.DOUBLE_CODED} contacts coded by both {Q.CODERS[0]} and {Q.CODERS[1]})")
    po, pe, k = Q.cohen_kappa(Q.double_coded())
    print(f"observed agreement {100 * po:.1f}%; chance agreement {100 * pe:.1f}%; Cohen's kappa {k:.2f}")
    pairs = Counter(tuple(sorted(ab)) for ab, n in Q.DISAGREEMENT.items() for _ in range(n))
    print("disagreements: " + "; ".join(f"{a}/{b} {n}" for (a, b), n in sorted(pairs.items(), key=lambda x: -x[1])))

    print("== 4. Bank entries for Pellham Foods (expected answer | terms and definitions | tables)")
    for e in Q.bank():
        if e.customer != "Pellham Foods":
            continue
        uses = ", ".join(f"{t} {d or '(unregistered)'}" for t, d in e.uses) or "(none)"
        print(f"{e.qid} {e.expected}")
        print(f"    uses: {uses} | reads: {', '.join(e.tables)}")

    rows = D.build()
    print(f"== 5. The data readiness register as of {D.AS_OF} (question, customer, contacts, status, ready by)")
    for r in rows:
        when = "" if r.status == "NOT OFFERED" else f"  by {r.ready_by or 'no date'}"
        print(f"{r.qid} {short(r.customer):<9} {r.contacts:>2}  {r.status}{when}")
        for b in r.blocks:
            print(f"           {b.prop}: {b.why}  [{b.owner or 'no owner'}]")
        if r.reason:
            print(f"           {r.reason}")

    sc = D.scores(rows)
    print("== 6. Scores and blocks")
    print(f"cells {sc['cells']}: ready {sc['ready']}; not ready {sc['offered'] - sc['ready']}; "
          f"not offered {sc['cells'] - sc['offered']}")
    print(f"contacts {sc['contacts']}: ready {sc['ready_contacts']} ({100 * sc['ready_contacts'] / sc['contacts']:.1f}%); "
          f"not ready {sc['offered_contacts'] - sc['ready_contacts']}; not offered {sc['not_offered_contacts']}")
    print(f"of the {sc['offered_contacts']} contacts the agent is meant to answer: ready {sc['ready_contacts']} "
          f"({100 * sc['ready_contacts'] / sc['offered_contacts']:.1f}%)")
    print("what blocks most (item, owner, date, contacts blocked, contacts released if fixed alone):")
    for item, owner, date, n, alone in D.holders(rows):
        print(f"  {item:<27} {owner:<16} {date or 'no date':<10} {n:>3} {alone:>3}")

    print("== 7. Projection: contacts answerable on each committed date, if every owner keeps it")
    for d, n, newly in D.projection(rows):
        print(f"{d}  {n:>3} of {sc['contacts']} ({100 * n / sc['contacts']:4.1f}%)  + {', '.join(newly)}")
    nodate = [r for r in rows if r.status == "NOT READY" and r.ready_by is None]
    print(f"no date: {sum(r.contacts for r in nodate)} contacts in "
          f"{', '.join(sorted({r.qid for r in nodate}))}")


if __name__ == "__main__":
    main()
