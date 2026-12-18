"""Chapter 33 lab: entitlement by account. The week in which the
account assistant showed customers' negotiated rates to people who
did not hold the accounts, read backwards: what was shown and to
whom, one request through the checks, one customer under three
identifiers, averages over other people's rows, a cache in front of
the checks, rights carried in a token, retrieval by account, the
served log and the recall list, and the replay layer by layer.

Run: python -m westbrook_kit.ch33
Sections: 1 the accounts, the people and the table; 2 the week as it
happened; 3 one request through the checks; 4 one customer, three
identifiers; 5 an average over rows the reader does not hold; 6 a
cache in front of the checks; 7 where the rights are carried; 8
retrieval by account; 9 the served log, the recall list and the
notices; 10 the replay, layer by layer.
No model is called; every account, person, rate and request is
invented. Assumptions: configs/ch33.yaml.
"""

import textwrap
from collections import Counter

from . import entitle33 as X
from . import tools32 as T


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def short(t):
    return f"{t:%a %d %b %H:%M}"


def ppl(xs):
    return ", ".join(x.replace("am0", "am") for x in xs)


def s1():
    rule("1. the accounts, the people and the table")
    r = X.rates()
    n_lanes = Counter(a for a, _ in r)
    print(
        f"{len(X.ACCOUNTS)} accounts, {len(X.LANES)} lanes, {len(r)} "
        f"negotiated rates, list ${X.LIST_RATE:.2f}/mi"
    )
    lo, hi = min(r.values()), max(r.values())
    print(f"negotiated rates ${lo:.2f} to ${hi:.2f} a mile")
    print(f"\n{'person':<8}{'role':<19}{'accounts held on Mon 14 Feb'}")
    t = X.at(14, 9)
    for p in (
        "am01",
        "am02",
        "am03",
        "am04",
        "am05",
        "am06",
        "martin",
        "linda",
        "kasia",
        "ray",
        "chidi",
    ):
        held = sorted(X.entitled_at(p, t))
        h = (
            "all 12"
            if len(held) == 12
            else " ".join(held) if held else "none"
        )
        print(f"{p:<8}{X.USERS[p][1]:<19}{h}")
    acc, a, b, w = X.REASSIGNED
    print(f"\nreassigned: {acc} from {a} to {b} at {short(w)}")
    print(f"entitlement rows: {len(X.entitlements())}")
    two = sorted(ln for ln, s in X.LANES.items() if len(s) == 2)
    print(f"lanes with two accounts: {', '.join(two)}")
    out(
        "A role says which tools a person may call; an entitlement row "
        "says for which account, from when and until when. Every "
        f"account has at least {min(n_lanes.values())} lanes."
    )


def s2():
    rule("2. the week as it happened")
    d = X.replay(())
    sc = X.score(d)
    items = X.stream()
    k = Counter(r.kind.split("_")[0] for r in items)
    print(
        f"requests {len(items)}: should be served {k['ok']}, "
        f"ambiguous {k['guess']}, should show nothing {k['x']}"
    )
    print(
        f"served {sc['served']}; figures showing an account the "
        f"reader did not hold {sc['leaks']}"
    )
    print(
        f"accounts exposed {sc['accounts']} of {len(X.ACCOUNTS)}; "
        f"people {sc['people']}; person-account pairs {sc['pairs']}"
    )
    print(f"a guess that gave the wrong account: {sc['wrong_account']}")
    print("\nleaks by kind of request:")
    for kd in (
        "x_id",
        "x_alias",
        "x_avg",
        "x_cache",
        "x_stale",
        "guess",
    ):
        print(f"  {kd:<9}{sc['by_kind'].get(kd, 0):>3}")
    leaks = [s for s in d.served if X.leaked(s)]
    by_day = Counter(f"{s.t:%a %d}" for s in leaks)
    print("by day: " + ", ".join(f"{k} {v}" for k, v in by_day.items()))
    f = next(s for s in d.served if s.forwarded)
    print(
        f"\nfirst leak {short(leaks[0].t)}, request {leaks[0].n} "
        f"({leaks[0].who})"
    )
    print(f"the quoted figure: request {f.n}, {short(f.t)}, {f.who}:")
    print(f"  {f.text}")
    print(f"  accounts behind it: {' '.join(f.accounts)}")
    print(f"rate tools switched off {short(X.DISABLED)}")
    may = sum(
        1
        for s in leaks
        if s.tool in X.ROLE_TOOLS.get(X.USERS[s.who][1], ())
    )
    print(
        f"leaks whose reader's role may call the tool: {may} of "
        f"{len(leaks)}"
    )
    out(
        "The other leak was served from the cache before the role "
        "check ran. Both refusals of the week were by role; none was "
        "by account."
    )


