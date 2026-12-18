"""Chapter 17 worked exercises.

Run: python -m westbrook_kit.ch17_exercises
17.1 which documents leak; 17.2 how large an audit must be; 17.3 where
the boxes land; 17.4 how long a plain hash lasts; 17.5 the deadline
arithmetic; 17.6 what a delete leaves behind. No model is called and
every person is invented.
"""
import datetime as dt
import math
from collections import Counter

from . import ch17 as L
from .ch17 import say
from . import pagecorpus as P
from . import personal as PE
from . import redact as R
from . import rights as RT
from . import validation as V


def main():
    pds = L.pds()
    say("== Exercise 17.1: which documents leak")
    tot, leak, ids = Counter(), Counter(), Counter()
    for pd in pds:
        fl = L.stack(pd)
        miss = [k for k, (t, ix) in L.idents(pd).items()
                if not all(i in fl for i in ix)]
        tot[pd.kind] += 1
        leak[pd.kind] += bool(miss)
        ids[pd.kind] += len(L.idents(pd))
    say(f"{'kind':<18}{'pages':>6}{'ids/page':>9}{'leaking':>9}"
        f"{'share':>8}")
    for k in sorted(tot):
        say(f"{k:<18}{tot[k]:>6}{ids[k] / tot[k]:>9.2f}{leak[k]:>9}"
            f"{leak[k] / tot[k]:>8.1%}")

    say("== Exercise 17.2: how large an audit must be")
    for bad, n in ((0, 300), (2, 300), (0, 598), (3, 598), (0, 1000)):
        say(f"{bad} leaking in {n}: bound {V.upper_bound(bad, n):.2%}")
    n1 = next(n for n in range(1, 3000)
              if V.upper_bound(0, n) <= .01)
    n02 = next(n for n in range(1, 3000)
               if V.upper_bound(0, n) <= .002)
    say(f"clean pages for a 1% bound {n1}; for 0.2% {n02}")

    say("== Exercise 17.3: where the boxes land")
    bands = [(0, 0.5), (0.5, 1.5), (1.5, 3.0), (3.0, 9.0)]
    say(f"{'skew deg':<10}{'words':>7}{'missed at 2':>13}"
        f"{'missed at 5':>13}")
    for lo, hi in bands:
        n = m2 = m5 = 0
        for pd in pds:
            if not lo <= abs(pd.page.skew) < hi or \
                    pd.page.kind == "born_digital":
                continue
            fl = L.stack(pd)
            for i, w in enumerate(L.words(pd)):
                if i not in fl:
                    continue
                n += 1
                dy = abs(R.drift(pd.page, w))
                for pad, ctr in ((2.0, "m2"), (5.0, "m5")):
                    c = 1.0 if dy <= pad else \
                        max(0.0, 1 - (dy - pad) / R.BOX_H)
                    if c < R.SEEN:
                        if ctr == "m2":
                            m2 += 1
                        else:
                            m5 += 1
        say(f"{lo:>3}-{hi:<6}{n:>7}{m2:>13}{m5:>13}")

    say("== Exercise 17.4: how long a plain hash lasts")
    space = 10 ** 10
    for rate in (10 ** 6, 10 ** 8):
        say(f"{space:,} numbers at {rate:,} a second: "
            f"{space / rate:,.0f} s ({space / rate / 3600:,.2f} h)")
    say(f"the fixture's space: {len(RT.phone_space()):,} numbers")

    say("== Exercise 17.5: the deadline arithmetic")
    for d in (dt.date(2026, 1, 30), dt.date(2026, 1, 31),
              dt.date(2026, 12, 31)):
        say(f"{d}: GDPR {RT.due_date(d, 'gdpr')}, "
            f"CCPA {RT.due_date(d, 'ccpa')}")

    say("== Exercise 17.6: what a delete leaves behind")
    texts = {pd.page.doc_id: " ".join(w.text for w in L.words(pd))
             for pd in pds}
    cnt = Counter(p for pd in pds for p in L.printed(pd))
    pid = cnt.most_common(2)[1][0]
    per = PE.PEOPLE[pid]
    for hard in (False, True):
        st = RT.Stores(texts, L.TODAY)
        before = len(st.hits(per))
        st.erase(per, True, hard_index=hard)
        say(f"{'hard' if hard else 'soft'} delete in the index: "
            f"{before} found, {len(st.hits(per))} still readable, "
            f"{sum(st.backup_hits(per).values())} in backups")


if __name__ == "__main__":
    main()
