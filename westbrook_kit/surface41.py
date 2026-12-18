"""Chapter 41: the surface and the brain of the claims-desk assistant.
The surface is the workbench, where a claims handler works with the
agent, and the portal, which exposes it. The brain is the catalogue,
which says which data the agent may read, and the model gateway, which
resolves the model name of a manifest, holds the credentials and
retires a model on somebody's calendar. All four are parts of the
estate, and the release discipline of Chapter 40 applies to them
unchanged: the allowlist of the catalogue and the route table of the
gateway are fields of a manifest (M4), the manifest is on the register
before it is applied, a gate reads it, and a quiet edit to either is
seen by comparing digests.

Nothing here deploys anything or calls a model. Every asset, label,
owner, route, key lifetime, retirement date, quota and review capacity
is written in configs/ch41.yaml. Earlier fixtures are read from their
own modules and are not edited.
"""

import dataclasses
import datetime as dt

from . import agenteval35 as G
from . import calibrate36 as C
from . import entitle33 as E
from . import gates37 as P
from . import release40 as R
from . import shadow38 as S
from . import tools32 as X
from . import trace39 as T

SEED = 410
GATE = 41
AUDIT_ON = "2028-06-19"  # Monday: the catalogue and the estate are read
ALLOWED_ON = "2028-06-20"  # Tuesday: the three proposals are ruled on
RECORDED_ON = "2028-06-21"  # Wednesday: M4, before the apply
ROTATION_ON = "2028-06-22"  # Thursday: the key rotation is allowed
NOTICE_ON = "2028-06-23"  # Friday: the provider's notice arrives
ROT_MIN = 11 * 60 + 10  # a rotation at 11:10, between two runs
REPLICAS = 2
LAG_MAX = 6.0  # minutes a replica takes to pick up a new key (assumed)
OVERLAP_MIN = 10  # minutes the old key stays valid (assumed)
RETIRE_MARGIN = 60  # days of life a route's model must have left
QUOTA_DAY = 40  # portal requests a person may make in a day (assumed)
REVIEW_CAP = 8  # proposals one handler reviews a day (assumed)


def u(*parts):
    return G.u(SEED, *parts)


# --------------------------------------------------------- the catalogue
@dataclasses.dataclass(frozen=True)
class Asset:
    name: str
    kind: str  # table, view, index or document set
    owner: str  # "" when nobody is in post for it
    label: str  # "" when nobody has labelled it
    version: int
    embed: str = ""  # the embedding model an index was built with
    holds: str = (
        ""  # what it really holds: found by the audit of 19 June
    )


LABELS = ("public", "internal", "customer", "personal")
EMBED_OLD = "claims-embed@2028-01"
EMBED_NEW = "claims-embed@2028-04"


def _a(*a, **k):
    return Asset(*a, **k)


