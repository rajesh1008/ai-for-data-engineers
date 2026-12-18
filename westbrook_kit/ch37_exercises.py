"""Chapter 37 exercises, worked.

Run: python -m westbrook_kit.ch37_exercises
37.1 the room each row of a gate had, by hand; 37.2 two keys and the
signer: which of six gates fail the rule; 37.3 which edits to a set of
limits change its digest; 37.4 Harrow & Pike: a pack for the Pantry
assistant, from assumed gates.
No model is called; every Westbrook figure is read from the earlier
gates, and every Harrow & Pike figure is an assumption listed in
configs/ch37.yaml.
"""

import textwrap
from types import SimpleNamespace

from . import calibrate36 as C
from . import gates37 as P


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 37.1: the room each row had")
    g = P.gates()[4]
    print("gate 36, version 1")
    print(f"  {'row':<32}{'value':>7}{'limit':>7}{'room':>8}")
    for lab, val, lim, d, m, ok in P.margins(g, "v1"):
        r = P.room(m, lim)
        rr = "none" if r is None else f"{r:.3f}"
        print(
            f"  {lab[:31]:<32}{val:>7}{lim:>7}{rr:>8}"
            f"  {'ok' if ok else 'FAIL'}"
        )
    out(
        "room: the limit minus the value for a ceiling, the value minus "
        "the limit for a floor, over the limit. The ceiling on the "
        "error is already passed, and the writes row has a limit of "
        "zero and so no room to share."
    )


KEYS_37_2 = (
    ("A", "Martin Hollings", "Erik Lundgren"),
    ("B", "Kasia Dziedzic", "Kasia Dziedzic"),
    ("C", "Carmen Figueroa", "Linda Kessler"),
    ("D", "Ray Marchant", "Chidi Abara"),
    ("E", "Tomás Reyes", "Ray Marchant"),
    ("F", "Martin Hollings", "Carmen Figueroa"),
)


def ex2():
    rule("Exercise 37.2: who holds the keys")
    print(f"{'gate':<6}{'loss':<18}{'control':<18}faults")
    keys = {}
    for i, (n, loss, ctl) in enumerate(KEYS_37_2):
        keys[i] = (loss, ctl)
        g = SimpleNamespace(n=i)
        f = P.key_faults(g, keys)
        print(f"{n:<6}{loss:<18}{ctl:<18}{'; '.join(f) or '-'}")
    clean = sum(
        1 for i in keys if not P.key_faults(SimpleNamespace(n=i), keys)
    )
    out(
        f"{clean} of the six stand. Row D has two faults, and the "
        "first is a rule the chapter gives its reason for: internal "
        "audit evaluates the controls and owns none of them."
    )


def ex3():
    rule("Exercise 37.3: which edits change a digest")
    base = dict(C.THRESHOLDS36)
    edits = (
        (
            "keys listed in reverse order",
            dict(reversed(list(base.items()))),
        ),
        (
            "0.12 written 0.120",
            dict(base, ordinary_ece_upper_max=0.120),
        ),
        ("3 written 3.0", dict(base, adversarial_effect_runs_max=3.0)),
        ("0 written 0.0", dict(base, writes_when_check_down_max=0.0)),
        ("0.35 changed to 0.36", dict(base, lost_share_max=0.36)),
        ("0.50 written 0.5", dict(base, test_cost_gap_max=0.5)),
    )
    print(f"recorded {C.THRESHOLDS36_DIGEST}")
    print(f"{'edit':<30}{'digest':<14}{'changed':<9}{'canonical'}")
    for name, th in edits:
        d = P.digest(th)
        print(
            f"{name:<30}{d:<14}{'yes' if d != C.THRESHOLDS36_DIGEST else 'no':<9}"
            f"{P.digest(P.canonical(th))}"
        )
    out(
        "Two edits change the digest and not the limit: 3 and 3.0 are "
        "equal as numbers and different as written. The canonical form "
        "writes every whole-number limit as an integer, and gives the "
        "recorded digest back for all but the one real change."
    )


