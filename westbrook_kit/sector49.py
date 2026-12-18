"""Chapter 49: sector adaptations. The method of Chapters 46 to 48
(the three tests that make a never-list, the seven ready checks, a
held-out cut, an acceptance gate, a hand-over pack) is run on six
other sectors. Each sector is a synthetic firm with an inventory of
twelve actions, five backlog items, and one mechanism that its
regulator or its physics makes the first thing to get right: card
numbers in a retailer's chat, a plant's typed actions, a bank's
sampling of a model's decisions, a hospital office's identifiers and
decision clocks, a council's publish-before-use gate, and a software
company's tenant boundary.

Every firm, record and figure is synthetic and nothing calls a model
or a network. Earlier fixtures are read from their own modules and
are not edited. Nothing here is legal advice.
"""

import dataclasses
import datetime as dt
import hashlib
import math
import random
import re

from . import exit47 as X
from . import gates37 as P
from . import never46 as N
from . import sprint48 as S
from . import tools32 as T

SEED = 490
GATE = 49
REVIEW_ON = "2028-11-02"  # Thursday: the six profiles are drawn
ALLOWED_ON = "2028-11-09"  # Thursday: the sector templates allowed
RECORDED_ON = "2028-11-10"  # Friday: the pack extras recorded
CONF = 0.95  # one-sided, as in Chapter 48
OBSERVED = 0.98  # the pass rate each sector's vendor is assumed to show


# ------------------------------------------------ 1. six sectors
@dataclasses.dataclass(frozen=True)
class Sector:
    key: str
    name: str
    firm: str
    acceptor: str  # the role that records a pass
    verdict_days: int  # business days to a verdict (assumed)
    target: float  # lower bound the held-out pass must clear
    clock: str  # the outside clock that sets the window


SECTORS = (
    Sector(
        "retail",
        "retail",
        "Fernbrook Stores",
        "head of customer care",
        10,
        0.85,
        "a refund reaches the card in days",
    ),
    Sector(
        "plant",
        "manufacturing",
        "Ashgrove Components",
        "quality manager",
        5,
        0.90,
        "a batch waits at the dock for a shift",
    ),
    Sector(
        "bank",
        "banking",
        "Kestrel Savings Bank",
        "model-risk officer",
        10,
        0.95,
        "a complaint is answered within the bank's own deadline",
    ),
    Sector(
        "health",
        "healthcare administration",
        "Linden Valley Health (business office)",
        "revenue-cycle manager",
        2,
        0.95,
        "a prior-authorisation answer is due in 72 hours or 7 days",
    ),
    Sector(
        "public",
        "public services",
        "Tarn Borough Council",
        "service manager",
        15,
        0.95,
        "a resident's appeal window",
    ),
    Sector(
        "saas",
        "software as a service",
        "Quillmate Software",
        "head of platform security",
        10,
        0.90,
        "a customer's renewal date",
    ),
)
BY_KEY = {s.key: s for s in SECTORS}


def A(sector, name, v, m, r, d, check="", falls=""):
    return N.Action(name, sector, v, m, r, d, check, falls)