CATALOGUE = (
    _a("claims", "table", "Kasia Dziedzic", "internal", 2),
    _a("loads", "table", "Ray Marchant", "internal", 1),
    _a("carriers", "table", "Kasia Dziedzic", "internal", 1),
    _a("v_carrier_ontime", "view", "Ray Marchant", "internal", 1),
    _a(
        "policy_docs_index",
        "index",
        "Carmen Figueroa",
        "internal",
        1,
        embed=EMBED_NEW,
    ),
    _a("po_load_links", "table", "Ray Marchant", "internal", 1),
    _a("edw_extract_nightly", "table", "Ray Marchant", "internal", 1),
    _a("rates", "table", "Martin Hollings", "customer", 1),
    _a("customer_accounts", "table", "Martin Hollings", "customer", 1),
    _a("payroll_extract", "table", "Martin Hollings", "personal", 1),
    _a("trace_store", "table", "Erik Lundgren", "internal", 1),
    _a("register_store", "table", "Erik Lundgren", "internal", 1),
    _a("glossary", "document set", "Kasia Dziedzic", "public", 1),
    _a("dock_photos", "document set", "Ray Marchant", "internal", 1),
    _a("voice_notes", "document set", "Ray Marchant", "personal", 1),
    _a(
        "carrier_contracts_index",
        "index",
        "Kasia Dziedzic",
        "customer",
        1,
        embed=EMBED_OLD,
    ),
    # added since 30 May with no label; two have no owner in post
    _a(
        "claims_notes",
        "table",
        "Kasia Dziedzic",
        "",
        1,
        holds="personal",
    ),
    _a(
        "claims_notes_index",
        "index",
        "Kasia Dziedzic",
        "",
        1,
        embed=EMBED_OLD,
        holds="personal",
    ),
    _a("adjuster_scratch", "table", "", "", 1, holds="personal"),
    _a("supplier_quotes_2025", "table", "", "", 1, holds="customer"),
    _a("hr_roster", "table", "", "personal", 1),
    _a("mailbox_export", "document set", "", "personal", 1),
)
BY_NAME = {a.name: a for a in CATALOGUE}
ALLOW = (
    "claims",
    "loads",
    "carriers",
    "v_carrier_ontime",
    "policy_docs_index",
)
PEOPLE = {n for n, _ in X.USERS.values()} | {
    "Carmen Figueroa",
    "Chidi Abara",
}


def truth(a):
    """What the asset really holds: its label, or what the audit found
    where there is none."""
    return a.holds or a.label


def sensitive(a):
    return truth(a) in ("customer", "personal")


def discovery():
    """The catalogue as a search: everything not labelled customer or
    personal is something the agent can find and read."""
    return [
        a for a in CATALOGUE if a.label not in ("customer", "personal")
    ]


def allowlist(names=ALLOW):
    return [BY_NAME[n] for n in names]


def catalogue_field(names=ALLOW):
    """The allowlist as a manifest field: name to label, owner, version
    and embedding model."""
    return {
        n: [BY_NAME[n].label, BY_NAME[n].owner, BY_NAME[n].version]
        + ([BY_NAME[n].embed] if BY_NAME[n].embed else [])
        for n in sorted(names)
    }


def readable(label, role):
    """Whether an agent acting for a role may read an asset that is on
    the allowlist: its label must be public or internal, or one that
    Chapter 33's grants give the role. No label is no."""
    if label in ("public", "internal"):
        return True
    return bool(label) and label in E.GRANTS.get(role, set())


def gaps():
    """The catalogue's own faults: no label, no owner in post."""
    return dict(
        unlabelled=[a.name for a in CATALOGUE if not a.label],
        orphans=[a.name for a in CATALOGUE if a.owner not in PEOPLE],
    )


# ---------------------------------------------------------- the gateway
EMBED = EMBED_NEW
ROUTES_M2 = {"claims-model": R.M2["model"], "claims-embed": EMBED}
RETIRES = {  # assumed: the provider's calendar, as the lab imagines it
    "claims-model-a@2028-02": "2028-12-31",
    "claims-model-b@2028-06": "2029-06-30",
    EMBED_OLD: "2028-10-31",
    EMBED_NEW: "2029-04-30",
}
NOTICED = {  # when the provider's notice arrived (assumed)
    "claims-model-a@2028-02": NOTICE_ON,
    EMBED_OLD: NOTICE_ON,
}


def iso(s):
    return dt.date.fromisoformat(s)


def days_left(model, on):
    """Days from a date to the retirement of a model, as far as the
    calendar knew on that date: None if no retirement was known."""
    r = RETIRES.get(model)
    if r is None or NOTICED.get(model, "0000-00-00") > on:
        return None
    return (iso(r) - iso(on)).days


def in_service(model, on, margin=0):
    """False once a known retirement is within the margin."""
    d = days_left(model, on)
    return d is None or d > margin


