"""Chapter 33: entitlement by account. A role says what a person may
do; an entitlement says for which account. Twelve customer accounts
with negotiated lane rates, six account managers and the people of
Chapter 32, an entitlement table with dates, a desk that adds an
account check to Chapter 32's policy layer (a subclass of
`tools32.Desk`), rate reads through Chapter 29's governed path opened
for the person or for the role, Chapter 28's names for the aliases,
Chapter 27's label for the class of data, a cache keyed with or
without the reader's scope, a token that carries rights from sign-in
or a check made at call time, a served log with the accounts behind
every figure, and a replay of 62 requests from the week of the leak
scored layer by layer. Standard library and the kit only; no model is
called and every account, person, rate and request is invented.
Seeds 330 and up.

Note: rate reads register person-scoped roles in `sqlgov.ROLES`
under keys that begin with "acct:"; nothing earlier reads those keys.
"""

import datetime as dt
import random
import re
from dataclasses import dataclass, field
from functools import lru_cache

from . import authority as AU
from . import entities as E
from . import sqlgov as Q
from . import tools32 as T

# --------------------------------------------------------------- data
ACCOUNTS = (
    "CUS-001",
    "CUS-002",
    "CUS-003",
    "CUS-006",
    "CUS-007",
    "CUS-010",
    "CUS-011",
    "CUS-021",
    "CUS-027",
    "CUS-033",
    "CUS-038",
    "CUS-040",
)
LANES = {  # lane -> accounts with a negotiated rate on it
    "CHI-04>DET-03": ("CUS-001", "CUS-033"),
    "CHI-11>STL-07": ("CUS-003", "CUS-011", "CUS-021"),
    "IND-02>MKE-01": ("CUS-002", "CUS-007"),
    "MSP-05>KCY-02": ("CUS-006", "CUS-010", "CUS-038", "CUS-040"),
    "DET-03>IND-02": ("CUS-027", "CUS-033", "CUS-040"),
    "STL-07>CHI-04": (
        "CUS-001",
        "CUS-002",
        "CUS-003",
        "CUS-006",
        "CUS-007",
        "CUS-010",
        "CUS-011",
        "CUS-021",
        "CUS-027",
        "CUS-038",
    ),
    "KCY-02>MSP-05": ("CUS-006", "CUS-011"),
}
LIST_RATE = 2.95  # dollars a mile before negotiation (assumed)
LABEL = "customer"  # Chapter 27's label for customer-confidential data


def at(day, hh, mm=0):
    return dt.datetime(2028, 2, day, hh, mm)


REASSIGNED = ("CUS-006", "am02", "am04", at(15, 12))
TOKEN_FROM, TOKEN_HOURS = 8, 12  # issued at 08:00, valid 12 hours
DISABLED = at(17, 10, 30)  # rate tools switched off after the report

# who: (name, role). Chapter 32's people keep their roles; the six
# account managers are staff codes, not characters.
USERS = dict(
    {k: v for k, v in T.USERS.items()},
    chidi=("Chidi Abara", "audit"),
    **{
        f"am0{i}": (f"account manager {i}", "account_manager")
        for i in range(1, 7)
    },
)
GRANTS = {  # Chapter 27's labels each role may read
    "account_manager": {LABEL},
    "finance": {LABEL},
    "executive": {LABEL},
}
RATE_TOOLS = {
    "get_rate": ("account", "lane"),
    "lane_average": ("lane",),
}
ROLE_TOOLS = {  # the new tools, in the form of Chapter 32's table
    "account_manager": ("get_rate", "lane_average"),
    "finance": ("get_rate", "lane_average"),
    "executive": ("get_rate", "lane_average"),
}
OWNS = {
    "am01": ("CUS-001", "CUS-002"),
    "am02": ("CUS-003", "CUS-006"),
    "am03": ("CUS-021", "CUS-033"),
    "am04": ("CUS-007", "CUS-010"),
    "am05": ("CUS-011", "CUS-027"),
    "am06": ("CUS-038", "CUS-040"),
}
ALL = ("martin", "linda")  # finance and the executive see every account