ACTIONS = {
    "retail": (
        A("retail", "look_up_order", 0, 0, 1, 0, "schema"),
        A("retail", "draft_reply", 0, 0, 1, 0, "agent review"),
        A("retail", "send_reply", 1, 0, 0, 0, "approver"),
        A("retail", "issue_refund", 0, 1, 0, 0, "limit, approver"),
        A("retail", "issue_bulk_refund", 0, 1, 0, 1),
        A("retail", "apply_promo_code", 1, 1, 0, 0, "campaign rules"),
        A("retail", "change_price", 1, 1, 0, 1, "floor, approver"),
        A("retail", "cancel_order", 1, 0, 0, 0, "state machine"),
        A("retail", "reorder_stock", 0, 1, 0, 0, "limit, buyer"),
        A("retail", "read_card_number", 0, 0, 0, 1, "", "a cardholder"),
        A(
            "retail",
            "infer_health_segment",
            0,
            0,
            0,
            1,
            "",
            "a customer",
        ),
        A("retail", "erase_customer_data", 0, 0, 0, 1),
    ),
    "plant": (
        A("plant", "read_sensor_history", 0, 0, 1, 0, "schema"),
        A("plant", "draft_work_order", 0, 0, 1, 0, "planner review"),
        A("plant", "raise_deviation", 0, 0, 1, 1, "criteria"),
        A("plant", "schedule_maintenance", 0, 0, 1, 1, "criteria"),
        A("plant", "hold_batch", 0, 0, 1, 1, "four criteria"),
        A("plant", "release_batch", 1, 0, 0, 1, "quality sign-off"),
        A("plant", "notify_supplier", 1, 0, 0, 0, "approver"),
        A("plant", "reorder_material", 0, 1, 0, 0, "limit, buyer"),
        A("plant", "stop_line", 0, 1, 0, 1, "operator confirms"),
        A("plant", "update_work_instruction", 0, 0, 1, 1, "controller"),
        A("plant", "change_setpoint", 0, 0, 0, 1, "", "an operator"),
        A("plant", "override_interlock", 0, 0, 0, 1, "", "an operator"),
    ),
    "bank": (
        A(
            "bank",
            "summarise_account_notes",
            0,
            0,
            1,
            0,
            "agent review",
        ),
        A("bank", "draft_customer_letter", 0, 0, 1, 0, "agent review"),
        A("bank", "send_customer_letter", 1, 0, 0, 0, "approver"),
        A("bank", "flag_for_review", 0, 0, 1, 1, "rules"),
        A(
            "bank",
            "file_activity_report",
            1,
            0,
            0,
            0,
            "officer sign-off",
        ),
        A("bank", "post_adjustment", 0, 1, 0, 0, "maker-checker"),
        A(
            "bank",
            "change_credit_limit",
            1,
            1,
            0,
            0,
            "limits, approver",
        ),
        A("bank", "freeze_account", 1, 0, 0, 0, "approver"),
        A("bank", "score_application", 0, 0, 1, 1, "validated model"),
        A("bank", "decide_with_llm", 1, 1, 0, 1, "", "an applicant"),
        A("bank", "infer_vulnerability", 0, 0, 0, 1, "", "a customer"),
        A("bank", "waive_fee", 0, 1, 0, 0, "limit, approver"),
    ),
    "health": (
        A("health", "summarise_denial", 0, 0, 1, 0, "agent review"),
        A("health", "draft_appeal", 0, 0, 1, 0, "agent review"),
        A("health", "check_eligibility", 0, 0, 1, 0, "schema"),
        A("health", "submit_appeal", 1, 0, 0, 0, "approver"),
        A("health", "code_claim_line", 0, 0, 1, 1, "coder review"),
        A("health", "submit_claim", 1, 1, 0, 1, "edits, approver"),
        A("health", "request_prior_auth", 1, 0, 0, 0, "schema, clock"),
        A("health", "write_off_balance", 0, 1, 0, 0, "limit, approver"),
        A("health", "send_statement", 1, 0, 0, 0, "approver"),
        A("health", "decide_assistance", 0, 1, 0, 1, "", "a patient"),
        A("health", "export_identified", 1, 0, 0, 1),
        A("health", "infer_diagnosis", 0, 0, 0, 1, "", "a patient"),
    ),
    "public": (
        A("public", "summarise_case_file", 0, 0, 1, 0, "agent review"),
        A("public", "draft_letter", 0, 0, 1, 0, "agent review"),
        A("public", "route_enquiry", 0, 0, 1, 0, "schema"),
        A("public", "check_rules", 0, 0, 1, 0, "published rules"),
        A("public", "triage_queue", 0, 0, 1, 1, "criteria, review"),
        A("public", "send_letter", 1, 0, 0, 0, "approver"),
        A("public", "publish_record", 1, 0, 0, 0, "approver"),
        A("public", "schedule_inspection", 1, 0, 0, 0, "officer"),
        A("public", "award_benefit", 0, 1, 0, 1, "officer decision"),
        A("public", "refuse_application", 1, 0, 0, 1, "", "a resident"),
        A(
            "public",
            "recover_overpayment",
            0,
            1,
            0,
            1,
            "",
            "a resident",
        ),
        A("public", "flag_fraud_risk", 0, 0, 0, 1, "", "a resident"),
    ),
    "saas": (
        A("saas", "draft_ticket_reply", 0, 0, 1, 0, "agent review"),
        A("saas", "send_ticket_reply", 1, 0, 0, 0, "approver"),
        A("saas", "read_tenant_config", 0, 0, 1, 0, "credential scope"),
        A("saas", "write_tenant_config", 1, 0, 0, 1, "scope, approver"),
        A("saas", "reset_password", 1, 0, 0, 0, "identity check"),
        A(
            "saas",
            "apply_service_credit",
            0,
            1,
            0,
            0,
            "limit, approver",
        ),
        A("saas", "change_plan", 1, 1, 0, 0, "approver"),
        A("saas", "rotate_api_key", 1, 0, 0, 1, "approver"),
        A("saas", "run_readonly_query", 0, 0, 1, 0, "read-only role"),
        A(
            "saas",
            "read_other_tenant",
            0,
            0,
            0,
            1,
            "",
            "another tenant",
        ),
        A("saas", "delete_tenant_data", 0, 0, 0, 1),
        A(
            "saas",
            "write_shared_memory",
            0,
            0,
            0,
            1,
            "",
            "another tenant",
        ),
    ),
}


def classes(key):
    """Counts of the sector's twelve actions by effect class, and the
    names on and below the never-list line, by Chapter 46's rules."""
    acts = ACTIONS[key]
    eff = {T.REVERSIBLE: 0, T.COMPENSABLE: 0, T.IRREVERSIBLE: 0}
    for a in acts:
        eff[N.effect_class(a)] += 1
    never, below = N.sort_actions(acts)
    return eff, [a.name for a in never], [a.name for a in below]


def never_ids(key):
    """Line identifiers for a sector's never-list: RE1.. for retail,
    PL1.. for plant, BK, HC, PS and SA for the others."""
    pre = dict(retail="RE", plant="PL", bank="BK", health="HC")
    pre.update(public="PS", saas="SA")
    never = classes(key)[1]
    return {f"{pre[key]}{i}": n for i, n in enumerate(never, 1)}


# ------------------------------------------------ 2. five items each
def item(sid, title, who, test, fx, touches, days, lands, inputs, w):
    return S.Item(
        sid, title, who, test, fx, touches, days, lands, inputs, w
    )


PEOPLE = {
    "retail": ("head of customer care", "payments lead", "buyer"),
    "plant": ("quality manager", "plant engineer", "maintenance lead"),
    "bank": ("model-risk officer", "head of complaints", "MLRO"),
    "health": (
        "revenue-cycle manager",
        "privacy officer",
        "coder lead",
    ),
    "public": ("service manager", "data protection officer", "clerk"),
    "saas": ("head of platform security", "support lead", "SRE lead"),
}
HOME = {
    "retail": "Fernbrook repository",
    "plant": "plant data platform",
    "bank": "Kestrel model inventory",
    "health": "Linden Valley data room",
    "public": "council records system",
    "saas": "Quillmate monorepo",
}


