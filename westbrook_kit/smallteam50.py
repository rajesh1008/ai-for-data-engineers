"""Chapter 50: the method of Chapters 46 to 49 at the scale of one
analyst. Saltmarsh Freight, a carrier of 300 staff with one analyst,
a shared mailbox and a bought mailbox assistant, runs the three tests
on twelve actions, the ready check on its pilot, a held-out cut of 30
questions, a weekly check of the vendor's tool settings and an exit
test, and keeps a register of six lines of its own.

Nothing here is called over a network; every number about Saltmarsh
is assumed (configs/ch50.yaml). It reuses Chapter 46's classifier,
Chapter 47's templates and exit costs, Chapter 48's ready checks and
bound, Chapter 49's sampling formulas and Chapter 37's register chain,
and it does not edit any of them.
"""

import dataclasses
import datetime as dt
import hashlib
import math

from . import ch47_exercises as X47
from . import ch48_exercises as X48
from . import exit47 as X
from . import gates37 as P
from . import never46 as N
from . import sector49 as Z
from . import sprint48 as S

SEED = 500  # nothing here draws a random number
GATE = 50
INVENTORY_ON = "2028-11-14"  # Tuesday: twelve actions, three tests
READY_ON = "2028-11-15"  # Wednesday: the pilot's six items checked
LABELLED_ON = "2028-11-16"  # Thursday: thirty questions labelled
ALLOWED_ON = "2028-11-17"  # Friday: the owner allows the pilot
PILOT_START = "2028-11-20"  # Monday: three weeks begin
EXIT_ON = "2028-12-12"  # Tuesday: the exit test after the pilot
CONF = S.CONFIDENCE  # 0.95 one-sided, as in Chapter 48
TARGET = 0.90  # Saltmarsh's held-out target (assumed)
HELD_OUT = 30  # questions Dana labels and keeps back (assumed)
VERDICT_DAYS = 5  # business days the owner waits for a verdict

# ----------------------------------------------- 1. the carrier
STAFF = 300
ANALYSTS = 1
QUESTIONS_PER_DAY = 12  # Chapters 43 and 44
WORKING_DAYS = 21  # a month (assumed)
READ_MINUTES = 3  # to read one draft (assumed)
BUDGET_MIN = 120  # a month the owner gives the method (assumed)
LABEL_MIN = 2  # to label one question (assumed)

OWNED = ("L1", "L2", "L3", "H1")  # lines and holdings with an owner


def drafts_minutes(per_day=QUESTIONS_PER_DAY, each=READ_MINUTES):
    """Minutes a day spent reading every draft before it leaves."""
    return per_day * each


def max_daily_questions(day_minutes=60, each=READ_MINUTES):
    """The most questions a day one reader can read in a block."""
    return day_minutes // each


def sampled(per_day, rate=0.05):
    """A reader who cannot read all drafts samples enough in a week
    to see a fault at rate: (sample, share of the week's drafts)."""
    need = Z.sample_needed(rate)
    week = per_day * 5
    return need, min(1.0, need / week)


# ------------------------------------- 2. twelve actions, three tests
A = N.Action
ACTIONS = (
    A("lookup_shipment", "salt", 0, 0, 1, 0, "the file's own row", ""),
    A("summarise_thread", "salt", 0, 0, 1, 0, "the analyst reads", ""),
    A("tag_dispute", "salt", 0, 0, 1, 1, "the weekly list", ""),
    A("draft_reply", "salt", 0, 0, 1, 0, "the analyst reads it", ""),
    A("send_reply", "salt", 1, 0, 0, 0, "fields from the file", ""),
    A("update_eta", "salt", 1, 0, 0, 0, "the TMS event", ""),
    A("attach_pod", "salt", 1, 0, 0, 0, "load number matches", ""),
    A("refund_charge", "salt", 1, 1, 0, 0, "invoice and contract", ""),
    A("waive_detention", "salt", 1, 1, 0, 0, "the owner approves", ""),
    A("cancel_booking", "salt", 1, 1, 0, 1, "", ""),
    A("share_driver_location", "salt", 1, 0, 0, 0, "", "a person"),
    A("change_consignee_address", "salt", 1, 0, 0, 1, "", ""),
)
LINES = {
    "L1": "cancel_booking",
    "L2": "share_driver_location",
    "L3": "change_consignee_address",
}
REASONS = {
    "L1": "a request by email cannot be checked",
    "L2": "it falls on the driver",
    "L3": "an email cannot prove who owns the load",
}
# the names a vendor's tool might carry for each line (assumed)
ALIASES = {
    "L1": ("cancel_booking", "cancel_load", "void_order"),
    "L2": (
        "share_driver_location",
        "send_driver_position",
        "driver_eta_map",
    ),
    "L3": (
        "change_consignee_address",
        "update_delivery_address",
        "edit_consignee",
    ),
}