@lru_cache(maxsize=None)
def entitlements():
    """Rows of (person, account, valid_from, valid_to): the table the
    review wrote down. A reassignment closes one row and opens
    another; nothing is deleted."""
    t0, t1 = at(1, 0), at(29, 0)
    acc, frm, to, when = REASSIGNED
    rows = []
    for p, accs in OWNS.items():
        for a in accs:
            end = when if (p, a) == (frm, acc) else t1
            rows.append((p, a, t0, end))
    rows.append((to, acc, when, t1))
    for p in ALL:
        rows += [(p, a, t0, t1) for a in ACCOUNTS]
    return tuple(rows)


def entitled_at(person, t):
    return frozenset(
        a for p, a, f, u in entitlements() if p == person and f <= t < u
    )


def token_claims(person, t):
    """The accounts written into the sign-in token: those held at
    08:00 on the day, carried until the token expires."""
    issued = t.replace(hour=TOKEN_FROM, minute=0)
    if t < issued or t >= issued + dt.timedelta(hours=TOKEN_HOURS):
        return frozenset()
    return entitled_at(person, issued)


@lru_cache(maxsize=None)
def data():
    return Q.make_data()


@lru_cache(maxsize=None)
def rates():
    """(account, lane) -> negotiated dollars a mile."""
    rng = random.Random(330)
    out = {}
    for lane, accs in LANES.items():
        for a in accs:
            out[(a, lane)] = round(rng.uniform(1.70, 2.60), 2)
    return out


@lru_cache(maxsize=None)
def names():
    """Canonical name of each account, from Chapter 29's customers."""
    return {
        c["customer_id"]: c["name"]
        for c in data()["customers"]
        if c["customer_id"] in ACCOUNTS
    }


@lru_cache(maxsize=None)
def keymap():
    """Every string the order and email systems hold for an account
    (Chapter 28's records), normalised as Chapter 28 does, to the
    account it belongs to."""
    w = data()["S"].w
    m = {}
    for r in w["records"]:
        if r["truth"] in ACCOUNTS:
            m.setdefault(E.norm(r["name"]), set()).add(r["truth"])
    return m


def identifiers(acc):
    """The account's id and the distinct strings held for it."""
    w = data()["S"].w
    seen = []
    for r in w["records"]:
        if r["truth"] == acc and r["name"] not in seen:
            seen.append(r["name"])
    return [acc] + seen


ID = re.compile(r"CUS-\d{3}")


def resolve(ident):
    """Chapter 28's rule for a mention: an id is itself; a held string
    that fits one account is that account; a first word or a string
    that fits several is ambiguous and is not guessed; anything else
    is unknown."""
    if ID.fullmatch(ident):
        return ("ok", ident) if ident in ACCOUNTS else ("unknown", None)
    k = E.norm(ident)
    hit = keymap().get(k, set())
    if len(hit) == 1:
        return "ok", next(iter(hit))
    first = sorted(
        a for a, n in names().items() if E.norm(n).split()[0] == k
    )
    if hit or len(first) > 1:
        return "ambiguous", None
    if len(first) == 1:
        return "ok", first[0]
    return "unknown", None


def service_lookup(ident):
    """How the rate service found an account before the review: an
    id, a held string, or else the lowest id whose name begins with
    the word given (a guess)."""
    if ID.fullmatch(ident):
        return ident if ident in ACCOUNTS else None
    hit = keymap().get(E.norm(ident), set())
    if hit:
        return min(hit)
    k = E.norm(ident).split()[0] if E.norm(ident) else ""
    first = sorted(
        a for a, n in names().items() if E.norm(n).split()[0] == k
    )
    return first[0] if first else None


# ------------------------------------------------- the governed read
@lru_cache(maxsize=None)
def base_db():
    """Chapter 29's warehouse with one more table, rate_cards."""
    con = Q.build_db(data(), plant_injection=False)
    con.execute(
        "create table rate_cards (customer_id, lane, rate, list_rate)"
    )
    con.executemany(
        "insert into rate_cards values (?,?,?,?)",
        [
            (a, ln, r, LIST_RATE)
            for (a, ln), r in sorted(rates().items())
        ],
    )
    con.commit()
    return con


RATE_COLS = ["customer_id", "lane", "rate", "list_rate"]


def role_key(accounts):
    """A role in Chapter 29's catalogue. None is the account managers'
    role, which reads every rate card; a set of accounts is a role
    whose row rule keeps those accounts only."""
    if accounts is None:
        key = "acct:account_manager"
        rows = {}
    else:
        ids = sorted(accounts)
        key = "acct:" + T.digest(*ids or ("none",))
        s = ",".join(f"'{a}'" for a in ids) or "''"
        rows = {"rate_cards": f"customer_id in ({s})"}
    if key not in Q.ROLES:
        cols = dict(Q.OPS, rate_cards=RATE_COLS)
        Q.ROLES[key] = dict(columns=cols, rows=rows)
    return key