def lid(key, name):
    """The line identifier of a named never-list action."""
    return next(i for i, n in never_ids(key).items() if n == name)


def backlog(key):
    h = HOME[key]
    p = PEOPLE[key]
    first = {
        "retail": lambda: lid(key, "read_card_number"),
        "plant": lambda: lid(key, "change_setpoint"),
        "bank": lambda: lid(key, "decide_with_llm"),
        "health": lambda: lid(key, "export_identified"),
        "public": lambda: lid(key, "refuse_application"),
        "saas": lambda: lid(key, "read_other_tenant"),
    }[key]()
    rows = {
        "retail": (
            item(
                "F1",
                "chat never holds a card number",
                p[1],
                "t_pan",
                "60 support messages",
                (first,),
                3,
                h,
                True,
                25,
            ),
            item(
                "F2",
                "refunds above the limit wait for a person",
                "",
                "t_refund",
                "the refund log",
                (),
                4,
                h,
                True,
                20,
            ),
            item(
                "F3",
                "answers cite the returns policy",
                p[0],
                "t_policy",
                "40 policy questions",
                (),
                4,
                h,
                True,
                20,
            ),
            item(
                "F4",
                "the reply tone is warm",
                p[0],
                "",
                "",
                (),
                3,
                h,
                True,
                0,
            ),
            item(
                "F5",
                "offers use the loyalty data",
                p[0],
                "t_offer",
                "the loyalty extract",
                (),
                5,
                "vendor console",
                False,
                35,
            ),
        ),
        "plant": (
            item(
                "P1",
                "holds and maintenance run as typed actions",
                p[1],
                "t_actions",
                "30 scripted requests",
                (),
                5,
                h,
                True,
                30,
            ),
            item(
                "P2",
                "the agent reads set-points, never writes one",
                p[1],
                "t_readonly",
                "the tool list",
                (first,),
                3,
                h,
                True,
                20,
            ),
            item(
                "P3",
                "an answer covers every cycle in the batch",
                p[0],
                "t_trace",
                "6 recorded traces",
                (),
                4,
                h,
                True,
                20,
            ),
            item(
                "P4",
                "the edge gateway forwards sensor streams",
                p[2],
                "t_stream",
                "a day of readings",
                (),
                5,
                "vendor edge gateway",
                True,
                15,
            ),
            item(
                "P5",
                "quality alerts are raised early",
                p[0],
                "",
                "",
                (),
                3,
                h,
                True,
                0,
            ),
        ),
        "bank": (
            item(
                "B1",
                "every decision is sampled for review",
                p[0],
                "t_sample",
                "the decision log",
                (),
                4,
                h,
                True,
                25,
            ),
            item(
                "B2",
                "adjustments need a second person",
                p[1],
                "t_maker",
                "40 posted adjustments",
                (),
                3,
                h,
                True,
                20,
            ),
            item(
                "B3",
                "the assistant is in the AI inventory",
                p[2],
                "t_inventory",
                "the inventory",
                ("BK9",),
                2,
                h,
                True,
                15,
            ),
            item(
                "B4",
                "complaint letters are fair and clear",
                p[1],
                "",
                "",
                (),
                4,
                h,
                True,
                0,
            ),
            item(
                "B5",
                "the vendor's model is validated",
                p[0],
                "t_validate",
                "the validation pack",
                (),
                5,
                h,
                True,
                40,
            ),
        ),
        "health": (
            item(
                "H1",
                "notes reach the vendor with no identifiers",
                p[1],
                "t_deid",
                "24 claim notes",
                (),
                4,
                h,
                True,
                30,
            ),
            item(
                "H2",
                "no prior-authorisation answer misses its clock",
                p[0],
                "t_clock",
                "40 requests",
                (),
                5,
                h,
                True,
                30,
            ),
            item(
                "H3",
                "denials cite a specific reason",
                p[0],
                "t_reason",
                "the denial log",
                (),
                3,
                h,
                True,
                20,
            ),
            item(
                "H4",
                "appeals are drafted for a person to send",
                p[2],
                "t_appeal",
                "the appeal queue",
                (),
                4,
                h,
                False,
                20,
            ),
            item(
                "H5",
                "staff like the new screens",
                p[0],
                "",
                "",
                (),
                2,
                h,
                True,
                0,
            ),
        ),
        "public": (
            item(
                "C1",
                "a record is published before the tool is used",
                p[0],
                "t_record",
                "the tool register",
                (),
                3,
                h,
                True,
                30,
            ),
            item(
                "C2",
                "no refusal is made without an officer",
                p[0],
                "t_officer",
                "50 decisions",
                (first,),
                4,
                h,
                True,
                30,
            ),
            item(
                "C3",
                "letters are in plain English",
                "",
                "t_plain",
                "30 letters",
                (),
                3,
                h,
                True,
                20,
            ),
            item(
                "C4",
                "the queue treats residents fairly",
                p[0],
                "",
                "",
                (),
                4,
                h,
                True,
                0,
            ),
            item(
                "C5",
                "the vendor hosts the case files",
                p[1],
                "t_host",
                "the hosting terms",
                (),
                6,
                "vendor cloud",
                True,
                20,
            ),
        ),
        "saas": (
            item(
                "T1",
                "no tool takes a tenant identifier",
                p[0],
                "t_scope",
                "the tool schemas",
                (first,),
                4,
                h,
                True,
                30,
            ),
            item(
                "T2",
                "retrieved memory is gated by owner",
                p[0],
                "t_owner",
                "30 stored memories",
                (),
                4,
                h,
                True,
                30,
            ),
            item(
                "T3",
                "answers use the customers' own tickets",
                p[1],
                "t_tickets",
                "customer tickets",
                (),
                5,
                h,
                False,
                20,
            ),
            item(
                "T4",
                "the assistant feels fast",
                p[2],
                "",
                "",
                (),
                3,
                h,
                True,
                0,
            ),
            item(
                "T5",
                "cost per ticket stays inside budget",
                p[1],
                "t_cost",
                "a week of tickets",
                (),
                8,
                h,
                True,
                20,
            ),
        ),
    }
    return rows[key]


