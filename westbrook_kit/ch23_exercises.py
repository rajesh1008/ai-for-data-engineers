"""Chapter 23 worked exercises.

Run: python -m westbrook_kit.ch23_exercises
23.1 abstain or guess: three date readers; 23.2 the cost of a wrong
value and the route for each field; 23.3 the model's assumed
accuracy, halved and doubled; 23.4 teaching the mapping table.
No model is called; assumptions in configs/ch23.yaml.
"""
import datetime as dt
import re

from . import ch23
from . import deterministic as D


def head(t):
    print(f"\n{'=' * 8} {t}")


def date_no_window(raw, rec):
    """The customer's convention, but no check against the booking."""
    s = raw.strip()
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", s)
    conv = D.CONVENTION.get(rec["customer"])
    try:
        if m and conv in ("dmy", "mdy"):
            a, b, y = map(int, m.groups())
            return dt.date(y, b, a) if conv == "dmy" else \
                dt.date(y, a, b)
    except ValueError:
        return D.ABSTAIN
    return D.rule_date(raw, rec)


READERS = {"month first, no window": D._guess_date,
           "convention, no window": date_no_window,
           "convention and window": D.rule_date}


def ex1(data):
    head("23.1 abstain or guess: three date readers")
    print(f"{'reader':26}{'accepted':>9}{'wrong':>7}{'abstained':>11}")
    res = {}
    for name, fn in READERS.items():
        acc = bad = 0
        for rec in data["receipts"]:
            v = fn(rec["raw"]["date"], rec)
            if v is D.ABSTAIN:
                continue
            acc += 1
            bad += v != rec["truth"]["date"]
        n = len(data["receipts"])
        res[name] = (acc, bad, n - acc)
        print(f"{name:26}{acc:>9}{bad:>7}{n - acc:>11}")
    return res


def ex2(data):
    head("23.2 the cost of a wrong value, and the route for each field")
    rows = {f: ch23.breakeven(data, f)[:2] for f in D.FIELDS}
    res = {}
    for w in (0.5, 2, 10, 50):
        route, total = [], 0.0
        for f, (p, m) in rows.items():
            cp = p["usd"] + w * p["wrong"]
            cm = m["usd"] + w * m["wrong"]
            route.append(f"{f} {'model' if cm < cp else 'person'}")
            total += min(cp, cm)
        res[w] = (route, round(total, 2))
        ch23.out(f"${w:g} a wrong value: " + ", ".join(route) +
                 f"; month ${total:.2f}")
    return res


def ex3(data):
    head("23.3 the model's assumed accuracy, halved and doubled")
    base = dict(D.LM["p_hard"]), D.LM["p_easy"]
    print(f"{'error x':>8}{'model, validators':>19}"
          f"{'rules, model, validators':>26}")
    res = {}
    try:
        for k in (0.5, 1, 2, 4):
            D.LM["p_hard"] = {f: 1 - k * (1 - p)
                              for f, p in base[0].items()}
            D.LM["p_easy"] = 1 - k * (1 - base[1])
            a = D.run(data, "model, then validators")["wrong"]
            b = D.run(data, "rules, model, validators")["wrong"]
            res[k] = (a, b)
            print(f"{k:>8g}{a:>19}{b:>26}")
    finally:
        D.LM["p_hard"], D.LM["p_easy"] = base
    return res


def ex4():
    head("23.4 teaching the mapping table")
    jobs = D.make_steps()
    saved = dict(D.STEPS)
    res = {}
    try:
        for add in ("", "lookup with default", "router"):
            if add:
                D.STEPS[add] = (D.STEPS[add][0], True)
            t = D.transform_split(jobs)
            res[add or "as in May"] = (t["full"], t["left"])
            print(f"{add or 'as in May':22} every step mappable "
                  f"{t['full']:>4}; steps left {t['left']:>4}")
    finally:
        D.STEPS.clear()
        D.STEPS.update(saved)
    return res


def main():
    data = D.make_receipts()
    ex1(data)
    ex2(data)
    ex3(data)
    ex4()


if __name__ == "__main__":
    main()