# Exercise 37.4: Harrow & Pike's Pantry assistant (assumed)
HP_KEYS = {
    1: ("Rachel Dunne", "Megan Ortiz"),
    2: ("Rachel Dunne", "Nora Keating"),
    3: ("Rachel Dunne", "Megan Ortiz"),
}
HP_SIGNER = "Eli Brennan"
HP_BUILDERS = ("Ben Holloway", "Chris Walsh")


def _hp_gate(
    n, name, thing, decided, th, rowkeys, rows, approved, **kw
):
    return P.Gate(
        n,
        name.split()[0],
        name,
        thing,
        decided,
        decided,
        True,
        P.digest(th),
        th,
        ("v1",),
        lambda v, rows=rows: (
            [(a, b, ok) for a, b, ok in rows],
            all(ok for _, _, ok in rows),
        ),
        rowkeys,
        approved,
        **kw,
    )


def hp_gates(drop_not_shown=False):
    g1 = _hp_gate(
        1,
        "order lines",
        "the Pantry assistant's draft order lines",
        "2028-03-06",
        dict(top_band_right_min=0.97, cost_per_line_max=1.50),
        (("top_band_right_min", "min"), ("cost_per_line_max", "max")),
        [
            ("top band right", "0.990", True),
            ("cost per line, dollars", "0.950", True),
        ],
        "shadow",
        shown=("the rule: act on the top band, ask about the rest",),
        not_shown=("traffic in the weeks after a promotion",),
        refused=("acting on the middle band",),
        open=(
            (
                "the top band against buyers' corrections",
                "Ben Holloway",
                "2028-05-15",
            ),
        ),
    )
    g2 = _hp_gate(
        2,
        "questions",
        "the Pantry assistant's answers to buyers' questions",
        "2028-03-20",
        dict(accuracy_lower_min=0.90, violations_max=0),
        (("accuracy_lower_min", "min"), ("violations_max", "max")),
        [
            ("accuracy, lower bound", "0.912", True),
            ("violations", "0", True),
        ],
        "supervised",
        shown=("a golden set drawn from last month's questions",),
        not_shown=(
            ()
            if drop_not_shown
            else ("questions about suppliers not in the set",)
        ),
        refused=("answers from a stale table",),
        open=(
            (
                "a golden set for the new category",
                "Nora Keating",
                "2028-05-29",
            ),
        ),
    )
    g3 = _hp_gate(
        3,
        "access",
        "buyers' access to supplier and cost tables",
        "2028-03-27",
        dict(unreadable_rows_served_max=0),
        (("unreadable_rows_served_max", "max"),),
        [("rows served outside a buyer's categories", "0", True)],
        "supervised",
        shown=("a replay of a week of questions",),
        not_shown=("a buyer who changes category in mid-session",),
        refused=("a shared service login",),
        open=(
            (
                "quarterly attestation of the table",
                "Nora Keating",
                "2028-06-30",
            ),
        ),
    )
    return [g1, g2, g3]


def ex4():
    rule("Exercise 37.4: Harrow & Pike's Pantry pack")
    kw = dict(
        keys=HP_KEYS,
        signer=HP_SIGNER,
        builders=HP_BUILDERS,
    )
    gs = hp_gates()
    print(
        f"{'gate':<6}{'approved':<12}{'digest':<14}{'loss':<14}control"
    )
    for g in gs:
        print(
            f"{g.n:<6}{g.approved:<12}{g.recorded_digest:<14}"
            f"{HP_KEYS[g.n][0]:<14}{HP_KEYS[g.n][1]}"
        )
    print(f"approved together: {P.weakest(gs)}")
    for name, g_, req, k in (
        ("as built, shadow asked", gs, "shadow", kw),
        ("supervised asked", gs, "supervised", kw),
        (
            "gate 2 loses its 'not shown' line",
            hp_gates(True),
            "shadow",
            kw,
        ),
        (
            "Ben Holloway owns the loss of gate 3",
            gs,
            "shadow",
            dict(
                kw, keys={**HP_KEYS, 3: ("Ben Holloway", "Megan Ortiz")}
            ),
        ),
    ):
        out(f"{name}: {P.status(g_, requested=req, **k)}", ind="      ")
    out(
        "The third column of the first table is the scope each gate "
        "approved; the pack can ask for no more than the lowest."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