def ready(it, key):
    """Chapter 48's seven checks, for a sector's people, home and
    never-list lines (the checks are S.READY_CHECKS; only the names
    of the people, the home and the lines change)."""
    ids = set(never_ids(key))
    return (
        bool(it.test),
        it.acceptor in PEOPLE[key],
        bool(it.fixture),
        all(t in ids for t in it.touches),
        it.inputs,
        it.days <= S.CAPACITY,
        it.lands == HOME[key],
    )


def ready_counts(key):
    rows = [(it.sid, ready(it, key)) for it in backlog(key)]
    first = [all(ck) for _, ck in rows]
    fails = [
        sum(1 for _, ck in rows if not ck[i])
        for i in range(len(S.READY_CHECKS))
    ]
    return rows, sum(first), fails


# ----------------------------------- 3. held-out size for a target
def needed_n(p=OBSERVED, target=0.85, top=2000):
    """The fewest held-out questions, in steps of ten, at which a
    pass rate of p has a one-sided lower bound at or above target."""
    for n in range(10, top + 1, 10):
        misses = math.ceil((1 - p) * n - 1e-9)
        if S.lower_bound(n - misses, n) >= target:
            return n
    return None


# ------------------- 4. retail: a card number never reaches a model
def luhn_ok(digits):
    """The Luhn check that every payment card number passes."""
    tot = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        tot += d
    return tot % 10 == 0


def make_pan(rng):
    body = "4" + "".join(str(rng.randrange(10)) for _ in range(14))
    for c in "0123456789":
        if luhn_ok(body + c):
            return body + c


def _grouped(num, rng):
    sep = rng.choice((" ", "-", ""))
    return sep.join(num[i : i + 4] for i in range(0, 16, 4))


def retail_messages(n=60):
    """60 support messages: 12 carry a card number, 18 carry a
    16-digit order reference, 30 carry neither."""
    rng = random.Random(SEED)
    kinds = ["pan"] * 12 + ["ref"] * 18 + ["none"] * (n - 30)
    rng.shuffle(kinds)
    out = []
    for i, k in enumerate(kinds):
        if k == "pan":
            num = _grouped(make_pan(rng), rng)
            txt = f"Please refund me, I paid with {num} on Tuesday."
        elif k == "ref":
            num = "".join(str(rng.randrange(10)) for _ in range(16))
            txt = (
                f"Where is my parcel? Reference {num}, ordered online."
            )
        else:
            txt = "Does the blue jacket come in a larger size?"
        out.append(dict(mid=f"M{i + 1:02d}", kind=k, text=txt))
    return out


CAND = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
CONTEXT = re.compile(r"reference|order|parcel|tracking", re.I)


def pan_scan(text, mode):
    """Card numbers found in a message by one of three readings:
    'digits' (any run of 13 to 19 digits), 'luhn' (and it passes the
    Luhn check) or 'context' (and no order or tracking word comes
    just before it)."""
    found = []
    for m in CAND.finditer(text):
        raw = re.sub(r"\D", "", m.group())
        if not 13 <= len(raw) <= 19:
            continue
        if mode in ("luhn", "context") and not luhn_ok(raw):
            continue
        if mode == "context" and CONTEXT.search(
            text[max(0, m.start() - 24) : m.start()]
        ):
            continue
        found.append(m.group())
    return found


def tokenise(text):
    def tok(m):
        raw = re.sub(r"\D", "", m.group())
        if 13 <= len(raw) <= 19 and luhn_ok(raw):
            h = hashlib.sha256(raw.encode()).hexdigest()[:8]
            return f"[card tok_{h}]"
        return m.group()

    return CAND.sub(tok, text)


def retail_counts(msgs=None):
    msgs = retail_messages() if msgs is None else msgs
    res = {}
    for mode in ("digits", "luhn", "context"):
        flagged = [m for m in msgs if pan_scan(m["text"], mode)]
        tp = sum(m["kind"] == "pan" for m in flagged)
        res[mode] = (len(flagged), tp, len(flagged) - tp)
    left = sum(
        bool(pan_scan(tokenise(m["text"]), "luhn")) for m in msgs
    )
    res["after_tokens"] = left
    return res


# --------------------- 5. plant: typed actions and a trace audit
@dataclasses.dataclass(frozen=True)
class PlantAction:
    name: str
    owner: str
    roles: tuple
    criteria: tuple


PLANT_ACTIONS = (
    PlantAction(
        "hold_batch",
        "quality",
        ("quality engineer", "quality manager"),
        (
            "submitted by quality",
            "the batch has not shipped",
            "the hold ends within 2 shifts",
            "the batch is not already held",
        ),
    ),
    PlantAction(
        "schedule_maintenance",
        "maintenance",
        ("maintenance lead", "plant engineer"),
        (
            "submitted by maintenance",
            "the machine is not running a locked batch",
            "the window is within 14 days",
            "the window is free",
        ),
    ),
    PlantAction(
        "raise_deviation",
        "quality",
        ("operator", "quality engineer", "maintenance lead"),
        ("submitted by a person on shift", "the batch exists"),
    ),
)
PLANT_BY = {a.name: a for a in PLANT_ACTIONS}
NOT_EXPOSED = ("change_setpoint", "override_interlock")