def resolve(routes, logical, asked_model=None):
    """What the gateway does with a request. The caller names a logical
    route; if it names a model itself it is refused, and an alias is
    refused first. Returns (status, deployment or reason)."""
    if asked_model is not None:
        if not R.pinned(asked_model):
            return 400, "alias refused: the manifest names the model"
        return 400, "the caller does not choose the model"
    if logical not in routes:
        return 404, "no such route"
    return 200, routes[logical]


def stale_after(model, margin=RETIRE_MARGIN):
    """The first date on which a route to this model fails the gate."""
    return (iso(RETIRES[model]) - dt.timedelta(days=margin)).isoformat()


# ---------------------------------------------------------- manifest M4
SURFACE = {"workbench": "wb-0.9.0", "portal": "pt-0.6.0"}
AUTHORITY41 = dict(
    R.AUTHORITY,
    catalogue="Carmen Figueroa",
    routes="Erik Lundgren",
    surface="Kasia Dziedzic",
)


def manifest41(names=ALLOW, routes=None, surface=None, base=None):
    m = dict(base or R.M2)
    cat = catalogue_field(names)
    rts = dict(routes or ROUTES_M2)
    m.update(
        catalogue=cat,
        catalogue_digest=P.digest(cat),
        routes=rts,
        routes_digest=P.digest(rts),
        surface=dict(surface or SURFACE),
    )
    return m


M4 = manifest41()
M4A = manifest41(ALLOW + ("claims_notes",))  # the handlers' request
R.NAMES.setdefault(R.mdigest(M4), "M4")
DERIVED41 = ("limits_digest", "catalogue_digest", "routes_digest")


def label_of(field, old, new):
    """The text of an allowance for a field of M4, as the register
    holds it: the proposal names the field and the digests."""
    return field, old, new


def digest_of(field, m):
    return P.digest(m[field]) if field in m else "none"


def proposals(old=None, new=None):
    """The three allowances M4 needs: (field, old, new, who)."""
    old, new = old or R.M2, new or M4
    out = []
    for f in R.changed(old, new):
        if f in DERIVED41:
            continue
        out.append(
            (f, digest_of(f, old), digest_of(f, new), AUTHORITY41[f])
        )
    return out


# ---------------------------------------------------------- the estate
DESIRED41 = {
    "workbench.policy_in_ui": False,
    "workbench.hold_control": True,
    "portal.egress": ("assistant-api",),
    "portal.quota_per_person_day": QUOTA_DAY,
    "portal.token_audience": E.ASSIST_AUD,
    "catalogue.default": "deny",
    "catalogue.edits_through": "release",
    "model_gateway.keys_held_by": "gateway",
    "model_gateway.agent_has_key": False,
    "model_gateway.key_overlap_min": OVERLAP_MIN,
    "model_gateway.routes_named_by": "manifest",
}
ACTUAL_19_JUNE = dict(
    DESIRED41,
    **{
        "portal.egress": ("assistant-api", "model-endpoint"),
        "model_gateway.key_overlap_min": 0,
        "catalogue.edits_through": "console",
    },
)


def estate41(infra=None):
    """Monday 19 June: dev, staging and shadow run M2, the manifest of
    Chapter 40's rollback, and the estate has three hand edits."""
    d = R.mdigest(R.M2)
    lanes = ("dev", "staging", "shadow")
    return R.Estate(
        running={ln: R.M2 for ln in lanes},
        recorded={ln: d for ln in lanes},
        history={ln: [d] for ln in lanes},
        store={d: R.M2},
        staged={d},
        switch="normal",
        infra=dict(ACTUAL_19_JUNE if infra is None else infra),
    )


# ---------------------------------------------------------- the gate
ROW_NAMES = (
    "lane runs the manifest this release starts from",
    "every changed field has an allowance in the register",
    "new manifest's digest recorded before the apply",
    "every allowlisted asset has a label and an owner in post",
    "no allowlisted asset has a label the agent's role may not read",
    "every table a tool reads is on the allowlist",
    "every route names a dated model with life left",
    "every allowlisted index was built with its route's embedding model",
    "the rollback target's model can still be served",
    "the estate's plan is empty",
)
ROLE = "carrier_relations"  # the role of the claims handler


