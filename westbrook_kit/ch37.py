"""Chapter 37 lab: the five gates and the accountable executive's pack.
The five gates of Chapters 32 to 36 side by side; the rows each one
read, with the room each had; their thresholds and digests, recorded and
recomputed, and what a moved limit does; the two keys for each gate; the
blank pack and the filled one; what stays open and with whom; the
register as an append-only record, a declined proposal and a line that
has been altered; and a gate for the pack itself, whose thresholds were
written before any pack was assembled.

Run: python -m westbrook_kit.ch37
Sections: 1 five gates side by side; 2 what each gate read; 3 digests,
recorded and recomputed; 4 two keys; 5 the blank pack; 6 the filled
pack; 7 what stays open; 8 the register and a moved limit; 9 the gate
for the pack.
No model is called; every gate verdict is read from the module that
built the gate, and every date, owner and open item is the case's own.
Assumptions: configs/ch37.yaml.
"""

import textwrap

from . import gates37 as P


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pack():
    return P.with_owners(P.gates())


def day(iso):
    import datetime as dt

    d = dt.date.fromisoformat(iso)
    return f"{d:%a} {d.day:>2} {d:%b}"


def s1():
    rule("1. the five gates side by side")
    gs = pack()
    print(
        f"{'gate':<5}{'about':<22}{'decided':<12}{'written':<12}"
        f"{'digest':<14}rows"
    )
    for g in gs:
        n = len(g.read()[g.versions[0]][0])
        print(
            f"{g.n:<5}{g.name[:21]:<22}{day(g.decided):<12}"
            f"{day(g.recorded):<12}{g.recorded_digest:<14}{n}"
        )
    print()
    for g in gs:
        res = g.read()
        txt = ", ".join(
            f"{v}: {'all rows ok' if ok else 'not passed'}"
            for v, (_, ok) in res.items()
        )
        out(f"gate {g.n}: {txt}; approved scope {g.approved}")
    out(
        "written: when the thresholds were written; for gates 32 and 33 "
        "that is 18 April, after the decision, because neither recorded "
        "any. Gate 34 is a standard for a different assistant and "
        "approves no scope for the agent."
    )


def s2():
    rule("2. what each gate read")
    gs = pack()
    print(
        f"{'gate':<6}{'version':<9}{'rows':>5}{'fail':>5}  failing rows"
    )
    for g in gs:
        for v in g.versions:
            rows, _ = g.reader(v)
            bad = [lab for lab, _, ok in rows if not ok]
            first = (
                (
                    bad[0][:30]
                    + (f" (+{len(bad) - 1})" if len(bad) > 1 else "")
                )
                if bad
                else "-"
            )
            print(f"{g.n:<6}{v:<9}{len(rows):>5}{len(bad):>5}  {first}")
    print(
        "\nthe five narrowest rows that pass, room as a share of the limit:"
    )
    print(
        f"{'room':>7}  {'gate':<5}{'ver':<6}{'row':<31}{'value':>7}{'limit':>7}"
    )
    for r, n, v, lab, val, lim in P.narrowest(gs, 5):
        print(f"{r:>7.3f}  {n:<5}{v:<6}{lab[:30]:<31}{val:>7}{lim:>7}")
    z = P.zero_rows(gs)
    print(f"\nrows with a limit of zero, which have no room: {len(z)}")
    for n, lab, lim in z:
        print(f"  gate {n}: {lab}")
    out(
        "room is the limit minus the value (or the reverse for a floor), "
        "divided by the limit. A row with a limit of zero is listed "
        "apart: one event fails it."
    )


def s3():
    rule("3. digests, recorded and recomputed")
    gs = pack()
    print(
        f"{'gate':<6}{'recorded':<14}{'recomputed':<14}{'before run':<12}match"
    )
    for g in gs:
        print(
            f"{g.n:<6}{g.recorded_digest:<14}{g.current_digest():<14}"
            f"{'yes' if g.before_run else 'no':<12}"
            f"{'yes' if not g.moved() else 'NO'}"
        )
    g36 = gs[4]
    w = P.what_if(g36, "ordinary_ece_upper_max", 0.16)
    print(
        "\ngate 36 with ordinary_ece_upper_max moved from 0.12 to 0.16:"
    )
    print(f"  digest now {w['digest']}, recorded {w['recorded']}")
    print(f"  the gate says: {w['gate_says']}")
    for v, ok in w["passes"].items():
        print(f"  {v}: every row would pass: {'yes' if ok else 'no'}")
    out(
        "The gate refuses to read under a moved limit. The last lines "
        "re-read the rows against the moved limit only to show what the "
        "move would buy; a gate that was run that way would have been "
        "judged by a threshold chosen after the numbers were known."
    )


