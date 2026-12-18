"""Chapter 54 exercises: exits and choices, four more ways.

54.1 Harrow & Pike: a 40-metric semantic model exported through a
     platform's documented Ossie read, and what a second tool can use.
54.2 Brindley Foods: exit hours over eighteen months under three
     copy-back habits.
54.3 Tamsin Parcels: a day's parcels committed every 15 minutes and
     the open-format snapshot a reader sees at the cutover.
54.4 Lowther Home: a weighted score against the choosing rule for
     four unnamed platforms.

Every company, figure and platform below is synthetic and assumed
(configs/ch54.yaml). Run: python -m westbrook_kit.ch54_exercises
"""

import hashlib
import textwrap

from . import exit54 as E

SEED = 541


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


def head(n, t):
    print(f"\n======== Exercise 54.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------ 54.1 Harrow & Pike
HP = dict(
    metrics_table=26,  # defined on a logical table
    metrics_model=14,  # defined at the model level
    in_file=30,  # metrics generated from Harrow & Pike's own file
    relationships_equi=7,
    relationships_range=2,  # non-equi (ASOF or RANGE)
    fields=55,
    labelled=18,
    rebuild_hours=1.5,  # per metric made only in the console
)


def harrow_export(hp=HP):
    """The documented rules of section 4 applied to the counts."""
    m = hp["metrics_table"] + hp["metrics_model"]
    return dict(
        metrics=m,
        core_metrics=hp["metrics_model"],
        extension_metrics=hp["metrics_table"],
        portable_from_export=0,
        relationships_kept=hp["relationships_equi"],
        relationships_dropped=hp["relationships_range"],
        labels_lost=hp["labelled"],
        portable_from_file=hp["in_file"],
        console_only=m - hp["in_file"],
        rebuild_hours=(m - hp["in_file"]) * hp["rebuild_hours"],
    )


def ex1():
    head(1, "Harrow & Pike, a 40-metric model exported")
    r = harrow_export()
    print(f"metrics in the platform's model          {r['metrics']:>4}")
    print(
        f"  in the export's core                   {r['core_metrics']:>4}"
    )
    print(
        f"  in the vendor extension                {r['extension_metrics']:>4}"
    )
    print(
        "  with a portable sql after migration    "
        f"{r['portable_from_export']:>4}"
    )
    print(
        "relationships kept / dropped silently     "
        f"{r['relationships_kept']} / {r['relationships_dropped']}"
    )
    print(
        f"field labels lost                        {r['labels_lost']:>4}"
    )
    print(
        "metrics portable from Harrow & Pike's file "
        f"{r['portable_from_file']:>2}"
    )
    print(
        f"metrics made only in the console         {r['console_only']:>4}"
        f"  ({r['rebuild_hours']:.0f} hours to rebuild)"
    )
    out(
        "The export reports success; a second tool that ignores vendor "
        "dialects and extensions can use none of its 40 metrics. The "
        "file carries 30."
    )


# ----------------------------------------------- 54.2 Brindley Foods
BF = dict(base=30, edits=20, edit_hours=0.4, cap=100, months=18)
HABITS = (("every 14 days", 14), ("monthly review", 30), ("none", None))


def brindley(month, copy_back, bf=BF):
    if month == 0:
        held = 0
    elif copy_back is None:
        held = bf["edits"] * month
    else:
        held = round(bf["edits"] * min(copy_back, 30) / 30)
    return bf["base"] + bf["edit_hours"] * held


def ex2():
    head(2, "Brindley Foods, exit hours over eighteen months")
    ms = (0, 6, 12, 18)
    print("habit            " + "".join(f"{m:>8}" for m in ms))
    for lab, cb in HABITS:
        row = "".join(f"{brindley(m, cb):>8.1f}" for m in ms)
        print(f"{lab:<17}{row}")
    for lab, cb in HABITS:
        cross = next(
            (
                m
                for m in range(BF["months"] + 1)
                if brindley(m, cb) > BF["cap"]
            ),
            None,
        )
        when = f"month {cross}" if cross is not None else "never"
        print(f"{lab:<17} passes {BF['cap']} hours: {when}")
    gap = brindley(12, 30) - brindley(12, 14)
    out(
        "Either copy-back habit keeps the exit price flat; the monthly "
        f"one sits {gap:.1f} hours above the fortnightly one."
    )


# ----------------------------------------------- 54.3 Tamsin Parcels
TP = dict(commits=96, every=900, takes=2400)  # 15 min; 40 min


def tamsin_parcels():
    return [
        40 + int(_u(i, "n") * 81) for i in range(1, TP["commits"] + 1)
    ]


def ex3():
    head(3, "Tamsin Parcels, the snapshot at the cutover")
    per = tamsin_parcels()
    g = E.generations(TP["commits"], TP["every"], TP["takes"])
    last = g[-1]
    seen = sum(per[:last])
    out(
        f"{TP['commits']} commits, one every {TP['every'] // 60} "
        f"minutes; a generation takes {TP['takes'] // 60} minutes; "
        f"{len(g)} generations"
    )
    print(f"parcels committed            {sum(per):>6}")
    print(f"last version a reader sees   {last:>6} of {TP['commits']}")
    print(f"parcels the reader sees      {seen:>6}")
    print(f"parcels missing at cutover   {sum(per) - seen:>6}")
    out(
        "A row count against the source, taken at the same moment, "
        "catches it; a check that the table opens does not."
    )


# ------------------------------------------------ 54.4 Lowther Home
LH = {  # five criteria scored 1 to 5, exit hours at signing and at 12
    "A": dict(score=(5, 4, 3, 4, 2), signing=34, year=96),
    "B": dict(score=(4, 4, 4, 3, 3), signing=28, year=52),
    "C": dict(score=(3, 5, 4, 4, 4), signing=46, year=70),
    "D": dict(score=(4, 3, 5, 3, 4), signing=22, year=38),
}
WEIGHTS = {
    "features first": (0.40, 0.20, 0.15, 0.15, 0.10),
    "cost first": (0.15, 0.20, 0.35, 0.15, 0.15),
}


def lowther_scores(w):
    return {
        k: round(sum(a * b for a, b in zip(v["score"], w)), 2)
        for k, v in LH.items()
    }


def ex4():
    head(4, "Lowther Home, a weighted score against the rule")
    for lab, w in WEIGHTS.items():
        s = lowther_scores(w)
        best = max(s, key=s.get)
        row = "  ".join(f"{k} {v:.2f}" for k, v in s.items())
        print(f"{lab:<15} {row}  winner {best}")
    short = [
        k
        for k, v in LH.items()
        if v["signing"] <= E.CAP_SIGNING and v["year"] <= E.CAP_YEAR
    ]
    for k, v in LH.items():
        ok = "shortlisted" if k in short else "out"
        print(
            f"  {k}: exit hours {v['signing']:>3} at signing, "
            f"{v['year']:>3} at twelve months: {ok}"
        )
    out(
        f"The rule shortlists {len(short)} of 4 ({', '.join(short)}); "
        "neither weighting's winner is on the shortlist."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