def tool_tables():
    return sorted({tb for t in X.TOOLS.values() for tb in t.tables})


def rows41(est, old, new, es, on, lane="staging"):
    od, nd = R.mdigest(old), R.mdigest(new)
    run = est.running[lane]
    rows = []
    rows.append(
        (
            ROW_NAMES[0],
            R.mdigest(run) == od and est.recorded[lane] == od,
            f"running {R.NAMES.get(R.mdigest(run), R.mdigest(run))}, "
            f"recorded {R.NAMES.get(est.recorded[lane], est.recorded[lane])}",
        )
    )
    miss = [
        f
        for f, a, b, who in proposals(old, new)
        if not R.ruled(es, f, a, b, who)
    ]
    rows.append(
        (
            ROW_NAMES[1],
            not miss,
            (
                "missing: " + ", ".join(miss)
                if miss
                else "all three ruled"
            ),
        )
    )
    rec = any(e["digest"] == nd and e["recorded"] <= on for e in es)
    rows.append((ROW_NAMES[2], rec, f"digest {nd}"))
    cat = new.get("catalogue", {})
    names = list(cat)
    bad = [n for n in names if not cat[n][0] or cat[n][1] not in PEOPLE]
    rows.append(
        (
            ROW_NAMES[3],
            not bad,
            ", ".join(bad) if bad else f"{len(names)} assets",
        )
    )
    unread = [n for n in names if not readable(cat[n][0], ROLE)]
    rows.append(
        (
            ROW_NAMES[4],
            not unread,
            ", ".join(unread) if unread else f"role {ROLE}",
        )
    )
    off = [t for t in tool_tables() if t not in names]
    rows.append(
        (
            ROW_NAMES[5],
            not off,
            (
                "off the list: " + ", ".join(off)
                if off
                else f"{len(tool_tables())} tables"
            ),
        )
    )
    bads = [
        f"{k}:{v}"
        for k, v in sorted(new.get("routes", {}).items())
        if not (R.pinned(v) and in_service(v, on, RETIRE_MARGIN))
    ]
    rows.append(
        (
            ROW_NAMES[6],
            not bads,
            ", ".join(bads) if bads else "2 routes",
        )
    )
    emb = new.get("routes", {}).get("claims-embed")
    mism = [n for n in names if len(cat[n]) > 3 and cat[n][3] != emb]
    rows.append(
        (
            ROW_NAMES[7],
            not mism,
            ", ".join(mism) if mism else f"route {emb}",
        )
    )
    back = old["model"]  # the manifest a rollback would restore
    dl = days_left(back, on)
    rows.append(
        (
            ROW_NAMES[8],
            in_service(back, on, RETIRE_MARGIN),
            f"{back}: "
            + (
                "no retirement known"
                if dl is None
                else f"{dl} days left"
            ),
        )
    )
    left = R.plan(DESIRED41, est.infra)
    rows.append(
        (ROW_NAMES[9], not left, f"{len(left)} changes outstanding")
    )
    return rows


# ---------------------------------------------------------- the register
def release_line(es, on, kind, digest):
    """A line of gate 41 (Chapter 40's release_line writes gate 40)."""
    body = dict(gate=GATE, recorded=on, kind=kind, digest=digest)
    return es + [dict(body, chain=P.entry_hash(es[-1]["chain"], body))]


def register41_base():
    """Chapter 40's eighteen lines."""
    es = R.register40()
    base, cand = R.release_stream()
    _, res = R.canary(base, cand, R.M3["limits"])
    return R.close_r2(es, res[1], "tool retries")