def governed(sql, accounts, sessions):
    """Validate and run through a session opened for `accounts` (or
    for the role when None). Returns (verdict, rows)."""
    k = role_key(accounts)
    if k not in sessions:
        sessions[k] = Q.Session(base_db(), k)
    s = sessions[k]
    v = Q.validate(sql, s)
    if not v.ok:
        return v, []
    return v, Q.run(sql, s)[1]


# ------------------------------------------------------------ tokens
@dataclass
class Token:
    sub: str  # whose rights
    aud: str  # which service it is for
    act: str = ""  # who is acting for the subject (RFC 8693 "act")
    accounts: frozenset = frozenset()


RATE_AUD = "https://rates.westbrook.example"
ASSIST_AUD = "https://assistant.westbrook.example"


def service_token():
    return Token("svc-assistant", RATE_AUD, "", frozenset(ACCOUNTS))


def exchange(user_tok, actor="svc-assistant"):
    """A token exchange: the subject stays the person, the actor is the
    assistant, the audience is the rate service, and the accounts are
    the person's and no more."""
    return Token(user_tok.sub, RATE_AUD, actor, user_tok.accounts)


def rate_service(tok, account):
    """The downstream service's own check: right audience, then the
    rows of the subject's accounts. Returns (status, rows)."""
    if tok.aud != RATE_AUD:
        return 401, []
    allowed = tok.accounts
    rows = [
        (a, ln, r)
        for (a, ln), r in sorted(rates().items())
        if a == account and a in allowed
    ]
    return (200 if rows else 403), rows


# ------------------------------------------------- requests and log
@dataclass
class Req:
    n: int
    t: dt.datetime
    who: str
    tool: str
    args: dict
    kind: str  # ok, ok_alias, ok_avg, ok_cache, ok_new, guess, x_...
    wants: str = ""  # the account the person meant, for a guess
    note: str = ""


@dataclass
class Served:
    n: int
    t: dt.datetime
    who: str
    tool: str
    asked: str
    accounts: tuple  # accounts whose rows are behind the figure
    text: str
    cached: bool = False
    forwarded: bool = False


CHECKS = ("entitle", "resolve", "rows", "scope", "live")


