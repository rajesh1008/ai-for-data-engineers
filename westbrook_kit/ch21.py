"""Chapter 21 lab: explanation, generation and review.

Run: python -m westbrook_kit.ch21
Sections: 1 the 14 December rule, run on probes; 2 three
explanations, checked; 3 four tasks and thirteen candidates; 4 the
assistant's evidence; 5 the platform's evidence; 6 the review
questions, run as probes; 7 what each check caught; 8 how wrong the
defective candidates were; 9 two reviews of the 14 December change.
No model is called. Every explanation, candidate, test and review
comment attributed to "the assistant" is a fixture written for the
book; the checks run for real. Assumptions: configs/ch21.yaml.
"""
import textwrap

from . import assist as A


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def mark(v):
    return "-" if v is None else ("pass" if v else "FAIL")


def grid(pairs, per=5):
    for i in range(0, len(pairs), per):
        print("  " + "  ".join(f"{c} {mark(v)}"
                               for c, v in pairs[i:i + per]))


def main():
    rule("1 the 14 December rule, run on probes")
    b = A.behaviour()
    for k, v in b.items():
        print(f"  {k:18} {v}")

    rule("2 three explanations, each claim run against the rule")
    for e, (ask, claims) in A.EXPLANATIONS.items():
        print(f"{e}: \"{ask}\"")
        for text, ok, _, _ in A.check_claims(claims):
            out(f"  {'true ' if ok else 'FALSE'} {text}")
        said, unsaid = A.coverage(claims)
        keys = [k for k in A.CONSEQUENTIAL if k in said]
        out(f"  behaviours stated truly {len(said)} of "
            f"{len(A.PROBES)}; says the keys are removed: "
            f"{'yes' if keys else 'no'}")

    rule("3 four tasks and thirteen candidates")
    for t, desc in A.TASKS.items():
        cs = [c for c in A.CANDIDATES if c[1] == t]
        out(f"{t} {desc}: " + ", ".join(
            f"{c[0]} ({c[3] or 'control'})" for c in cs))
        asked, left = A.PROMPTS[t]
        out(f"    prompt asked: {asked}; left out: {left}")

    rows = A.ladder()
    bad = [r for r in rows if r["defect"]]
    ctl = [r for r in rows if not r["defect"]]

    rule("4 the assistant's evidence: it runs, its own test passes")
    for c in ("runs", "own"):
        out(f"{c:5} defective candidates passing "
            f"{sum(r[c] is True for r in bad)} of {len(bad)}; "
            f"controls passing {sum(r[c] is True for r in ctl)} of "
            f"{len(ctl)}")

    rule("5 the platform's evidence: data tests, equivalence")
    out("data tests (key unique and not null, accepted values; not "
        "applicable to T1's pages):")
    grid([(r["cid"], r["data"]) for r in rows
          if r["data"] is not None and r["defect"]])
    out("equivalence with the trusted answer on the review sample "
        "(T1: 300 customs entries; T2: one December week, "
        "Westbrook's own fleet; T3 and T4: the February tables):")
    grid([(r["cid"], r["equiv"]) for r in rows if r["defect"]])

    rule("6 the review questions, run as probes")
    for q, text, _ in A.QUESTIONS:
        print(f"  {q} {text}")
    print("        " + " ".join(f"{q:>4}" for q, _, _ in A.QUESTIONS))
    for r in rows:
        print(f"  {r['cid']:5} " + " ".join(
            f"{mark(r[q]):>4}" for q, _, _ in A.QUESTIONS))

    rule("7 what each check caught")
    for c in A.CHECKS:
        n = sum(r[c] is False for r in bad)
        f = sum(r[c] is False for r in ctl)
        print(f"  {c:6} caught {n} of {len(bad)}; false alarms on "
              f"controls {f} of {len(ctl)}")
    fc = A.first_catch(rows)
    out("first check to fail each defective candidate, in the order "
        "an engineer without a trusted reference would run them: " +
        ", ".join(f"{k} {v}" for k, v in fc.items()))
    left = [r["cid"] for r in bad if all(
        r[c] is not False for c in ("runs", "own", "data", "equiv"))]
    out("defective candidates that pass the assistant's evidence, "
        "the data tests and equivalence on the review sample: " +
        (", ".join(left) or "none"))

    rule("8 how wrong the defective candidates were")
    m = A.magnitudes()
    x = m["T1A"]
    out(f"T1A tax numbers removed {x['tax_removed']} of "
        f"{x['entries']}; readable references kept {x['keys_kept']} "
        f"of {x['keyed']}")
    x = m["T1B"]
    out(f"T1B tax numbers removed {x['tax_removed']} of "
        f"{x['entries']}; readable references kept {x['keys_kept']} "
        f"of {x['keyed']}")
    for c in ("T2A", "T2B"):
        x = m[c]
        out(f"{c} wider sample: {x['wrong']} of {x['orders']:,} "
            f"orders with the wrong latest status, {x['ridgeway']} of "
            f"them among Ridgeway's {x['ridgeway_orders']}")
    for c in ("T3A", "T3B"):
        x = m[c]
        out(f"{c} rows {x['rows']} of {x['customers']} customers; "
            f"revenue ${x['total']:,} against ${x['true_total']:,}")
    for c in ("T4A", "T4B"):
        x = m[c]
        out(f"{c} invoices returned {x['returned']:,} of "
            f"{x['invoices']:,} ({x['no_readable_pod']} with no "
            f"readable proof of delivery); flagged for review "
            f"{x['flagged']}; carrying another order's pallets "
            f"{x['other_order']}")

    rule("9 two reviews of the 14 December change")
    for k, (ask, cs) in A.REVIEWS.items():
        s = A.score_review(cs)
        out(f"{k}: \"{ask}\"")
        for text, tag in cs:
            out(f"  [{tag}] {text}")
        out(f"  comments {s['comments']}: about real behaviour "
            f"{s['real']}, style {s['style']}, wrong {s['false']}; "
            f"finds the removed keys: "
            f"{'yes' if s['key_found'] else 'no'}")


if __name__ == "__main__":
    main()