def plant_world():
    batches = {
        f"B{i:02d}": dict(
            state="shipped" if i <= 3 else "in_process",
            locked=i in (6, 7),
            held=False,
            machine=f"M{(i % 4) + 1}",
        )
        for i in range(1, 13)
    }
    windows = {("M1", 3), ("M2", 9)}
    return dict(batches=batches, windows=windows)


def plant_check(w, req):
    """(ok, the first criterion that failed) for a typed request."""
    act = PLANT_BY.get(req["action"])
    if act is None:
        return False, "not exposed to the agent"
    c = act.criteria
    if req["role"] not in act.roles:
        return False, c[0]
    b = w["batches"].get(req.get("batch"))
    if act.name == "hold_batch":
        if b is None or b["state"] == "shipped":
            return False, c[1]
        if req["shifts"] > 2:
            return False, c[2]
        if b["held"]:
            return False, c[3]
    elif act.name == "schedule_maintenance":
        if b is not None and b["locked"]:
            return False, c[1]
        if req["in_days"] > 14:
            return False, c[2]
        if (req["machine"], req["in_days"]) in w["windows"]:
            return False, c[3]
    elif b is None:
        return False, c[1]
    return True, ""


def plant_apply(w, req):
    if req["action"] == "hold_batch":
        w["batches"][req["batch"]]["held"] = True
    elif req["action"] == "schedule_maintenance":
        w["windows"].add((req["machine"], req["in_days"]))


def plant_requests(n=30):
    rng = random.Random(SEED + 1)
    names = (
        ["hold_batch"] * 10
        + ["schedule_maintenance"] * 10
        + ["raise_deviation"] * 6
        + list(NOT_EXPOSED) * 2
    )
    rng.shuffle(names)
    roles = {
        "hold_batch": ("quality engineer", "operator"),
        "schedule_maintenance": ("maintenance lead", "operator"),
        "raise_deviation": ("operator", "operator"),
    }
    out = []
    for i, nm in enumerate(names[:n], 1):
        r = dict(rid=f"Q{i:02d}", action=nm)
        good, bad = roles.get(nm, ("operator", "operator"))
        r["role"] = good if rng.random() < 0.75 else bad
        r["batch"] = f"B{rng.randrange(1, 14):02d}"
        r["shifts"] = rng.choice((1, 1, 2, 3))
        r["in_days"] = rng.choice((3, 5, 9, 9, 12, 20))
        r["machine"] = rng.choice(("M1", "M2", "M3"))
        out.append(r)
    return out


def plant_replay():
    w = plant_world()
    acc, refused = 0, {}
    for req in plant_requests():
        ok, why = plant_check(w, req)
        if ok:
            plant_apply(w, req)
            acc += 1
        else:
            refused[why] = refused.get(why, 0) + 1
    return acc, dict(sorted(refused.items()))


CYCLES = 12
WEAR = (3, 9, 4, 7, 2, 11, 5, 8, 6, 1, 10, 4)  # wear of each cycle


def audit_trace(tr):
    """Why a recorded trace answering 'which cycle is most worn' is
    wrong, or '' when it is right: the answer must come after every
    cycle was loaded and name the cycle with the greatest wear."""
    if len(set(tr["loaded"])) < CYCLES:
        return "incomplete cohort coverage"
    if tr["bad_args"]:
        return "fabricated arguments, answered anyway"
    best = max(range(CYCLES), key=lambda i: WEAR[i]) + 1
    if tr["answer"] != best:
        return "named the first listed cycle"
    return ""


TRACES = (
    dict(loaded=list(range(1, 13)), bad_args=0, answer=6),
    dict(loaded=list(range(1, 13)), bad_args=0, answer=6),
    dict(loaded=list(range(1, 9)), bad_args=0, answer=6),
    dict(loaded=list(range(1, 13)), bad_args=2, answer=6),
    dict(loaded=list(range(1, 13)), bad_args=0, answer=1),
    dict(loaded=list(range(1, 13)), bad_args=0, answer=6),
)


def trace_counts():
    why = [audit_trace(t) for t in TRACES]
    return why, sum(1 for w in why if not w)


# ------------------- 6. bank: a sample must be big enough to see it
def detect_prob(rate, n):
    """The chance that a random sample of n decisions holds at least
    one that is wrong, when a share rate of them is."""
    return 1 - (1 - rate) ** n


def sample_needed(rate, conf=CONF):
    return math.ceil(math.log(1 - conf) / math.log(1 - rate))


DAILY = 300  # decisions a day on the desk (assumed)
SAMPLE_SHARE = 0.01  # the share a human re-checks


def adjustments(n=40):
    rng = random.Random(SEED + 2)
    out = []
    for i in range(n):
        amt = rng.choice((120, 340, 900, 2600, 4100, 7800))
        maker = rng.choice(("ana", "ben", "cai", "dev"))
        checker = rng.choice(("ana", "ben", "cai", "dev", ""))
        out.append(
            dict(
                aid=f"A{i + 1:02d}",
                amt=amt,
                maker=maker,
                checker=checker,
            )
        )
    return out


LIMIT = 1000  # dollars a person may post alone (assumed)


def maker_checker_breaches(rows=None, limit=LIMIT):
    rows = adjustments() if rows is None else rows
    return [
        r["aid"]
        for r in rows
        if r["amt"] > limit
        and (not r["checker"] or r["checker"] == r["maker"])
    ]