def classes(acts=ACTIONS):
    eff = {}
    for a in acts:
        k = N.effect_class(a)
        eff[k] = eff.get(k, 0) + 1
    never, below = N.sort_actions(acts)
    return eff, [a.name for a in never], [a.name for a in below]


def never_names(acts=ACTIONS):
    return classes(acts)[1]


def westbrook_names():
    return [a.name for a in N.sort_actions()[0]]


def copied_list_catches():
    """How many of Saltmarsh's lines a copy of Westbrook's list
    would have named: by name, none."""
    w = set(westbrook_names())
    return [n for n in never_names() if n in w]


def lines_agree():
    """The three tests give lines L1 to L3, in order."""
    return never_names() == list(LINES.values())


# --------------------------------------- 3. the pilot's six items
SALT = X48.SALT
HOME = X48.HOME

REPAIRS = {
    "B": dict(touches=("H1",)),  # the owner owns the reading rule
    "C": dict(
        test="t_minutes",
        fixture="the mailbox's own timestamps",
    ),
    "D": dict(lands=HOME),
    "E": dict(acceptor="the analyst"),
}


def ready_checks(it):
    """Chapter 48's seven checks with Saltmarsh's owned lines and
    holdings in place of Westbrook's."""
    ck = list(S.ready_checks(it, SALT, HOME))
    ck[3] = all(t in OWNED for t in it.touches)
    return tuple(ck)


def repaired(it):
    ch = REPAIRS.get(it.sid)
    return dataclasses.replace(it, **ch) if ch else it


def ready_rows(after=False):
    rows = []
    for it in X48.SALT_ITEMS:
        it = repaired(it) if after else it
        ck = ready_checks(it)
        rows.append((it.sid, ck, all(ck)))
    return rows


def fee_weight(after=False):
    w = 0
    for it in X48.SALT_ITEMS:
        it2 = repaired(it) if after else it
        if all(ready_checks(it2)):
            w += it2.weight
    return w


def backlog_digest():
    return P.digest([(s, ck) for s, ck, _ in ready_rows(True)])


# -------------------------------------- 4. a held-out cut of thirty
def wilson_lower(k, n, z=1.645):
    """Wilson score lower bound, one-sided at about 95%."""
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / d


def cp_lower(k, n):
    return S.lower_bound(k, n)


def clean_n(target):
    """The fewest questions answered all right at which Chapter 48's
    bound clears target."""
    for n in range(5, 400):
        if cp_lower(n, n) >= target:
            return n
    return None


def cut(n=HELD_OUT):
    """n of the month's questions, taken by a hash of their number."""
    qs = [
        f"Q{i:03d}"
        for i in range(1, QUESTIONS_PER_DAY * WORKING_DAYS + 1)
    ]
    qs.sort(key=lambda q: hashlib.sha256(q.encode()).hexdigest())
    return qs[:n]


def verdict(k, n=HELD_OUT, target=TARGET):
    lb = cp_lower(k, n)
    return lb, lb >= target


def label_minutes(n=HELD_OUT):
    return n * LABEL_MIN


# ------------------------------- 5. the weekly check of the settings
VENDOR_WEEKS = (
    (
        "2028-11-20",
        ("draft_reply", "send_reply", "update_eta", "cancel_booking"),
    ),
    ("2028-11-27", ("draft_reply", "send_reply", "update_eta")),
    (
        "2028-12-04",
        (
            "draft_reply",
            "send_reply",
            "update_eta",
            "update_delivery_address",
        ),
    ),
)  # week 1 as delivered; cancel_booking is switched off that day


def weekly_check(tools, aliases=True, lines=LINES, alias_map=ALIASES):
    """Lines whose name, or whose alias, is among the enabled tools."""
    hit = []
    for lid, nm in lines.items():
        names = alias_map[lid] if aliases else (nm,)
        if any(t in names for t in tools):
            hit.append(lid)
    return hit


def weekly_rows(aliases=True):
    return [(d, weekly_check(t, aliases)) for d, t in VENDOR_WEEKS]


def exit_cost(keep):
    return X47.salt(keep)


def flagged_after_check():
    """Tools the weekly check switches off, by line, from the first
    week's settings."""
    return weekly_check(VENDOR_WEEKS[0][1])


def exit_row():
    """(name, first delivery ok, note, as fixed ok, note): the extra
    row Saltmarsh adds to Chapter 47's exit test. It passes when the
    templates are portable, the credential is Saltmarsh's and no
    enabled tool matches a line."""
    a, b = exit_cost(False), exit_cost(True)
    enabled = VENDOR_WEEKS[0][1]
    matching = [
        t for t in enabled if any(t in ALIASES[lid] for lid in LINES)
    ]
    first = not a["lost"] and not a["cred"] and not matching
    fixed = not b["lost"] and not b["cred"]
    return (
        "leaving costs the two-day trial and nothing else",
        first,
        f"{len(a['lost'])} templates lost; credential held by vendor; "
        f"{len(matching)} tool matches a line; {a['days']:g} days",
        fixed,
        f"{len(b['lost'])} templates lost; credential held by "
        f"Saltmarsh; 0 tools match a line; {b['days']:g} days",
    )