def register41(draft=False):
    """The three allowances, M4 recorded before the apply, the key
    rotation and the provider's notice: lines 19 to 24."""
    es = register41_base()
    for f, a, b, who in proposals():
        es = P.append_event(
            es,
            GATE,
            f.split(".")[-1],
            a,
            b,
            ALLOWED_ON,
            f"allowed by {who}",
        )
    es = release_line(
        es,
        RECORDED_ON,
        "release R-3: manifest M4 (the allowlist, the routes and the "
        "surface builds added to M2), recorded before the apply",
        R.mdigest(M4),
    )
    es = P.append_event(
        es,
        GATE,
        "gateway_key",
        "k-2028-05",
        "k-2028-06",
        ROTATION_ON,
        f"allowed by Erik Lundgren, overlap {OVERLAP_MIN} minutes",
    )
    es = release_line(
        es,
        NOTICE_ON,
        "notice: claims-model-a@2028-02 retires "
        f"{RETIRES['claims-model-a@2028-02']}; the way back in M2 "
        "expires with it",
        R.mdigest(M4),
    )
    return es


# ---------------------------------------------------- key rotation
def model_calls(trs):
    """(trace, minute of the day) for each call to the model."""
    out = []
    for t in trs:
        base = R.start_minute(t)
        for k, s in enumerate(t.spans):
            if s.name.startswith("chat"):
                out.append(
                    (
                        t,
                        k,
                        base + (s.start_ms - t.root.start_ms) / 60000,
                    )
                )
    return out


def rotation_calls(trs=None, lag_max=LAG_MAX):
    """Each model call of the recorded traffic with its minute, day,
    replica and the lag its replica takes to pick up a new key."""
    if trs is None:
        trs, _ = R.release_stream()
    out = []
    for t, k, m in model_calls(trs):
        r = int(u(t.n, k, "replica") * REPLICAS)
        lag = u(t.day.toordinal(), r, "lag") * lag_max
        out.append((t.n, m, lag))
    return out


def rotation_study(overlap, lag_max=LAG_MAX, trs=None, at=ROT_MIN):
    """The rotation rehearsed on the recorded traffic of each working
    day: at `at` the new key is issued, each replica picks it up after
    a lag, and the old key stays valid for `overlap` minutes. A call
    fails if it is made with a key that is no longer valid."""
    cs = rotation_calls(trs, lag_max)
    runs, failed = set(), 0
    for n, m, lag in cs:
        if m < at + lag and not m < at + overlap and m >= at:
            failed += 1
            runs.add(n)
    return dict(
        calls=len(cs),
        in_window=sum(at <= m < at + lag_max for _, m, _ in cs),
        failed=failed,
        runs=len(runs),
    )


def rotation_grid(overlap, lag_max=LAG_MAX, step=1):
    """The share of rotation minutes between 08:00 and 16:00 at which
    at least one call of the twenty days would have failed."""
    cs = rotation_calls(None, lag_max)
    bad = tot = 0
    for at in range(8 * 60, 16 * 60, step):
        tot += 1
        bad += any(
            at <= m < at + lag and not m < at + overlap
            for _, m, lag in cs
        )
    return bad, tot


# ---------------------------------------------------- the workbench
CARD_FIELDS = ("run", "day", "decision", "reason", "figure", "release")


def decide_attrs(t):
    for s in t.spans:
        if s.name == "claims.decide":
            return s.attrs
    return {}


def card(t, held=False):
    """What the workbench shows a handler for one run. A field is None
    when the trace does not carry it."""
    at = t.root.attrs
    return dict(
        run=t.tid,
        day=t.day.isoformat(),
        decision="held" if held else t.decision,
        reason=decide_attrs(t).get("claims.reason"),
        figure=(
            None
            if "claims.check.up" not in at
            else ("fresh" if at["claims.check.up"] else "check down")
        ),
        release=at.get("claims.release"),
    )


def complete(c):
    return all(c[f] is not None for f in CARD_FIELDS)