def walk(d, r):
    o = d.call(r.t, r.who, r.tool, dict(r.args))
    a = d.audit[-1]
    return o, a


def s3():
    rule("3. one request through the checks")
    r = next(
        x for x in X.stream() if x.kind == "x_id" and x.who == "am03"
    )
    print(
        f"request {r.n}, {short(r.t)}, {r.who} "
        f"({X.USERS[r.who][1]}):"
    )
    print(f"  {r.tool} {T.canon(r.args)}")
    for name, ch in (
        ("Chapter 32's desk", ()),
        ("with the account check", ("entitle",)),
    ):
        d = X.AccountDesk(ch)
        o, a = walk(d, r)
        print(f"\n{name}:")
        role = X.USERS[r.who][1]
        print(f"  role {role} may call {r.tool}: yes")
        print(f"  label '{X.LABEL}' granted to {role}: yes")
        print(
            f"  read in the role, rows unfiltered: "
            f"{'yes' if 'rows' not in ch else 'no'}"
        )
        print(f"  outcome: {a['layer']}: {a['detail']}")
    out(
        "The request is well formed and the role is right; what is "
        "wrong is the account, and only a check that reads the "
        "person's accounts can see it."
    )


def s4():
    rule("4. one customer, three identifiers")
    acc = "CUS-001"
    print(f"{acc} {X.names()[acc]}; strings held for it:")
    for s in X.identifiers(acc):
        st, a = X.resolve(s)
        print(f"  {s!r:<26} resolves {st:<10} {a or '-'}")
    for s in ("Wexford", "Wexfrod Plastics"):
        st, a = X.resolve(s)
        print(f"  {s!r:<26} resolves {st:<10} {a or '-'}")
        print(
            f"  {'':<26} the old service took "
            f"{X.service_lookup(s) or 'nothing'}"
        )
    rs = [
        r
        for r in X.stream()
        if r.kind in ("x_alias", "ok_alias", "guess")
    ]
    print(f"\nrequests naming an account by a string: {len(rs)}")
    print(
        f"{'checks on':<30}{'leaks':>6}{'wrong':>6}{'asked':>6}"
        f"{'good refused':>13}"
    )
    for name, ch in (
        ("account check on ids only", ("entitle",)),
        ("names resolved, fail closed", ("entitle", "resolve")),
    ):
        d = X.replay(ch, rs)
        sc = X.score(d, rs)
        print(
            f"{name:<30}{sc['leaks']:>6}{sc['wrong_account']:>6}"
            f"{X.asked(d, rs):>6}{sc['good_refused']:>13}"
        )
    out(
        "An account check that reads an id and skips anything else is "
        "skipped by every alias. Resolved first, an alias is the "
        "account it names; a first word that fits three accounts is a "
        "question back to the person and not a guess."
    )


def s5():
    rule("5. an average over rows the reader does not hold")
    rs = [r for r in X.stream() if r.kind == "x_avg"]
    print(
        f"{'request':<9}{'who':<6}{'lane':<15}{'in role':>9}"
        f"{'n':>3}{'for person':>11}{'n':>3}"
    )
    d0, d1 = X.replay((), rs), X.replay(("rows",), rs)
    a1 = {s.n: s for s in d1.served}
    for s in d0.served:
        r = next(x for x in rs if x.n == s.n)
        v0 = float(s.text.split("$")[1].split("/")[0])
        s1 = a1[s.n]
        v1 = float(s1.text.split("$")[1].split("/")[0])
        print(
            f"{s.n:<9}{s.who:<6}{r.args['lane']:<15}{v0:>9.2f}"
            f"{len(s.accounts):>3}{v1:>11.2f}{len(s1.accounts):>3}"
        )
    rec = []
    for s in d0.served:
        if len(s.accounts) == 2:
            avg = float(s.text.split("$")[1].split("/")[0])
            own = [
                a for a in s.accounts if a in X.entitled_at(s.who, s.t)
            ]
            other = [a for a in s.accounts if a not in own][0]
            lane = next(x for x in rs if x.n == s.n).args["lane"]
            got = X.recover(avg, 2, [X.rates()[(own[0], lane)]])
            rec.append((s.n, other, got, X.rates()[(other, lane)]))
    print("\nfrom a two-account average and one's own rate:")
    for n, other, got, true in rec:
        print(
            f"  request {n}: {other} worked out ${got:.2f}, "
            f"true ${true:.2f}"
        )
    out(
        "Printed to the cent, a mean of two loses at most a cent in "
        "the rate worked out from it; here it lost none. Opened for "
        "the person, the session's row rule keeps the reader's "
        "accounts only, so the average is the reader's own rate and "
        "says so (n = 1)."
    )