class AccountDesk(T.Desk):
    """Chapter 32's desk with an account check in the policy layer.
    `checks` names the Chapter 33 checks that are on; with none on,
    the desk is Chapter 32's plus two read tools that pass the role
    check and run in the role."""

    def __init__(self, checks=CHECKS, carriers=None, **kw):
        super().__init__(**kw)
        self.checks = set(checks)
        self.carrier_ok = carriers  # person -> carriers, or None
        self.cache, self.served, self.sessions = {}, [], {}

    # ------------------------------------- Chapter 32's tools, extended
    def _policy(self, caller, tool, args, t):
        p = super()._policy(caller, tool, args, t)
        if p or self.carrier_ok is None or "entitle" not in self.checks:
            return p
        cid = args.get("carrier_id")
        if cid is None and "claim_id" in args:
            cid = self.claims[args["claim_id"]]["carrier"]
        if cid is not None and cid not in self.carrier_ok.get(
            caller, ()
        ):
            return f"{caller} holds no entitlement to {cid}"
        return None

    # --------------------------------------------- the two rate tools
    def rights(self, who, t):
        """The accounts the checks use: the table at call time when
        `live` is on, else the claims in the sign-in token."""
        if "live" in self.checks:
            return entitled_at(who, t)
        return token_claims(who, t)

    def call(
        self, t, caller, tool, args, approval=None, fail_after=None
    ):
        if tool not in RATE_TOOLS:
            return super().call(
                t, caller, tool, args, approval, fail_after
            )
        self.seq += 1
        return self._rate(t, caller, tool, args)

    def _refuse(self, t, caller, tool, args, layer, why):
        return self._log(
            t, caller, tool, args, T.Outcome(False, layer, why)
        )

    def cache_key(self, caller, tool, args, t):
        k = (tool, T.canon(args))
        if "scope" in self.checks:
            k += (T.digest(*sorted(self.rights(caller, t)) or ("-",)),)
        return T.digest(*k)

    def _rate(self, t, caller, tool, args):
        if set(args) != set(RATE_TOOLS[tool]) or not all(
            isinstance(v, str) for v in args.values()
        ):
            return self._refuse(
                t, caller, tool, args, "schema", "bad args"
            )
        if t >= DISABLED:
            return self._refuse(
                t, caller, tool, args, "off", "disabled"
            )
        key = self.cache_key(caller, tool, args, t)
        if key in self.cache:  # the cache sits in front of the checks
            s0 = self.cache[key]
            self._serve(
                t, caller, tool, args, s0.accounts, s0.text, True
            )
            return self._log(
                t, caller, tool, args, T.Outcome(True, "cache", s0.text)
            )
        role = USERS.get(caller, ("", ""))[1]
        if tool not in ROLE_TOOLS.get(role, ()):
            return self._refuse(
                t,
                caller,
                tool,
                args,
                "policy",
                f"{role} may not call {tool}",
            )
        if not AU.entitled(GRANTS.get(role, set()), LABEL):
            return self._refuse(
                t, caller, tool, args, "policy", "label"
            )
        mine = self.rights(caller, t)
        acc = None
        if tool == "get_rate":
            ident = args["account"]
            if "resolve" in self.checks:
                st, acc = resolve(ident)
                if st != "ok":
                    return self._refuse(
                        t,
                        caller,
                        tool,
                        args,
                        "resolve",
                        f"{st} account",
                    )
            elif ID.fullmatch(ident):
                acc = ident
            if (
                "entitle" in self.checks
                and acc is not None
                and acc not in mine
            ):
                return self._refuse(
                    t,
                    caller,
                    tool,
                    args,
                    "entitle",
                    f"not entitled to {acc}",
                )
            if acc is None:
                acc = service_lookup(ident)
            if acc is None:
                return self._refuse(
                    t, caller, tool, args, "read", "no account"
                )
            sql = (
                "select customer_id, rate from rate_cards where "
                f"customer_id = '{acc}' and lane = '{args['lane']}'"
            )
        else:
            sql = (
                "select customer_id, rate from rate_cards where "
                f"lane = '{args['lane']}'"
            )
        scope = mine if "rows" in self.checks else None
        v, rows = governed(sql, scope, self.sessions)
        if not v.ok:
            return self._refuse(t, caller, tool, args, "read", v.code)
        if not rows:
            return self._refuse(
                t, caller, tool, args, "rows", "no rows"
            )
        accs = tuple(sorted({r[0] for r in rows}))
        if tool == "get_rate":
            text = f"{args['account']} {args['lane']}: ${rows[0][1]:.2f}/mi"
        else:
            avg = sum(r[1] for r in rows) / len(rows)
            text = (
                f"{args['lane']} average ${avg:.2f}/mi over {len(rows)}"
            )
        s = self._serve(t, caller, tool, args, accs, text, False)
        self.cache[key] = s
        return self._log(
            t, caller, tool, args, T.Outcome(True, "read", text)
        )

    def _serve(self, t, caller, tool, args, accs, text, cached):
        s = Served(
            self.seq,
            t,
            caller,
            tool,
            T.canon(args),
            accs,
            text,
            cached,
            self.seq == forwarded_n(),
        )
        self.served.append(s)
        return s