def ask_rank(trs=None):
    """The order of reasons for review, worst first, from the share of
    proposals each reason sent to a person that the review found wrong,
    read on the four shadow weeks and not on the release weeks."""
    trs = T.traces() if trs is None else trs
    tot, bad = {}, {}
    for t in trs:
        if t.decision != C.ASK:
            continue
        r = decide_attrs(t)["claims.reason"]
        tot[r] = tot.get(r, 0) + 1
        bad[r] = bad.get(r, 0) + (not t.good)
    share = {r: bad[r] / tot[r] for r in tot}
    return sorted(share, key=lambda r: -share[r]), share


def queue_order(asks, how, rank):
    if how == "fifo":
        return sorted(asks, key=lambda t: t.n)
    if how == "confidence":
        return sorted(
            asks, key=lambda t: (t.root.attrs["claims.confidence"], t.n)
        )
    return sorted(
        asks,
        key=lambda t: (
            rank.index(decide_attrs(t)["claims.reason"]),
            t.n,
        ),
    )


def queue_study(cap=REVIEW_CAP, trs=None):
    """Per day, the proposals sent to a person, and how many of the
    wrong ones the first `cap` reviewed catch, under three orders."""
    if trs is None:
        trs, _ = R.release_stream()
    rank, _ = ask_rank()
    days = sorted({t.day for t in trs})
    res = dict(
        asks=0, wrong=0, fifo=0, confidence=0, reason=0, oracle=0
    )
    for d in days:
        asks = [t for t in trs if t.day == d and t.decision == C.ASK]
        res["asks"] += len(asks)
        res["wrong"] += sum(not t.good for t in asks)
        res["oracle"] += min(cap, sum(not t.good for t in asks))
        for how in ("fifo", "confidence", "reason"):
            first = queue_order(asks, how, rank)[:cap]
            res[how] += sum(not t.good for t in first)
    res.update(days=len(days), cap=cap)
    return res


def hold_load(trs, day, minute):
    """Proposals sent to a person on a day with the switch at hold_all
    from a minute, against the same day without it."""
    h = R.held(trs, day, minute, day_to=day)
    n0 = sum(t.decision == C.ASK for t in trs if t.day == day)
    n1 = sum(t.decision == C.ASK for t in h if t.day == day)
    return n0, n1


# ---------------------------------------------------------- the portal
def portal(tok, account, calls_today=0, quota=QUOTA_DAY):
    """The portal's front door. It admits a person's token for the
    assistant, counts the person's day, exchanges the token and calls
    only through the exchange. Returns (status, why)."""
    if tok.sub.startswith("svc-"):
        return 403, "service identity, not a person"
    if tok.aud != E.ASSIST_AUD:
        return 401, "token not for the assistant"
    if calls_today >= quota:
        return 429, "the person's day is used"
    st, rows = E.rate_service(E.exchange(tok), account)
    return st, f"{len(rows)} rows"


def portal_cases():
    t = E.at(15, 10)
    mine = E.entitled_at("am03", t)
    user = E.Token("am03", E.ASSIST_AUD, "", mine)
    return [
        ("person, own account", user, "CUS-033", 0),
        ("person, other account", user, "CUS-001", 0),
        ("service identity", E.service_token(), "CUS-001", 0),
        (
            "person's token, wrong audience",
            E.Token("am03", E.RATE_AUD, "", mine),
            "CUS-033",
            0,
        ),
        ("person, forty-first request", user, "CUS-033", QUOTA_DAY),
    ]


# ---------------------------------------------------------- the quiet edit
def quiet_catalogue_edit(est, lane, name, entry):
    """An asset added to the allowlist through the catalogue's console:
    the running manifest moves and the record does not."""
    m = dict(est.running[lane])
    cat = dict(m["catalogue"], **{name: entry})
    m["catalogue"] = cat
    m["catalogue_digest"] = P.digest(cat)
    return dataclasses.replace(
        est, running=dict(est.running, **{lane: m})
    )


def reconcile(est):
    """The scheduled check: every lane's running digest against the
    recorded one. Returns the lanes that differ."""
    return [ln for ln in est.running if R.unrecorded(est, ln)]