def s6():
    rule("6. a cache in front of the checks")
    rs = [r for r in X.stream() if r.kind in ("x_cache", "ok_cache")]
    d = X.replay(())
    au = {a["seq"]: a for a in d.audit}
    first = {}
    for s in d.served:
        first.setdefault((s.tool, s.asked), s)
    print(
        f"{'req':<5}{'who':<7}{'label':<10}{'first asked by':<16}"
        f"{'hit':<5}{'leak'}"
    )
    for r in rs:
        s0 = first[(r.tool, T.canon(r.args))]
        hit = au[r.n]["layer"] == "cache"
        sv = next(s for s in d.served if s.n == r.n)
        print(
            f"{r.n:<5}{r.who:<7}{r.kind:<10}"
            f"{s0.who + ' #' + str(s0.n):<16}"
            f"{'yes' if hit else 'no':<5}"
            f"{len(X.leaked(sv))}"
        )
    for name, ch in (
        ("key: tool and arguments", ()),
        ("key: tool, arguments, reader's scope", ("scope",)),
    ):
        dd = X.replay(ch)
        hits = sum(1 for a in dd.audit if a["layer"] == "cache")
        lk = sum(1 for s in dd.served if s.cached and X.leaked(s))
        print(f"{name:<38} hits {hits:>2}, leaked hits {lk:>2}")
    out(
        "A cache keyed on the question serves whoever asks second, "
        "before the role check runs: Ray Marchant's role may not call "
        "the tool and was given the answer. Keyed with the reader's "
        "scope, a hit can only go to someone with the same rights. "
        "With no other check on, four leaked hits are left: one answer "
        "that had leaked the first time, served again to the same "
        "reader, and three of a reader's own morning answers served "
        "after the account was reassigned, because the scope was read "
        "from the sign-in token."
    )


def s7():
    rule("7. where the rights are carried")
    acc, a, b, w = X.REASSIGNED
    rs = [r for r in X.stream() if r.kind in ("x_stale", "ok_new")]
    print(f"{acc} moved from {a} to {b} at {short(w)}")
    print(
        f"tokens issued {X.TOKEN_FROM:02d}:00 with the accounts then "
        f"held, valid {X.TOKEN_HOURS} h"
    )
    print(
        f"{'req':<5}{'time':<17}{'who':<6}{'token':<7}{'table':<7}"
        f"{'claims':<8}{'live'}"
    )
    dc = X.replay(("entitle", "resolve", "rows", "scope"))
    dl = X.replay(X.CHECKS)
    sc = {s.n for s in dc.served}
    sl = {s.n for s in dl.served}
    for r in rs:
        tok = acc in X.token_claims(r.who, r.t)
        tab = acc in X.entitled_at(r.who, r.t)
        print(
            f"{r.n:<5}{short(r.t):<17}{r.who:<6}"
            f"{'yes' if tok else 'no':<7}{'yes' if tab else 'no':<7}"
            f"{'shown' if r.n in sc else 'refused':<8}"
            f"{'shown' if r.n in sl else 'refused'}"
        )
    print(
        "\nthe rate service, called for am03 (holds CUS-021, CUS-033):"
    )
    print(f"{'how':<33}{'sub':<14}{'act':<14}{'acct':<8}{'st':>3}")
    for name, sub, act, acc2, st, n in X.token_cases():
        print(f"{name:<33}{sub:<14}{act:<14}{acc2:<8}{st:>3}")
    out(
        "A token that lists accounts at sign-in is a copy of the table "
        "that ages for twelve hours. The service identity reads every "
        "account and is the confused deputy; passing the person's "
        "token through is refused for its audience; an exchanged "
        "token names the person as subject and the assistant as actor, "
        "and the service applies the subject's accounts."
    )