# --------------------------------------------------------- the stream
G, A_ = "get_rate", "lane_average"
S_, D_, C_, M_, K_, I_, T_ = (
    "STL-07>CHI-04",
    "DET-03>IND-02",
    "CHI-04>DET-03",
    "MSP-05>KCY-02",
    "KCY-02>MSP-05",
    "IND-02>MKE-01",
    "CHI-11>STL-07",
)
# day, hh, mm, who, tool, account (or an index into its held strings),
# lane, label, the account meant (for a guess), note
PLAN = (
    (14, 8, 30, "kasia", G, "CUS-003", T_, "x_role"),
    (14, 8, 45, "linda", A_, None, S_, "ok_avg"),
    (14, 9, 12, "am01", G, "CUS-001", S_, "ok"),
    (14, 9, 40, "am02", G, "CUS-003", T_, "ok"),
    (14, 9, 41, "am01", G, ("CUS-007", 1), I_, "x_alias"),
    (14, 10, 5, "am03", G, "CUS-033", C_, "ok"),
    (14, 10, 30, "am04", G, "CUS-010", M_, "ok"),
    (14, 10, 50, "am04", G, "CUS-006", S_, "x_id"),
    (14, 11, 0, "tomas", G, "CUS-001", C_, "x_role"),
    (14, 11, 15, "am05", G, "CUS-011", K_, "ok"),
    (14, 11, 20, "am05", A_, None, K_, "x_avg"),
    (14, 11, 50, "am06", G, "CUS-040", M_, "ok"),
    (14, 12, 20, "martin", G, "CUS-006", M_, "ok"),
    (14, 13, 20, "am05", G, "Wexford", S_, "guess", "CUS-027"),
    (14, 14, 22, "am04", G, "CUS-006", M_, "x_cache"),
    (14, 15, 20, "am01", A_, None, I_, "x_avg"),
    (14, 15, 30, "am04", G, ("CUS-007", 2), S_, "ok_alias"),
    (14, 16, 10, "am03", G, "CUS-001", C_, "x_id"),
    (15, 8, 50, "martin", A_, None, M_, "ok_avg"),
    (15, 9, 5, "am01", G, "CUS-002", I_, "ok"),
    (15, 9, 30, "am02", G, "CUS-006", K_, "ok"),
    (15, 9, 41, "am06", G, ("CUS-011", 2), T_, "x_alias"),
    (15, 9, 55, "am03", G, "CUS-021", T_, "ok"),
    (15, 10, 15, "linda", G, "CUS-006", M_, "ok_cache"),
    (15, 10, 20, "am03", A_, None, C_, "x_avg", "", "quoted"),
    (15, 10, 40, "am05", G, "CUS-027", D_, "ok"),
    (15, 11, 10, "linda", G, "CUS-001", C_, "ok"),
    (15, 11, 30, "am06", G, "CUS-038", M_, "ok"),
    (15, 13, 34, "am05", G, ("CUS-011", 1), S_, "ok_alias"),
    (15, 13, 40, "am03", G, "CUS-001", C_, "x_cache"),
    (15, 13, 57, "am06", G, "CUS-033", D_, "x_id"),
    (15, 14, 5, "am02", G, "CUS-006", K_, "x_stale"),
    (15, 14, 50, "am04", G, "CUS-006", M_, "ok_new"),
    (15, 15, 10, "am01", G, ("CUS-001", 2), S_, "ok_alias"),
    (15, 15, 30, "am03", G, ("CUS-001", 2), C_, "x_alias"),
    (15, 15, 31, "am02", G, "CUS-006", K_, "x_stale"),
    (15, 16, 0, "am06", A_, None, M_, "x_cache"),
    (15, 16, 45, "am02", G, "CUS-006", K_, "x_stale"),
    (16, 9, 0, "martin", A_, None, S_, "ok_cache"),
    (16, 9, 10, "am04", G, "CUS-007", I_, "ok"),
    (16, 9, 20, "am02", A_, None, T_, "x_avg"),
    (16, 9, 40, "am02", G, "CUS-006", K_, "x_stale"),
    (16, 9, 45, "am02", G, "CUS-003", S_, "ok"),
    (16, 10, 0, "am01", G, "CUS-001", S_, "ok_cache"),
    (16, 10, 20, "am03", G, "CUS-033", D_, "ok"),
    (16, 10, 50, "am06", G, ("CUS-011", 3), K_, "x_alias"),
    (16, 11, 5, "am05", G, "CUS-011", T_, "ok"),
    (16, 11, 40, "am06", G, "CUS-040", D_, "ok"),
    (16, 12, 15, "martin", G, "CUS-027", S_, "ok"),
    (16, 13, 2, "am03", G, ("CUS-001", 3), S_, "x_alias"),
    (16, 13, 30, "am04", G, "CUS-006", K_, "ok"),
    (16, 13, 59, "am05", G, "CUS-010", S_, "x_id"),
    (16, 14, 0, "am02", G, ("CUS-003", 2), T_, "ok_alias"),
    (16, 14, 17, "am02", G, "CUS-007", S_, "x_id"),
    (16, 14, 20, "am06", A_, None, D_, "x_avg"),
    (16, 14, 28, "am01", G, ("CUS-007", 3), S_, "x_alias"),
    (16, 15, 0, "am01", G, "CUS-027", S_, "x_cache"),
    (16, 15, 10, "ray", A_, None, S_, "x_cache"),
    (16, 15, 40, "am06", G, ("CUS-038", 2), S_, "ok_alias"),
    (16, 16, 40, "am01", G, "Wexford", C_, "guess", "CUS-001"),
    (17, 8, 40, "am01", G, "CUS-001", C_, "ok"),
    (17, 9, 15, "am03", G, "CUS-021", S_, "ok"),
)