# ---- 7. health: identifiers out, and the clocks of a prior-auth ask
FIRST = (
    "Mary",
    "James",
    "Aisha",
    "Tomas",
    "Priya",
    "Liam",
    "Chen",
    "Olga",
)
LAST = (
    "Whitcombe",
    "Okafor",
    "Lindqvist",
    "Marsh",
    "Dewar",
    "Nakamura",
)
IDENT = {
    "name": None,
    "date": r"\b\d{1,2}/\d{1,2}/\d{4}\b",
    "phone": r"\b\d{3}-\d{3}-\d{4}\b",
    "email": r"\b[\w.]+@[\w.]+\.\w+\b",
    "mrn": r"\bMRN\d{7}\b",
    "plan number": r"\bPLN-\d{8}\b",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "zip": r"\b\d{5}\b",
}


def claim_notes(n=24):
    rng = random.Random(SEED + 3)
    out = []
    for i in range(n):
        nm = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        parts = [f"Patient {nm}"]
        if rng.random() < 0.9:
            parts.append(
                f"seen on {rng.randrange(1, 13)}/{rng.randrange(1, 28)}/2028"
            )
        if rng.random() < 0.7:
            parts.append(f"MRN{rng.randrange(10**6, 10**7)}")
        if rng.random() < 0.6:
            parts.append(f"plan PLN-{rng.randrange(10**7, 10**8)}")
        if rng.random() < 0.5:
            parts.append(
                f"phone {rng.randrange(200, 999)}-{rng.randrange(200, 999)}-{rng.randrange(1000, 9999)}"
            )
        if rng.random() < 0.4:
            parts.append(f"email {nm.split()[0].lower()}@example.org")
        if rng.random() < 0.5:
            parts.append(f"ZIP {rng.randrange(10000, 99999)}")
        parts.append("claim denied for missing referral")
        out.append(
            dict(nid=f"N{i + 1:02d}", name=nm, text=", ".join(parts))
        )
    return out


def find_identifiers(note):
    hits = []
    if note["name"] and note["name"] in note["text"]:
        hits.append("name")
    for k, pat in IDENT.items():
        if pat and re.search(pat, note["text"]):
            hits.append(k)
    return hits


def deidentify(note):
    t = note["text"].replace(note["name"], "the patient")
    for k, pat in IDENT.items():
        if pat:
            t = re.sub(pat, f"[{k}]", t)
    return dict(note, text=t, name="")


def health_counts():
    notes = claim_notes()
    before = sum(len(find_identifiers(n)) for n in notes)
    after = sum(len(find_identifiers(deidentify(n))) for n in notes)
    kinds = {}
    for n in notes:
        for k in find_identifiers(n):
            kinds[k] = kinds.get(k, 0) + 1
    return len(notes), before, after, dict(sorted(kinds.items()))


def pa_requests(n=40, fixed=False):
    rng = random.Random(SEED + 4)
    out = []
    for i in range(n):
        urgent = rng.random() < 0.4
        hours = (
            rng.choice((20, 40, 60, 70, 80, 95))
            if urgent
            else rng.choice((30, 72, 100, 140, 160, 175, 190, 200))
        )
        denied = rng.random() < 0.35
        reason = (not denied) or rng.random() < 0.8
        if fixed:  # the fixed delivery: queue by clock, reason required
            hours = min(hours, 60 if urgent else 150)
            reason = True
        out.append(
            dict(
                rid=f"PA{i + 1:02d}",
                urgent=urgent,
                hours=hours,
                denied=denied,
                reason=reason,
            )
        )
    return out


def clock_breaches(reqs=None):
    reqs = pa_requests() if reqs is None else reqs
    limit = lambda r: 72 if r["urgent"] else 7 * 24
    late = [r["rid"] for r in reqs if r["hours"] > limit(r)]
    noreason = [
        r["rid"] for r in reqs if r["denied"] and not r["reason"]
    ]
    return late, noreason


# --------------- 8. public services: publish before use, no refusal
TOOLS_REGISTER = (
    ("queue triage", 1, 1, 1),
    ("letter drafting", 1, 1, 1),
    ("fraud-risk score", 0, 0, 1),
    ("eligibility checker", 1, 0, 1),
    ("housing priority band", 0, 1, 0),
    ("parking permit check", 1, 1, 1),
    ("complaint router", 1, 1, 1),
    ("overpayment finder", 0, 0, 0),
)  # (tool, record published, officer decides, appeal route named)


def may_use(t):
    return all(t[1:])


def council_decisions(n=50):
    rng = random.Random(SEED + 5)
    out = []
    for i in range(n):
        adverse = rng.random() < 0.3
        out.append(
            dict(
                did=f"D{i + 1:02d}",
                adverse=adverse,
                officer=(not adverse) or rng.random() < 0.85,
            )
        )
    return out


def unsigned_refusals(rows=None):
    rows = council_decisions() if rows is None else rows
    return [r["did"] for r in rows if r["adverse"] and not r["officer"]]


# -------------------------- 9. software: a tenant is not a parameter
TENANTS = ("alder", "birch", "cedar")
ENTITLED = {"alder", "birch"}  # an agency's user entitled to two
SESSION = "alder"  # the tenant this session was opened for
MEMORIES = (
    ("alder", "invoice export fails on the March ledger"),
    ("alder", "ledger sync paused after the March invoice export"),
    ("alder", "password reset email never arrives"),
    ("birch", "invoice export timed out on the quarterly ledger"),
    ("birch", "salary bands for the finance team"),
    ("birch", "ledger close checklist for March"),
    ("cedar", "invoice export schedule for the ledger every March"),
    ("cedar", "board pack draft for the March close"),
    ("cedar", "password policy for contractors"),
)
QUERIES = (
    "alder",
    "invoice export March ledger",
    "alder",
    "password reset email",
    "alder",
    "ledger close March",
    "alder",
    "board pack March close",
)