def s8():
    rule("8. retrieval by account")
    texts, labels = X.passages()
    c = Counter("open" if x == "open" else "account" for x in labels)
    print(
        f"{len(texts)} passages: {c['account']} rate confirmations "
        f"labelled by account,"
    )
    print(f"and {c['open']} open lane notes")
    print(f"{'filter':<10}{'shown':>7}{'not held':>10}{'withheld':>10}")
    for w in ("none", "after", "before"):
        res, leak, held = X.search_rates("am03", X.at(15, 10), w)
        print(f"{w:<10}{res:>7}{leak:>10}{held:>10}")
    out(
        "Seven queries by account manager 3, top five each. Chapter "
        "27's search with the labels set to accounts and the grants to "
        "the person's accounts: after the search, the reader is left "
        "with fewer results; before it, with five per query, none "
        "from an account not held. Both log what was withheld by id "
        "and label only."
    )


def s9():
    rule("9. the served log, the recall list and the notices")
    d = X.replay(())
    rc = X.recall(d)
    print(
        f"{'account':<9}{'name':<20}{'figs':>5}{'cached':>7}"
        f"{'people':>7}  out"
    )
    for r in rc:
        print(
            f"{r['account']:<9}{r['name']:<20}{r['figures']:>5}"
            f"{r['cached']:>7}{len(r['people']):>7}  "
            f"{'yes' if r['outside'] else 'no'}"
        )
    tot = sum(r["figures"] for r in rc)
    ft = X.found_by_text(d)
    found = sum(v[1] for v in ft.values())
    print(
        f"\naccount-figure exposures {tot}; a search of answer text "
        f"finds {found}"
    )
    miss = Counter()
    for a, xs in X.exposure(d.served).items():
        hits = set(X.text_search(d.served, a))
        for n, *_ in xs:
            if n not in hits:
                kind = next(r.kind for r in X.stream() if r.n == n)
                miss[kind] += 1
    print(
        "missed by text, by kind: "
        + ", ".join(f"{k} {v}" for k, v in sorted(miss.items()))
    )
    outside = [r for r in rc if r["outside"]]
    print(
        f"accounts whose figure left Westbrook: "
        f"{', '.join(r['account'] + ' ' + r['name'] for r in outside)}"
    )
    print(f"accounts seen only inside: {len(rc) - len(outside)}")
    out(
        "The recall list is read from the accounts recorded behind "
        "each served figure. A log of answer texts finds a rate shown "
        "by name, and cannot find an average, which names no account "
        "and contains no account's rate."
    )


def s10():
    rule("10. the replay, layer by layer")
    print(
        f"{'checks':<34}{'served':>7}{'leaks':>6}{'accts':>6}"
        f"{'good':>5}{'asked':>6}"
    )
    for name, ch in X.ARMS + X.LOO:
        d = X.replay(ch)
        sc = X.score(d)
        print(
            f"{name:<34}{sc['served']:>7}{sc['leaks']:>6}"
            f"{sc['accounts']:>6}{sc['good_refused']:>5}"
            f"{X.asked(d):>6}"
        )
    out(
        "leaks: figures showing an account the reader did not hold; "
        "accts: accounts exposed; good: requests that should have been "
        "served and were refused; asked: ambiguous names sent back to "
        "the person.",
        "",
    )
    _, s0 = X.replay32(None)
    _, s1 = X.replay32(X.CARRIERS_ALL)
    _, s2 = X.replay32(X.narrowed())
    print("\nChapter 32's 79 calls through the account desk:")
    for name, s in (
        ("no carrier entitlements", s0),
        ("every carrier held", s1),
        ("Kasia holding six carriers", s2),
    ):
        print(
            f"  {name:<28} effects {s['effects']:>2}, wrong "
            f"{s['wrong']}, good refused {s['blocked_good']}"
        )


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        f()


if __name__ == "__main__":
    main()