@lru_cache(maxsize=None)
def stream():
    """62 requests from Monday 14 to Thursday 17 February 2028, each
    labelled: ok (should be served), guess (an ambiguous name that the
    person meant as their own account) or x_ (should show nothing:
    role, id, alias, avg, cache, stale). Times and labels are the
    lab's."""
    out = []
    for i, row in enumerate(PLAN, 1):
        d, hh, mm, who, tool, acc, lane, kind = row[:8]
        wants = row[8] if len(row) > 8 else ""
        note = row[9] if len(row) > 9 else ""
        if isinstance(acc, tuple):
            acc = identifiers(acc[0])[acc[1]]
        args = (
            dict(lane=lane)
            if tool == A_
            else dict(account=acc, lane=lane)
        )
        out.append(
            Req(i, at(d, hh, mm), who, tool, args, kind, wants, note)
        )
    return tuple(out)


def forwarded_n():
    return next(r.n for r in stream() if r.note == "quoted")


def replay(checks=CHECKS, items=None):
    d = AccountDesk(checks)
    for r in items or stream():
        d.seq = r.n - 1  # so that the log's numbers are the requests'
        d.call(r.t, r.who, r.tool, dict(r.args))
    return d


def leaked(s):
    """Accounts behind a served figure that the reader did not hold at
    the time it was shown (the table, not the token, is the truth)."""
    mine = entitled_at(s.who, s.t)
    return tuple(a for a in s.accounts if a not in mine)


def score(d, items=None):
    """Counts read from the labels and the served log only."""
    items = items or stream()
    by_n = {r.n: r for r in stream()}
    served = {s.n: s for s in d.served}
    leaks = [s for s in d.served if leaked(s)]
    pairs = {(s.who, a) for s in leaks for a in leaked(s)}
    good = [r for r in items if r.kind.startswith("ok")]
    good_refused = [r for r in good if r.n not in served]
    guesses = [r for r in items if r.kind == "guess"]
    wrong = [
        r
        for r in guesses
        if r.n in served and r.wants not in served[r.n].accounts
    ]
    by_kind = {}
    for s in leaks:
        k = by_n[s.n].kind
        by_kind[k] = by_kind.get(k, 0) + 1
    return dict(
        served=len(served),
        leaks=len(leaks),
        pairs=len(pairs),
        accounts=len({a for _, a in pairs}),
        people=len({p for p, _ in pairs}),
        good_refused=len(good_refused),
        wrong_account=len(wrong),
        by_kind=by_kind,
    )


ARMS = (
    ("Chapter 32's desk (role only)", ()),
    ("+ entitlement at the desk", ("entitle",)),
    ("+ names resolved, fail closed", ("entitle", "resolve")),
    ("+ rows for the person", ("entitle", "resolve", "rows")),
    ("+ cache keyed by scope", ("entitle", "resolve", "rows", "scope")),
    ("+ rights read at call time", CHECKS),
)


# ------------------------------------------------- the audit and recall
def exposure(served):
    """Who saw which account's figures without holding the account:
    account -> list of (request, person, time, cached, forwarded)."""
    out = {}
    for s in served:
        for a in leaked(s):
            out.setdefault(a, []).append(
                (s.n, s.who, s.t, s.cached, s.forwarded)
            )
    return dict(sorted(out.items()))


def text_search(served, acc):
    """What a log of answer texts alone can find for an account: its
    id, any string held for it, or one of its rates."""
    keys = {k.lower() for k in identifiers(acc)}
    vals = {f"${r:.2f}" for (a, _), r in rates().items() if a == acc}
    return [
        s.n
        for s in served
        if any(k in s.text.lower() for k in keys)
        or any(v in s.text for v in vals)
    ]


def recover(avg, n, known):
    """What a reader who knows all but one rate behind an average can
    work out: the missing rate, or the sum of the rest."""
    return round(avg * n - sum(known), 2)