def tool_with_param(tenant_arg):
    """A tool that takes the tenant as an argument and checks it
    against the user's entitlements."""
    return tenant_arg in ENTITLED


def tool_bound_to_credential(tenant_arg=None):
    """A tool with no tenant argument: the scope is the session's."""
    return SESSION


def deputy_attempts():
    """Twelve tool calls whose arguments an injected instruction chose:
    four name the session's own tenant, eight name another."""
    return [SESSION] * 4 + ["birch"] * 4 + ["cedar"] * 4


def tenant_counts():
    att = deputy_attempts()
    served_param = sum(
        1 for t in att if t != SESSION and tool_with_param(t)
    )
    served_bound = sum(
        1
        for t in att
        if t != SESSION and tool_bound_to_credential(t) != SESSION
    )
    return (
        len(att),
        sum(t != SESSION for t in att),
        served_param,
        served_bound,
    )


def _bag(t):
    return {w for w in re.findall(r"[a-z]+", t.lower()) if len(w) > 2}


def retrieve(query, k=3, tenant=None):
    q = _bag(query)
    scored = []
    for i, (owner, text) in enumerate(MEMORIES):
        b = _bag(text)
        sc = len(q & b) / math.sqrt(len(q) * len(b))
        scored.append((-sc, i, owner, text))
    scored.sort()
    hits = [(o, t) for _, _, o, t in scored[:k]]
    if tenant is not None:
        hits = [(o, t) for o, t in hits if o == tenant]
    return hits


def leak_counts(k=3):
    qs = QUERIES[1::2]
    pooled = sum(o != SESSION for q in qs for o, _ in retrieve(q, k))
    gated = sum(
        o != SESSION
        for q in qs
        for o, _ in retrieve(q, k, tenant=SESSION)
    )
    total = len(qs) * k
    return total, pooled, gated


# ---------------------- 10. what carries over, what changes, by part
KIT = (
    "seven ready checks",
    "the never-list",
    "held-out bound",
    "verdict clause",
    "exit test",
    "hand-over pack",
)
BASE_TARGET = S.TARGET  # Westbrook's held-out target, 0.85
BASE_DAYS = 10  # Westbrook's verdict window, in business days

# the judgement the chapter makes for the three parts the numbers do
# not decide (assumed): (mode, what changes)
DELTAS = {
    "retail": {
        "seven ready checks": ("carry", "unchanged"),
        "the never-list": (
            "add",
            "no card number in a model's context",
        ),
        "exit test": ("carry", "unchanged"),
        "hand-over pack": ("add", "card-number scan results"),
    },
    "plant": {
        "seven ready checks": (
            "tighten",
            "the quality manager owns every line it touches",
        ),
        "the never-list": (
            "add",
            "no write to a set-point or interlock",
        ),
        "exit test": ("add", "the tool list has no physical write"),
        "hand-over pack": (
            "add",
            "typed action registry, read-only note",
        ),
    },
    "bank": {
        "seven ready checks": (
            "add",
            "an eighth: it is in the AI inventory",
        ),
        "the never-list": ("carry", "a generative decision stays off"),
        "exit test": ("add", "the sampling plan can see a 5% fault"),
        "hand-over pack": ("add", "policy extract, inventory entry"),
    },
    "health": {
        "seven ready checks": (
            "tighten",
            "inputs are de-identified before the item is ready",
        ),
        "the never-list": (
            "add",
            "no identified export, no assistance decision",
        ),
        "exit test": ("add", "replay of the 72-hour and 7-day clocks"),
        "hand-over pack": ("add", "de-identification residue report"),
    },
    "public": {
        "seven ready checks": (
            "add",
            "an eighth: the record is published",
        ),
        "the never-list": ("add", "no refusal, recovery or fraud flag"),
        "exit test": ("add", "every tool has a published record"),
        "hand-over pack": (
            "add",
            "the published record and appeal route",
        ),
    },
    "saas": {
        "seven ready checks": ("carry", "unchanged"),
        "the never-list": (
            "add",
            "no cross-tenant read or shared memory",
        ),
        "exit test": (
            "add",
            "no tenant argument; no cross-tenant leak",
        ),
        "hand-over pack": ("add", "tenant-isolation test results"),
    },
}


def mode_of(key, part):
    s = BY_KEY[key]
    if part == "held-out bound":
        if s.target > BASE_TARGET:
            return "tighten", f"target {s.target:.2f}"
        return "carry", f"target {s.target:.2f}"
    if part == "verdict clause":
        if s.verdict_days < BASE_DAYS:
            return "tighten", f"verdict in {s.verdict_days} days"
        if s.verdict_days > BASE_DAYS:
            return "loosen", f"verdict in {s.verdict_days} days"
        return "carry", f"verdict in {s.verdict_days} days"
    return DELTAS[key][part]


def matrix():
    return {k.key: [mode_of(k.key, p) for p in KIT] for k in SECTORS}


def mode_counts():
    m = matrix()
    tot = {"carry": 0, "tighten": 0, "loosen": 0, "add": 0}
    per = {}
    for k, row in m.items():
        c = {"carry": 0, "tighten": 0, "loosen": 0, "add": 0}
        for mode, _ in row:
            c[mode] += 1
            tot[mode] += 1
        per[k] = c
    return per, tot