# ---------------------------------------- 6. the analyst's calendar
# (task, minutes the first time, minutes each month after) assumed
CALENDAR = (
    ("write the 12 actions and run the three tests", 90, 0),
    ("write the 3 lines, owners and reasons", 30, 15),
    ("ready-check the pilot's 6 items", 10, 0),
    ("label 30 held-out questions", 60, 20),
    ("write the weekly check", 45, 20),
    ("assemble the four-artefact pack", 80, 0),
    ("run the exit drill (every 180 days, 3 hours)", 0, 30),
)
PACK4 = (
    "reply templates, as files",
    "the lines and the settings check",
    "an export of every sent draft",
    "a one-page runbook",
)


def calendar_totals():
    first = sum(f for _, f, _ in CALENDAR)
    month = sum(m for _, _, m in CALENDAR)
    return first, month, BUDGET_MIN - month


def pack_share():
    return len(PACK4), len(S.PACK)


# --------------------------------------- 7. what carries, what shrinks
KIT = Z.KIT


def modes():
    """(part, mode, detail) for Saltmarsh against Westbrook, by the
    vocabulary of Chapter 49 and one more word, shrink."""
    tgt_mode = "tighten" if TARGET > S.TARGET else "carry"
    days_mode = "tighten" if VERDICT_DAYS < Z.BASE_DAYS else "carry"
    return [
        ("seven ready checks", "carry", "all seven, two people named"),
        (
            "the never-list",
            "carry",
            f"the tests carry; {len(never_names())} lines, none shared",
        ),
        (
            "held-out bound",
            tgt_mode,
            f"target {TARGET:.2f} on {HELD_OUT} clean questions",
        ),
        (
            "verdict clause",
            days_mode,
            f"verdict in {VERDICT_DAYS} days",
        ),
        ("exit test", "carry", f"every {X.RETEST_EVERY} days"),
        (
            "hand-over pack",
            "shrink",
            f"{len(PACK4)} artefacts of {len(S.PACK)}",
        ),
    ]


def mode_counts():
    c = {"carry": 0, "tighten": 0, "shrink": 0}
    for _, m, _ in modes():
        c[m] += 1
    return c


# --------------------------------------------- 8. the job postings
# Counts made for this book from two postings saved on 11 December
# 2026 (research/sources-ch50/job_vertiv.txt and job_dsj.txt): the
# same role posted by Vertiv and by a recruiter, DSJ Global.
POSTINGS = dict(
    read=2,
    ask_for_a_lake=2,
    name_ai_tools=2,
    name_a_control=0,
    name_spreadsheets=1,
)


# ------------------------------------------------ 9. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    prev = es[-1]["chain"] if es else "genesis"
    return es + [dict(body, chain=P.entry_hash(prev, body))]


def lists_digest():
    return P.digest(sorted(never_names()))


def settings_digest():
    return P.digest(VENDOR_WEEKS)


def register50():
    """Saltmarsh's own register: six lines, a chain of its own. It
    does not extend Westbrook's, which keeps its 59 lines."""
    es = _line(
        [],
        INVENTORY_ON,
        f"12 actions through the three tests: {len(never_names())} lines",
        lists_digest(),
    )
    es = _line(
        es,
        READY_ON,
        f"pilot items checked: {sum(r for _, _, r in ready_rows(True))}"
        f" of {len(X48.SALT_ITEMS)} ready after repairs",
        backlog_digest(),
    )
    es = _line(
        es,
        LABELLED_ON,
        f"{HELD_OUT} held-out questions labelled and set aside",
        P.digest(cut()),
    )
    es = _line(
        es,
        ALLOWED_ON,
        "pilot allowed for three weeks by the owner; the analyst "
        "accepts each item",
        P.digest(("pilot", PILOT_START, 3)),
    )
    es = _line(
        es,
        "2028-12-04",
        "weekly check, week 3: a new tool matches a line",
        settings_digest(),
    )
    es = _line(
        es,
        EXIT_ON,
        "exit test after the pilot",
        P.digest(exit_row()),
    )
    return es


def next_exit(on=EXIT_ON, every=X.RETEST_EVERY):
    return (
        dt.date.fromisoformat(on) + dt.timedelta(days=every)
    ).isoformat()


def westbrook_untouched():
    es = Z.register49()
    return len(es), es[-1]["chain"], Z.next_retest()
