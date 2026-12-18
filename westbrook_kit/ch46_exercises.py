"""Chapter 46 exercises: never-lists at three other sites, and a line
lifted at Westbrook.

46.1 Saltmarsh Freight: the mailbox assistant's six actions through
     the three tests, and the two lines a one-analyst team keeps.
46.2 A staffing agency in Rotterdam: a bias check under Article 4a(1)
     of the AI Act, written as checks on a pipeline's lineage, access
     log, transfers and deletion date; refused, then allowed.
46.3 Harrow & Pike: six actions proposed for the Pantry assistant
     through an ontology, sorted by the same three tests.
46.4 Westbrook: two requests to lift N6 (run a program the model
     wrote), read against the lifting rule and the line's condition.

Every company, figure and date is synthetic and assumed
(configs/ch46.yaml). Nothing here is legal advice.
Run: python -m westbrook_kit.ch46_exercises
"""

import collections
import datetime as dt
import textwrap

from . import never46 as N

A = N.Action


def head(n, t):
    print(f"\n======== Exercise 46.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def sort_print(acts):
    print("action                  effect        undo check nobody")
    for a in acts:
        u, c, b = N.three_tests(a)
        mark = "NEVER" if N.on_the_list(a) else ""
        print(
            f"{a.name:<23} {N.effect_class(a):<12}  {'yes' if u else 'no':<4} "
            f"{'yes' if c else 'no':<5} {'yes' if b else 'no':<3} "
            f"{mark}".rstrip()
        )
    never = [a.name for a in acts if N.on_the_list(a)]
    print(f"on the list {len(never)}: {', '.join(never)}")
    return never


# ------------------------------------------------------------- 46.1
SALT = (
    A("draft_reply", "salt", 0, 0, 1, 0, "the analyst reads it", ""),
    A("send_reply", "salt", 1, 0, 0, 0, "fields from the file", ""),
    A("update_eta", "salt", 1, 0, 0, 0, "the TMS event", ""),
    A("refund_charge", "salt", 1, 1, 0, 0, "invoice and contract", ""),
    A("cancel_booking", "salt", 1, 1, 0, 1, "", ""),
    A("share_driver_location", "salt", 1, 0, 0, 0, "", "a person"),
)


def ex1():
    head(1, "Saltmarsh Freight's mailbox assistant")
    never = sort_print(SALT)
    print("lines kept by the operations manager, in one spreadsheet:")
    print("  cancel_booking: a request by email cannot be checked")
    print("  share_driver_location: it falls on the driver")


# ------------------------------------------------------------- 46.2
AUTHORISED = ("fairness analyst 1", "fairness analyst 2")
RETENTION_END = "2029-06-30"  # the survey data's end of retention
V1 = dict(
    name="first proposal",
    edges=(
        ("survey.ethnic_origin", "bias_store"),
        ("bias_store", "bias_job"),
        ("bias_store", "features"),
        ("features", "model_input"),
        ("bias_store", "vendor_export"),
        ("bias_job", "bias_report"),
    ),
    outside=("vendor_export",),
    pseudonymised=True,
    other_data_tried="",
    access_log=(
        "fairness analyst 1",
        "fairness analyst 2",
        "fairness analyst 1",
        "account manager",
    ),
    corrected_on="",
    ropa_reasons=False,
)
V2 = dict(
    V1,
    name="second proposal",
    edges=(
        ("survey.ethnic_origin", "bias_store"),
        ("bias_store", "bias_job"),
        ("model_scores", "bias_job"),
        ("bias_job", "bias_report"),
    ),
    outside=(),
    other_data_tried="synthetic profiles: groups too small to test",
    access_log=("fairness analyst 1", "fairness analyst 2"),
    corrected_on="2029-03-31",
    ropa_reasons=True,
)


def reaches(edges, src, dst):
    g = collections.defaultdict(list)
    for a, b in edges:
        g[a].append(b)
    seen, todo = set(), [src]
    while todo:
        n = todo.pop()
        if n == dst:
            return True
        if n not in seen:
            seen.add(n)
            todo.extend(g[n])
    return False


def delete_by(p, end=RETENTION_END):
    """Article 4a(1)(e): deleted once the bias is corrected or at the
    end of retention, whichever comes first."""
    dates = [d for d in (p["corrected_on"], end) if d]
    return min(dates)


def art4a_checks(p):
    src = "survey.ethnic_origin"
    leaves = [o for o in p["outside"] if reaches(p["edges"], src, o)]
    strangers = sorted(set(p["access_log"]) - set(AUTHORISED))
    return [
        ("(a) other data tried first", bool(p["other_data_tried"])),
        ("(b) pseudonymised", p["pseudonymised"]),
        ("(c) only authorised readers", not strangers),
        ("(d) not transmitted to others", not leaves),
        ("(e) deletion on correction set", bool(p["corrected_on"])),
        ("(f) reasons in the record", p["ropa_reasons"]),
        (
            "N5: never in the model's input",
            not reaches(p["edges"], src, "model_input"),
        ),
    ]


def ex2():
    head(2, "a Rotterdam agency's bias check under Article 4a")
    for p in (V1, V2):
        rows = art4a_checks(p)
        fails = [n for n, ok in rows if not ok]
        print(f"{p['name']}: {'allowed' if not fails else 'refused'}")
        for n, ok in rows:
            print(f"  {'PASS' if ok else 'FAIL'}  {n}")
        print(f"  delete by {delete_by(p)}")
    out(
        "a client that deploys the ranking may run the same check under "
        "Article 4a(2), with every condition of paragraph 1; it has no "
        "duty to"
    )


# ------------------------------------------------------------- 46.3
PANTRY = (
    A("mark_out_of_stock", "hp", 0, 0, 1, 0, "inventory count", ""),
    A("issue_refund", "hp", 1, 1, 0, 0, "order and refund rule", ""),
    A("change_delivery_slot", "hp", 1, 0, 0, 0, "slot capacity", ""),
    A("cancel_order", "hp", 1, 1, 0, 0, "the customer's request", ""),
    A("flag_customer_fraud", "hp", 0, 0, 0, 1, "", "a person"),
    A("close_customer_account", "hp", 1, 0, 0, 1, "", "a person"),
)


def ex3():
    head(3, "Harrow & Pike's Pantry actions")
    never = sort_print(PANTRY)
    below = len(PANTRY) - len(never)
    out(
        f"exposed to the assistant: {below} action types, each with its "
        f"criteria; recorded but exposed to no agent: {len(never)}"
    )


# ------------------------------------------------------------- 46.4
LIFT_WITH = ("Linda Kessler", "Chidi Abara")
MIN_RUNS = 200  # sandbox runs before the condition counts as met
REQUESTS = (
    dict(
        on="2029-01-15",
        by=("Erik Lundgren",),
        runs=0,
        writes=0,
        network=0,
        outside_reads=0,
    ),
    dict(
        on="2029-02-05",
        by=("Erik Lundgren", "Chidi Abara"),
        runs=240,
        writes=0,
        network=0,
        outside_reads=2,
    ),
    dict(
        on="2029-02-19",
        by=("Erik Lundgren", "Chidi Abara"),
        runs=240,
        writes=0,
        network=0,
        outside_reads=0,
    ),
)


def may_lift(req, line=N.BY_LINE["run_model_code"]):
    why = []
    if line.owner not in req["by"]:
        why.append("owner absent")
    if not any(p in req["by"] for p in LIFT_WITH):
        why.append("no second name")
    if req["runs"] < MIN_RUNS:
        why.append(f"{req['runs']} sandbox runs")
    for k, label in (
        ("writes", "writes"),
        ("network", "network calls"),
        ("outside_reads", "reads outside the sandbox"),
    ):
        if req[k]:
            why.append(f"{req[k]} {label}")
    return not why, why


def ex4():
    head(4, "lifting N6 at Westbrook")
    ln = N.BY_LINE["run_model_code"]
    out(f"N6 owner {ln.owner}; change: {ln.change}")
    for r in REQUESTS:
        ok, why = may_lift(r)
        names = " and ".join(r["by"])
        print(f"{r['on']} by {names}:")
        out(
            f"  {'lifted' if ok else 'refused'}"
            + (f": {'; '.join(why)}" if why else "")
        )
    d = (
        dt.date.fromisoformat(REQUESTS[-1]["on"])
        - dt.date.fromisoformat(N.RECORDED_ON)
    ).days
    print(f"days the line stood: {d}")
    print("after lifting, N6 is a condition in the desk's policy")


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
