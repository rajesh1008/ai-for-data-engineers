"""Chapter 47 exercises: exit tests at three other sites, and a
handover at Westbrook.

47.1 Saltmarsh Freight: a hosted mailbox assistant, bought; what a
     one-analyst team keeps so that leaving costs days, not weeks.
47.2 Harrow & Pike: twenty metrics in a vendor's semantic layer,
     exported with the vendor's extension block dropped.
47.3 A components maker: two suppliers merge; what changes in who it
     depends on, and what does not.
47.4 Westbrook: six actions in flight at a runtime handover, sorted
     by the host's rules.

Every company, figure and date is synthetic and assumed
(configs/ch47.yaml).
Run: python -m westbrook_kit.ch47_exercises
"""

import collections
import textwrap

from . import exit47 as X


def head(n, t):
    print(f"\n======== Exercise 47.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------------------- 47.1
# twelve reply templates; the vendor's editor offers merge fields of
# its own, and five templates use one (assumed)
TEMPLATES = (
    ("eta_update", ()),
    ("delay_apology", ("vendor.sentiment",)),
    ("pod_request", ()),
    ("booking_confirm", ()),
    ("rate_query", ("vendor.crm_owner",)),
    ("damage_ack", ()),
    ("customs_hold", ("vendor.sentiment",)),
    ("invoice_copy", ()),
    ("driver_contact", ("vendor.crm_owner",)),
    ("pickup_slot", ()),
    ("thanks_close", ("vendor.signature",)),
    ("escalate", ()),
)
SALT_LINES = ("cancel_booking", "share_driver_location")  # Ex 46.1
SALT_VENDOR_TOOLS = (
    "draft_reply",
    "send_reply",
    "update_eta",
    "cancel_booking",
)
SALT_KEEP = (
    "templates as files in Saltmarsh's own folder",
    "the two lines as a list a weekly script checks",
    "the mailbox credential in Saltmarsh's own account",
)
SALT_EFFORT = dict(template=0.5, line=1.0, credential=0.5, trial=2.0)


def salt(keep):
    """Exit test for the bought assistant, with or without the three
    things kept."""
    if keep:
        lost = []
    else:
        lost = [n for n, f in TEMPLATES if f]
    exposed = [t for t in SALT_VENDOR_TOOLS if t in SALT_LINES]
    lines_bad = [] if keep else exposed
    cred = 0 if keep else 1
    days = (
        len(lost) * SALT_EFFORT["template"]
        + len(lines_bad) * SALT_EFFORT["line"]
        + cred * SALT_EFFORT["credential"]
        + SALT_EFFORT["trial"]
    )
    return dict(
        lost=lost,
        exposed=exposed,
        lines_bad=lines_bad,
        cred=cred,
        days=days,
    )


def ex1():
    head(1, "Saltmarsh Freight's bought mailbox assistant")
    for keep in (False, True):
        r = salt(keep)
        tag = "keeping three things" if keep else "as delivered"
        print(f"-- {tag}")
        print(
            f"  templates kept {len(TEMPLATES) - len(r['lost'])} of "
            f"{len(TEMPLATES)}"
        )
        if r["lost"]:
            out(
                "  using vendor-only fields: " + ", ".join(r["lost"]),
                "      ",
            )
        found = len(r["exposed"]) if keep else 0
        print(
            f"  vendor tools matching a line: {', '.join(r['exposed'])}"
        )
        print(
            f"  found by a weekly check {found}; unchecked "
            f"{len(r['lines_bad'])}"
        )
        print(f"  credential held by the vendor: {r['cred']}")
        print(f"  exit cost {r['days']} days")
    for k in SALT_KEEP:
        out(f"  keep: {k}", "        ")


# ------------------------------------------------------------- 47.2
# twenty metrics; for six the vendor's layer keeps the filter in its
# extension block only; three of those feed the Pantry assistant
HP_METRICS = tuple(f"m{i:02d}" for i in range(1, 21))
HP_EXT_ONLY = ("m03", "m07", "m08", "m12", "m15", "m19")
HP_PANTRY = ("m02", "m03", "m07", "m11", "m12", "m20")


def hp_export():
    lost = []
    for m in HP_METRICS:
        d = dict(
            kind="metric", name=m, sql=f"sum({m})", filter=f"{m} filter"
        )
        doc = dict(
            core={
                k: v
                for k, v in d.items()
                if not (m in HP_EXT_ONLY and k == "filter")
            },
            nonportable_extensions=(
                {"filter": d["filter"]} if m in HP_EXT_ONLY else {}
            ),
        )
        if X.import_definition(doc) != d:
            lost.append(m)
    return lost


def ex2():
    head(2, "Harrow & Pike's metrics, exported")
    lost = hp_export()
    hit = [m for m in lost if m in HP_PANTRY]
    print(
        f"metrics {len(HP_METRICS)}; kept {len(HP_METRICS) - len(lost)}"
        f"; changed {len(lost)}: {', '.join(lost)}"
    )
    print(
        f"changed and read by the Pantry assistant {len(hit)}: "
        f"{', '.join(hit)}"
    )
    days = len(lost) * X.EFFORT["definition"] + X.EFFORT["parallel_run"]
    print(
        f"exit cost {days} person-days, of which parallel run "
        f"{X.EFFORT['parallel_run']}"
    )
    print(
        f"moving the six filters into the core first: "
        f"{len(lost) * X.EFFORT['definition']} days now, 0 lost later"
    )


# ------------------------------------------------------------- 47.3
KESTREL = (
    X.Layer("tables", "Warehouse A", "Iceberg table spec"),
    X.Layer("catalogue", "Warehouse A", "Iceberg REST catalog"),
    X.Layer("ingestion", "Supplier F", ""),
    X.Layer("transformation", "Supplier D", "SQL models in Git"),
    X.Layer("metric definitions", "Supplier D", ""),
    X.Layer("agent tools", "Kestrel", "MCP"),
    X.Layer("agent runtime", "Vendor K", ""),
    X.Layer("model", "Provider L", ""),
)
KESTREL_MERGER = ("Supplier F", "Supplier D", "Supplier FD")


def ex3():
    head(3, "a components maker whose two suppliers merge")
    top, n, tot = X.concentration(KESTREL)
    top2, n2, _ = X.concentration(KESTREL, KESTREL_MERGER)
    print(f"before: largest supplier {top} {n} of {tot}")
    print(f"after: largest supplier {top2} {n2} of {tot}")
    merged = [ly for ly in KESTREL if ly.supplier in KESTREL_MERGER[:2]]
    no_exit = [ly.name for ly in merged if not ly.standard]
    out(
        "layers the merged supplier holds: "
        + ", ".join(ly.name for ly in merged)
    )
    print(f"  of which with no open exit: {', '.join(no_exit)}")
    print(
        f"open exits overall: {len(X.open_exits(KESTREL))} of {tot}, "
        "before and after"
    )


# ------------------------------------------------------------- 47.4
# six actions in flight when runtime A is replaced by runtime B:
# (key, approved revision, current revision, dispatched, business
# action already held under another key)
FLIGHT = (
    ("A-101", 1, 1, "no", ""),
    ("A-102", 1, 2, "no", ""),
    ("A-103", 1, 1, "unknown", ""),
    ("A-104", 1, 1, "yes", ""),
    ("B-201", 0, 1, "no", "A-103"),
    ("A-105", 2, 2, "no", ""),
)


def handover(row):
    key, ok_rev, rev, sent, dup = row
    if dup:
        return "held: same action as an uncertain one"
    if sent == "yes":
        return "closed: outcome recorded"
    if sent == "unknown":
        return "held: reconcile before anything is resent"
    if ok_rev != rev:
        return "new decision: approved revision changed"
    return "carried: same revision, not yet sent"


def ex4():
    head(4, "six actions in flight at a runtime handover")
    c = collections.Counter()
    for row in FLIGHT:
        v = handover(row)
        c[v.split(":")[0]] += 1
        print(
            f"  {row[0]}  rev {row[1]}/{row[2]}  sent {row[3]:<7} {v}"
        )
    print("; ".join(f"{k} {n}" for k, n in sorted(c.items())))
    print("sent twice: 0")


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