def s4():
    rule("4. two keys")
    gs = pack()
    print(
        f"{'gate':<6}{'owner of the loss':<20}{'owner of the control':<22}faults"
    )
    for g in gs:
        loss, ctl = P.KEYS[g.n]
        f = P.key_faults(g)
        print(f"{g.n:<6}{loss:<20}{ctl:<22}{'; '.join(f) or '-'}")
    out(f"signer: {P.SIGNER}. builders: {', '.join(P.BUILDERS)}.")
    alt = dict(P.KEYS)
    alt[36] = ("Martin Hollings", "Martin Hollings")
    alt[34] = ("Kasia Dziedzic", P.SIGNER)
    alt[32] = ("Erik Lundgren", "Ray Marchant")
    print("\nthree keys moved by hand:")
    for g in gs:
        f = P.key_faults(g, alt)
        if f:
            print(f"  gate {g.n}: {'; '.join(f)}")
    out(
        "faults: both, one hand on both keys; audit, internal audit "
        "holds a key; signer, the signer holds a key; builder, a "
        "builder owns the loss. A pack with any of them is unsignable, "
        "and the rule is checked before the numbers are read."
    )


def s5():
    rule("5. the blank pack")
    for line in P.render_blank():
        print(line)


def s6():
    rule("6. the filled pack")
    for line in P.render_pack(pack()):
        print(line)


def s7():
    rule("7. what stays open")
    gs = pack()
    seen, rows = set(), []
    for g in gs:
        for i, o, d in g.open:
            if i not in seen:
                seen.add(i)
                rows.append((i, o, d, g.n))
    print(f"{'gate':<5}{'due':<12}{'owner':<17}item")
    for i, o, d, n in sorted(rows, key=lambda r: (r[2], r[3])):
        print(f"{n:<5}{day(d):<12}{o:<17}{i[:36]}")
    print()
    per = {}
    for i, o, d, n in rows:
        per[o] = per.get(o, 0) + 1
    out(
        f"{len(rows)} distinct items over {sum(len(g.open) for g in gs)} "
        "lines: carrier entitlements are open in gates 32 and 33. "
        + ", ".join(f"{o} {c}" for o, c in sorted(per.items()))
        + "."
    )
    bare = P.gates()
    print(
        f"before the review: {sum(1 for g in bare for i, o, d in g.open if not o)} "
        "lines with no owner or date; after: "
        f"{sum(1 for g in gs for i, o, d in g.open if not o)}"
    )


def s8():
    rule("8. the register and a moved limit")
    gs = pack()
    es = P.register(gs)
    for e in es:
        print(
            f"{e['gate']:<3}{day(e['recorded']):<12}{e['kind']:<19}"
            f"{e['digest']:<14}{e['chain']}"
        )
    print(f"chain check: {P.verify_chain(es)}")
    es2 = P.append_event(
        es,
        36,
        "ordinary_ece_upper_max",
        0.12,
        0.16,
        "2028-04-20",
        "declined by Linda Kessler",
    )
    print("\nafter a proposal to move a limit, declined:")
    e = es2[-1]
    out(f"{e['gate']} {day(e['recorded'])} {e['kind']} {e['chain']}")
    print(f"chain check: {P.verify_chain(es2)}")
    bad = [dict(e) for e in es2]
    bad[1]["digest"] = "0123456789ab"
    print(
        f"\nline 2 edited: chain check says line index {P.verify_chain(bad)}"
    )
    rows, ok = P.pack_gate(gs, entries=bad)
    print(
        f"the pack gate on the edited register: {'passed' if ok else 'not passed'}"
    )
    for lab, val, k in rows:
        if not k:
            print(f"  {lab}: {val}  FAIL")
    out(
        "A proposal is a line whether it is allowed or not. Each line "
        "carries a hash of the lines before it, so an edit anywhere "
        "shows at the first line it touches."
    )


def s9():
    rule("9. the gate for the pack")
    gs = pack()
    th = P.PACK_THRESHOLDS
    out(
        f"thresholds written {day(P.REGISTER_OPENED)} 2028, digest "
        f"{P.digest(th)} (recorded {P.PACK_THRESHOLDS_DIGEST})"
    )
    rows, ok = P.pack_gate(gs)
    print(f"\npack gate: {'passed' if ok else 'not passed'}")
    for (lab, val, k), lim in zip(rows, th.values()):
        print(
            f"  {lab:<40}{val:>3}  limit {lim}  {'ok' if k else 'FAIL'}"
        )
    out(f"status: {P.status(gs)}")
    print("\nthree faults, one at a time:")
    for name, kw in (
        ("scope asked: supervised", dict(requested="supervised")),
        ("scope asked: unattended", dict(requested="unattended")),
        (
            "control of gate 36 is Martin Hollings",
            dict(
                keys={
                    **P.KEYS,
                    36: ("Martin Hollings", "Martin Hollings"),
                }
            ),
        ),
    ):
        out(f"  {name}: {P.status(gs, **kw)}", ind="      ")
    moved = dict(th, scope_above_weakest_gate_max=1)
    rows, ok = P.pack_gate(gs, thresholds=moved)
    print(f"\nwith a pack limit moved: {rows[0][1]}")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