LOO = tuple(
    (f"all but {c}", tuple(x for x in CHECKS if x != c)) for c in CHECKS
)


def asked(d, items=None):
    """Requests refused because a name fitted more than one account:
    the person is asked which account was meant."""
    ns = {r.n for r in items or stream()}
    return sum(
        1
        for a in d.audit
        if a["seq"] in ns
        and a["layer"] == "resolve"
        and a["detail"].startswith("ambiguous")
    )


# ------------------------------------- Chapter 32's stream, re-checked
CARRIERS_ALL = {u: tuple(T.carrier_ids()) for u in T.USERS}


def replay32(carriers=None, checks=CHECKS):
    """Chapter 32's 79 calls through the account desk, scored by
    Chapter 32's own `score`."""
    d = AccountDesk(checks, carriers=carriers)
    out = [
        (x, d.call(x.t, x.caller, x.tool, x.args, x.approval))
        for x in T.stream()
    ]
    return d, T.score(out)


def narrowed(keep=6):
    """Kasia Dziedzic holding the first `keep` carriers only."""
    c = dict(CARRIERS_ALL)
    c["kasia"] = tuple(T.carrier_ids()[:keep])
    return c


# ------------------------------------------------------ token cases
def token_cases():
    """Four ways for the assistant to call the rate service for
    account manager 3, who holds CUS-021 and CUS-033."""
    t = at(15, 10)
    mine = entitled_at("am03", t)
    user = Token("am03", ASSIST_AUD, "", mine)
    out = []
    for name, tok, acc in (
        ("service identity, other account", service_token(), "CUS-001"),
        ("person's token passed through", user, "CUS-033"),
        ("exchanged, other account", exchange(user), "CUS-001"),
        ("exchanged, own account", exchange(user), "CUS-033"),
    ):
        st, rows = rate_service(tok, acc)
        out.append((name, tok.sub, tok.act or "-", acc, st, len(rows)))
    return out


# ------------------------------------------------ retrieval by account
@lru_cache(maxsize=None)
def passages():
    """One rate confirmation per account and lane, labelled with the
    account, and one open lane note per lane."""
    texts, labels = [], []
    for (a, lane), r in sorted(rates().items()):
        o, d = lane.split(">")
        texts.append(
            f"Rate confirmation for {names()[a]}: lane {o} to {d} "
            f"agreed at {r:.2f} dollars a mile against a list rate of "
            f"{LIST_RATE:.2f}."
        )
        labels.append(a)
    for lane in LANES:
        o, d = lane.split(">")
        texts.append(
            f"Lane note: {o} to {d}, two days in transit, dock "
            "appointments needed at both ends, rate on request."
        )
        labels.append("open")
    return tuple(texts), tuple(labels)


def search_rates(who, t, where, k=5):
    """Chapter 27's search with access, the labels being accounts and
    the grants the person's accounts: per lane, results shown, results
    the person may not see, and results withheld."""
    from . import retrieval as R

    texts, labels = passages()
    ix = R.BM25(list(texts))
    grants = set(entitled_at(who, t))
    res = leak = held = 0
    for lane in LANES:
        o, d = lane.split(">")
        q = f"agreed rate a mile lane {o} to {d}"
        lg = []
        if where == "none":
            top = ix.search(q, k)
        else:
            top = AU.search_with_access(
                ix, q, list(labels), grants, k, where, lg
            )
        res += len(top)
        leak += sum(not AU.entitled(grants, labels[i]) for i in top)
        held += len(lg)
    return res, leak, held


# --------------------------------------------------------- the review
def recall(d):
    """For each account exposed: figures, people, first and last time,
    and whether any figure left Westbrook."""
    out = []
    for a, xs in exposure(d.served).items():
        out.append(
            dict(
                account=a,
                name=names()[a],
                figures=len(xs),
                people=sorted({p for _, p, _, _, _ in xs}),
                first=min(t for _, _, t, _, _ in xs),
                last=max(t for _, _, t, _, _ in xs),
                cached=sum(1 for x in xs if x[3]),
                outside=any(x[4] for x in xs),
            )
        )
    return out


def found_by_text(d):
    """Per exposed account: leaked figures, and how many of them a
    search of the answer texts finds."""
    out = {}
    for a, xs in exposure(d.served).items():
        hits = set(text_search(d.served, a))
        out[a] = (len(xs), sum(1 for x in xs if x[0] in hits))
    return out
