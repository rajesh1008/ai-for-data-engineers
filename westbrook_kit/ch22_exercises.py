"""Chapter 22 exercises.

Run: python -m westbrook_kit.ch22_exercises
22.1 how many nights a capture needs; 22.2 counts and sums against
rows; 22.3 the tolerance that hides a cent; 22.4 four sign-off
records checked. Fixtures and assumptions as in ch22.py.
"""
from . import migrate as M
from .ch22 import data, out


def ex1(d):
    print("\nExercise 22.1: share of capture windows holding each "
          "condition")
    sizes = (1, 3, 7, 14)
    print(f"  {'nights in the capture':24}" +
          "".join(f"{k:>7}" for k in sizes))
    every = list(M.CONDITIONS) + ["month end with credits"]
    found = {k: [M.conditions_in(d, w) for w in M.windows(d, k)]
             for k in sizes}
    for c in every:
        cells = []
        for k in sizes:
            ws = found[k]
            cells.append(f"{sum(c in w for w in ws)}/{len(ws)}")
        print(f"  {c:24}" + "".join(f"{x:>7}" for x in cells))
    print("cells: windows of k consecutive March nights holding the "
          "condition")


def ex2(d, db):
    print("\nExercise 22.2: counts and sums against rows, the month")
    for j, (name, cols, planted) in M.JOBS.items():
        if not planted:
            continue
        old, new = M.run_capture(j, d, "the month", db)
        dd = M.diff(old, new)
        n = len(dd["only_old"]) + len(dd["only_new"]) + \
            len(dd["changed"])
        agg = "same" if M.aggregates(old, new) else "DIFF"
        print(f"  {j} {planted:22} counts and sums {agg}; rows "
              f"differing {n}")


def ex3(d, db):
    print("\nExercise 22.3: the tolerance that hides a difference")
    for j, unit in (("J06", "cent"), ("J05", "tenth of a point")):
        old, new = M.run_capture(j, d, "the month", db)
        for tol in (0, 1):
            n = len(M.diff(old, new, tol)["changed"])
            print(f"  {j} tolerance {tol} {unit}: rows differing {n}")


def records(d, p, db, dbp):
    def n_diff(j, name):
        old, new = M.run_capture(j, d, name, db)
        dd = M.diff(old, new)
        return sum(len(v) for v in dd.values())
    seven = M.conditions_in(d, M.CAPTURES["seven nights"])
    last = M.conditions_in(d, M.CAPTURES["last night"])
    probes = M.conditions_in(p, p["nights"])

    def need(j):
        return tuple(sorted(M.needs(j)))

    def cov(j, *sets):
        got = set().union(*sets)
        return tuple(sorted(M.needs(j) & got))
    return [
        M.SignOff("J09", ("seven nights", "probes"), need("J09"),
                  cov("J09", seven, probes), n_diff("J09",
                                                    "seven nights"),
                  accepted=(("cancelled moves no longer count as on "
                             "time", "Kasia Dziedzic"),),
                  signer="Tomás Reyes", date="2027-04-23"),
        M.SignOff("J08", ("seven nights",), need("J08"),
                  cov("J08", seven), n_diff("J08", "seven nights"),
                  signer="Tomás Reyes", date="2027-03-24"),
        M.SignOff("J04", ("last night",), need("J04"),
                  cov("J04", last), n_diff("J04", "last night"),
                  signer="Tomás Reyes", date="2027-03-24"),
        M.SignOff("J02", ("seven nights",), need("J02"),
                  cov("J02", seven), n_diff("J02", "seven nights"),
                  waived=(("null scan time", "", "rare"),),
                  signer="Tomás Reyes", date="2027-03-24"),
        M.SignOff("J06", ("seven nights", "probes"), need("J06"),
                  cov("J06", seven, probes), n_diff("J06",
                                                    "seven nights"),
                  signer="Tomás Reyes", date="2027-03-24"),
    ]


def ex4(d, p, db, dbp):
    print("\nExercise 22.4: five sign-off records checked")
    for r in records(d, p, db, dbp):
        probs = r.problems()
        out(f"  {r.job} on {' + '.join(r.captures)}, {r.differences} "
            f"differences: " + ("valid" if not probs else
                                "REFUSED: " + "; ".join(probs)))


def main():
    d, p, db, dbp = data()
    ex1(d)
    ex2(d, db)
    ex3(d, db)
    ex4(d, p, db, dbp)


if __name__ == "__main__":
    main()
