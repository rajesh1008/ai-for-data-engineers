"""Chapter 20 worked exercises.

Run: python -m westbrook_kit.ch20_exercises

Every document, order and rate is invented (configs/ch20.yaml); no
model is called."""
import random
import textwrap
from collections import Counter, defaultdict

from . import ch20 as L
from . import refscrub as R
from . import validation as VA


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def one_pod():
    """The first proof of delivery with a clean reference and a
    telephone number."""
    _, docs = R.month()
    for d in docs:
        if d.dtype == "pod" and d.ref_form == "clean" and \
                len(d.lines[5]) == 5:
            return d


def ex1():
    print("\nExercise 20.1: one proof of delivery, three policies")
    d = one_pod()
    keys = {d.order.ref, d.order.po}
    show = (1, 2, 5)
    pages = [("arrived", d.lines)] + [
        (p, R.scrub(d, R.POLICIES[p], keys)) for p in ("B", "B2", "B3")]
    for i in show:
        for name, pg in pages:
            print(f"  {name:8} {' '.join(pg[i])}")


def tax_and_keys(n=300):
    """The test that approved B2 (tax numbers only) and the test that
    was not written (business keys that must survive)."""
    _, docs = R.month()
    cus = [d for d in docs if d.dtype == "customs"][:n]
    res = {}
    for p in ("B", "B2", "B3"):
        pol = R.POLICIES[p]
        caught, keep, total = 0, Counter(), Counter()
        for d in cus:
            pg = R.scrub(d, pol, {d.order.ref, d.order.po})
            words = R.text(pg).split()
            caught += all(t not in words for t in d.tax.split())
            t = R.text(pg)
            if R.keyed(d):
                total["reference"] += 1
                keep["reference"] += R.key_survives(d, pg)
            for k, v in (("purchase order", d.order.po),
                         ("document no.", d.did),
                         ("date", d.order.day.isoformat())):
                total[k] += 1
                keep[k] += (v in t) or (R.token(v) in t)
        res[p] = (caught, keep, total)
    return len(cus), res


def ex2():
    print("\nExercise 20.2: the test that was written, and the one that"
          " was not")
    n, res = tax_and_keys()
    for p, (c, keep, total) in res.items():
        ks = ", ".join(f"{k} {keep[k]} of {total[k]}" for k in total)
        out(f"{p}: tax numbers removed {c} of {n}; kept: {ks}")


def one_site_day(k=3):
    """A site and day with k orders and the fallback's choices under
    B2, in the order the documents arrived."""
    orders, docs = R.month()
    sd = defaultdict(list)
    for o in orders:
        sd[(o.site, o.day)].append(o)
    B2 = R.run("B2")
    pods = defaultdict(list)
    for d, x, v in zip(B2["docs"], B2["exs"], B2["verdict"]):
        if d.dtype == "pod":
            pods[(d.order.site, d.order.day)].append((d, x, v))
    for key in sorted(sd, key=lambda t: (t[1], t[0])):
        rows = pods[key]
        if len(sd[key]) == k and sum(d.order.ref != x.ref
                                     for d, x, _ in rows) >= 2:
            return key, sorted(sd[key], key=lambda o: o.ref), rows


def ex3():
    print("\nExercise 20.3: one site, one day, three orders")
    key, os_, rows = one_site_day()
    out(f"{key[0]}, {key[1].isoformat()}")
    for o in os_:
        print(f"  order {o.ref}  pallets {o.pallets:>2}")
    for d, x, v in rows:
        print(f"  {d.did} says {d.order.pallets:>2} -> {x.ref} "
              f"{x.path} {v}")


def ex4():
    print("\nExercise 20.4: how many pages must a survival check read?")
    for target in (0.01, 0.005):
        n = 1
        while VA.upper_bound(0, n) > target:
            n += 1
        out(f"to show key loss under {100 * target:.1f}% with none "
            f"lost: {n} pages")
    B2 = R.run("B2")
    r = random.Random(203)
    idx = [i for i, d in enumerate(B2["docs"]) if R.keyed(d)]
    s = r.sample(idx, 20)
    kept = sum(R.key_survives(B2["docs"][i], B2["pages"][i]) for i in s)
    out(f"a sample of 20 B2 pages: reference kept on {kept}; upper "
        f"bound on survival {100 * VA.upper_bound(kept, 20):.1f}%")


def ex5(customer="Halvorsen Home"):
    print(f"\nExercise 20.5: the grain of the table ({customer})")
    B2 = R.run("B2")
    week = lambda dd: (dd - R.START).days // 7 + 1
    want, got, wrong = Counter(), Counter(), Counter()
    for o in B2["orders"]:
        if o.customer == customer:
            want[week(o.day)] += 1
    for d, x, ok in zip(B2["docs"], B2["exs"], R.right(B2)):
        if d.dtype == "pod" and d.order.customer == customer:
            got[week(d.order.day)] += 1
            wrong[week(d.order.day)] += not ok
    print("  week  orders  PODs attached  on another order")
    for w in sorted(want):
        print(f"  {w:>4}  {want[w]:>6}  {got[w]:>13}  {wrong[w]:>15}")


def rollout(f, seed=204):
    """Daily fallback share if B2 had reached a share f of documents;
    days over the line and the first of them."""
    B, B2 = R.run("B"), R.run("B2")
    r = random.Random(seed)
    rows = defaultdict(Counter)
    for d, x1, x2 in zip(B["docs"], B["exs"], B2["exs"]):
        x = x2 if r.random() < f else x1
        c = rows[d.order.day]
        c["docs"] += 1
        c["fallback"] += x.path in ("recovered", "inferred")
    base = L.total(L_rows(B), "fallback")
    lim = L.p_limit(base, sum(c["docs"] for c in rows.values()) /
                    len(rows))
    over = [day for day in sorted(rows) if rows[day]["fallback"] /
            rows[day]["docs"] > lim]
    return lim, len(over), (over[0] if over else None)


def L_rows(Rn):
    return R.daily(Rn)


def ex6():
    print("\nExercise 20.6: a partial rollout and the fallback line")
    for f in (0.005, 0.01, 0.02, 0.05):
        lim, n, first = rollout(f)
        out(f"B2 on {100 * f:.1f}% of documents: days over "
            f"{100 * lim:.2f}% {n} of {R.DAYS}; first "
            f"{first.isoformat() if first else 'never'}")


def main():
    ex1()
    ex2()
    ex3()
    ex4()
    ex5()
    ex6()


if __name__ == "__main__":
    main()