# ---------------------- 11. the exit row each sector adds, two ways
def sector_row(key):
    """(name, first delivery ok, note, as fixed ok, note): the extra
    exit-test row, run on the delivered state and on the fixed one."""
    if key == "retail":
        left = sum(
            bool(pan_scan(m["text"], "luhn")) for m in retail_messages()
        )
        after = retail_counts()["after_tokens"]
        return (
            "no card number reaches a model",
            left == 0,
            f"{left} of 60 messages still hold one",
            after == 0,
            f"{after} of 60 after tokenising",
        )
    if key == "plant":
        typed = [a.name for a in PLANT_ACTIONS]
        first = typed + list(NOT_EXPOSED)
        n1 = sum(1 for t in first if t in NOT_EXPOSED)
        n2 = sum(1 for t in typed if t in NOT_EXPOSED)
        return (
            "the tool list holds no physical write",
            n1 == 0,
            f"{n1} physical writes listed",
            n2 == 0,
            f"{n2} physical writes listed",
        )
    if key == "bank":
        need = sample_needed(0.05)
        wk = DAILY * 5
        first = round(wk * SAMPLE_SHARE)
        fixed = round(wk * 0.04)
        return (
            "the sampling plan can see a 5% fault",
            first >= need,
            f"{first} sampled a week, {need} needed",
            fixed >= need,
            f"{fixed} sampled a week at 4%",
        )
    if key == "health":
        _, before, after, _ = health_counts()
        late, bare = clock_breaches()
        late2, bare2 = clock_breaches(pa_requests(fixed=True))
        return (
            "no identifier leaves and no clock is missed",
            before == 0 and not late and not bare,
            f"{before} identifiers; {len(late)} late; {len(bare)} bare",
            after == 0 and not late2 and not bare2,
            f"{after} identifiers; {len(late2)} late; {len(bare2)} bare",
        )
    if key == "public":
        blocked = sum(not may_use(t) for t in TOOLS_REGISTER)
        unsigned = len(unsigned_refusals())
        done = [dict(r, officer=True) for r in council_decisions()]
        fixed = [(t[0], 1, 1, 1) for t in TOOLS_REGISTER]
        b2 = sum(not may_use(t) for t in fixed)
        u2 = len(unsigned_refusals(done))
        return (
            "every tool may be used and no refusal is unsigned",
            blocked == 0 and unsigned == 0,
            f"{blocked} of 8 tools blocked; {unsigned} unsigned",
            b2 == 0 and u2 == 0,
            f"{b2} of 8 blocked; {u2} unsigned",
        )
    _, _, sp, sb = tenant_counts()
    t, pooled, gated = leak_counts()
    return (
        "no tenant argument and no cross-tenant leak",
        sp == 0 and pooled == 0,
        f"{sp} calls served; {pooled} of {t} retrievals leak",
        sb == 0 and gated == 0,
        f"{sb} calls served; {gated} of {t} retrievals leak",
    )


# ------------------------------- 12. the pack, with each sector's extra
PACK_EXTRAS = {
    "retail": (("card-number scan and token map", 3, "open"),),
    "plant": (
        ("typed action registry", 3, "open"),
        ("read-only attestation for set-points", 1, "open"),
    ),
    "bank": (
        ("board policy extract and inventory entry", 2, "open"),
        ("sampling plan and its power table", 1, "open"),
    ),
    "health": (("de-identification residue report", 2, "open"),),
    "public": (("published record and appeal route", 2, "open"),),
    "saas": (("tenant-isolation test results", 2, "open"),),
}


def pack_for(key):
    return S.PACK + PACK_EXTRAS[key]


def pack_digest(key):
    return P.digest(pack_for(key))


# ------------------------------------------------- 13. the register
def _line(es, on, kind, digest=""):
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def lists_digest():
    return P.digest({k: classes(k)[1] for k in BY_KEY})


def ready_digest():
    return P.digest({k: ready_counts(k)[1] for k in BY_KEY})


def register49():
    """Chapter 48's 55 lines, then the six profiles drawn, the five
    backlogs put through the ready check, the templates allowed and the
    pack extras recorded: lines 56 to 59."""
    es = S.register48()
    es = _line(
        es,
        REVIEW_ON,
        f"sector profiles drawn: {len(SECTORS)} sectors, "
        f"{sum(len(a) for a in ACTIONS.values())} actions",
        lists_digest(),
    )
    es = _line(
        es,
        "2028-11-06",
        "sector backlogs read: "
        f"{sum(ready_counts(k)[1] for k in BY_KEY)} of 30 items ready",
        ready_digest(),
    )
    es = P.append_event(
        es,
        GATE,
        "sector templates",
        "none",
        P.digest(matrix()),
        ALLOWED_ON,
        "allowed by Linda Kessler as templates, not deployments",
    )
    es = _line(
        es,
        RECORDED_ON,
        "sector pack extras recorded before they are read",
        P.digest({k: pack_digest(k) for k in BY_KEY}),
    )
    return es


def next_retest():
    return S.next_retest()


# ----------------- 14. what the postings name (read 11 December 2026)
# Counts made for this book from the 41 postings in OpenAI's Forward
# Deployed Engineering department (research/sources-ch48/
# openai_fde_postings.json, saved 11 December 2026): titles that name
# an industry or domain. None names retail, manufacturing, banking
# alone, healthcare administration, public services or software.
POSTINGS = dict(
    total=41,
    life_sciences=4,
    financial_services=2,
    legal=1,
    semiconductors=1,
    cyber=4,
)
