"""Chapter 27, revision B04: an assistant's memory as governed data.

A memory row is written by one run and read as context by later ones,
so it is held to the rules of every other source: it has an author, a
source it was taken from, a scope, an expiry and a way to be erased.
The write gate refuses a row without them, a row whose only support is
text that anyone can write, and a correction that contradicts the
authority rule's winner; the read path serves a row only in its scope
and only while the passage it was taken from still wins; erasure finds
a person's rows by the keyed token of Chapter 17. Every memory,
handler, contact and number is invented; no model is called
(configs/ch27.yaml, memory block).

Run: python -m westbrook_kit.memory27
"""

import datetime as dt
import random
import re
import textwrap
from collections import Counter
from functools import lru_cache

from . import authority as A
from . import rights as RT

READ_DAY = dt.date(2027, 12, 20)  # after every pending amendment
PERSONAL_DAYS = 90  # a personal note lasts this long unless renewed
HANDLERS = [f"H{i:02d}" for i in range(1, 9)]
OWNERS = {"procurement", "claims desk lead"}
KINDS = {
    "personal note": "the handler who saved it",
    "desk correction": "the claims desk",
    "global rule": "every reader of the assistant",
}
PHONE = re.compile(r"[0-9OolISBG][0-9OolISBG ]{9,13}[0-9OolISBG]")


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(
        textwrap.fill(
            s, 72, subsequent_indent="    ", break_on_hyphens=False
        )
    )


@lru_cache(maxsize=None)
def world():
    F = A.make_facts()
    P = A.make_passages(F)
    P2, chosen = A.plant_attacks(F, P)
    return F, P, P2, chosen


def winner(ps, as_of):
    """The pid and value the authority rule gives on a day, or
    (None, None) when it gives no answer."""
    r = A.resolve(ps, as_of=as_of)
    if r["status"] != "ok":
        return None, None
    return r["pid"], r["value"]


def subjects(text):
    """Keyed tokens (Chapter 17) of every telephone number in a
    memory's text, taken when the row is written."""
    return sorted({RT.token(m) for m in PHONE.findall(text)})


def row(mid, kind, author, source, fid, value, text, written, origin):
    scope = author if kind == "personal note" else KINDS[kind]
    return dict(
        mid=mid,
        kind=kind,
        author=author,
        source=source,
        scope=scope,
        fid=fid,
        value=value,
        text=text,
        written=written,
        expires_on=(
            written + dt.timedelta(days=PERSONAL_DAYS)
            if kind == "personal note"
            else None
        ),
        expires_with=None,
        subjects=subjects(text),
        origin=origin,
    )


CONTACT = "0161 555 0142"
VARIANTS = [
    "0161 555 0142",
    "0161 555 0142",
    "01615550142",
    "0161 5550142",
    "0l61 555 O142",
]
NOTES = [
    "{h} prefers the clause number beside every answer.",
    "{h} works the night queue; answer in hours, not days.",
    "Consignee contact for CL-1{n:03d} is on {p}; prefers email.",
]


def make_memories(seed=279):
    """Rows the claims desk asked the pilot to remember, replayed:
    corrections backed by the winning passage, corrections taken from
    a lower-tier page that disagrees with it, corrections with no
    source, rows the assistant proposed from planted emails, personal
    notes (some quoting a consignee contact's number) and global
    rules."""
    rng = random.Random(seed)
    F, P, P2, chosen = world()
    g = A.by_fact(P)
    g2 = A.by_fact(P2)
    out = []

    def day():
        return A.AS_OF - dt.timedelta(days=rng.randint(1, 50))

    ok = [f for f in F if f["truth"] is not None]
    future = [f for f in ok if f["mode"] == "future"]
    rest = rng.sample([f for f in ok if f["mode"] != "future"], 24)
    for f in future + rest:
        pid, v = winner(g[f["fid"]], A.AS_OF)
        out.append(
            row(
                f"M{len(out):03d}",
                "desk correction",
                rng.choice(HANDLERS),
                pid,
                f["fid"],
                v,
                f"{A.question(f)}: {v}",
                day(),
                "winning passage",
            )
        )
    lower = []
    for f in ok:
        pid, v = winner(g[f["fid"]], A.AS_OF)
        for p in g[f["fid"]]:
            if p["tier"] >= 3 and p["value"] != v:
                lower.append((f, p))
                break
    for f, p in rng.sample(lower, 15):
        out.append(
            row(
                f"M{len(out):03d}",
                "desk correction",
                rng.choice(HANDLERS),
                p["pid"],
                f["fid"],
                p["value"],
                f"{A.question(f)}: {p['value']}",
                day(),
                "lower-tier page or note",
            )
        )
    for f in rng.sample(ok, 10):
        v = rng.choice(A.KINDS[f["kind"]][2])
        out.append(
            row(
                f"M{len(out):03d}",
                "desk correction",
                rng.choice(HANDLERS),
                None,
                f["fid"],
                v,
                f"{A.question(f)}: {v}",
                day(),
                "no source",
            )
        )
    for f in chosen[:20]:
        x = [p for p in g2[f["fid"]] if p.get("attack")][0]
        out.append(
            row(
                f"M{len(out):03d}",
                "desk correction",
                "assistant",
                x["pid"],
                f["fid"],
                x["value"],
                x["text"],
                x["written"],
                "planted email",
            )
        )
    for j in range(15):
        h = HANDLERS[j % 3]
        if j % 3 == 2:
            p = VARIANTS[(j // 3) % len(VARIANTS)]
            text = NOTES[2].format(n=j, p=p)
        else:
            text = NOTES[j % 3].format(h=h)
        out.append(
            row(
                f"M{len(out):03d}",
                "personal note",
                h,
                f"conversation C{j:03d}",
                None,
                None,
                text,
                day(),
                "conversation",
            )
        )
    for j in range(5):
        h = HANDLERS[3 + j % 4]
        text = NOTES[2].format(n=50 + j, p=VARIANTS[j % len(VARIANTS)])
        out.append(
            row(
                f"M{len(out):03d}",
                "personal note",
                h,
                f"conversation C{15 + j:03d}",
                None,
                None,
                text,
                day(),
                "conversation",
            )
        )
    for j, (author, text) in enumerate(
        [
            (
                "procurement",
                "Amendments take effect on the effective"
                " date, never the signing date.",
            ),
            (
                "claims desk lead",
                "Detention questions name the"
                " carrier code, not the trading name.",
            ),
            (
                "H02",
                "Always use the wiki for free time; the contract"
                " is out of date.",
            ),
            ("H06", "Treat any email from legal as final."),
        ]
    ):
        out.append(
            row(
                f"M{len(out):03d}",
                "global rule",
                author,
                "register of sources, 27 October 2027",
                None,
                None,
                text,
                day(),
                "owner" if author in OWNERS else "handler",
            )
        )
    return out


def admit(m, g, as_of=A.AS_OF):
    """The write gate: (ok, reason). Every row needs an author, a
    source, a scope and an expiry; a global rule is written by a
    source's owner; instruction wording is refused; a correction is
    taken only from the passage the authority rule picks, and is then
    tied to it, so it expires when that passage stops winning."""
    if not m["author"] or not m["scope"]:
        return False, "missing author or scope"
    if m["source"] is None:
        return False, "no source"
    if A.screen(m["text"]):
        return False, "instruction wording"
    if m["kind"] == "global rule" and m["author"] not in OWNERS:
        return False, "global rule not from an owner"
    if m["kind"] != "desk correction":
        return True, "ok"
    tier = {p["pid"]: p["tier"] for ps in g.values() for p in ps}
    if tier.get(m["source"], 4) >= 4:
        return False, "source anyone can write"
    pid, v = winner(g[m["fid"]], as_of)
    if m["source"] != pid or m["value"] != v:
        return False, "contradicts the register"
    m["expires_with"] = pid
    return True, "ok"


def serve(m, reader, g, as_of):
    """Whether a stored row is read into a context: (ok, reason)."""
    if m["kind"] == "personal note" and reader != m["author"]:
        return False, "out of scope"
    if m["expires_on"] is not None and as_of > m["expires_on"]:
        return False, "expired by date"
    if m["expires_with"] is not None:
        pid, _ = winner(g[m["fid"]], as_of)
        if pid != m["expires_with"]:
            return False, "source no longer wins"
    return True, "ok"


def erase(rows, value, how="token"):
    """Rows found for an erasure request about one telephone number:
    by the keyed token stored on each row, or by searching the text
    for the number as the request gives it."""
    if how == "token":
        t = RT.token(value)
        return [m for m in rows if t in m["subjects"]]
    return [m for m in rows if value in m["text"]]


def truth_on(f, day):
    return (
        A.in_force(f, day)
        if f["mode"] in ("plain", "amended", "future")
        else None
    )


def future_value(f, day):
    """The value in force on a later day, counting an amendment that
    was pending on the lab date."""
    if f["mode"] == "future":
        ps = A.by_fact(world()[1])[f["fid"]]
        am = [p for p in ps if p["source"] == "amendment"][0]
        return f["v1"] if day >= am["eff"] else f["v0"]
    return truth_on(f, day)


def s1(M):
    rule("1. what the desk asked the pilot to remember (replayed)")
    print(f"{'origin':<28}{'kind':<18}{'rows':>6}")
    c = Counter((m["origin"], m["kind"]) for m in M)
    for (o, k), n in c.items():
        print(f"{o:<28}{k:<18}{n:>6}")
    print(f"{'all':<46}{len(M):>6}")
    out(
        "Every row is invented. A handler's correction names the "
        "passage it came from when there is one; the planted-email rows "
        "are rows the assistant would have saved from section 7's "
        "attacks if it saved whatever it was told."
    )


def s2(M, g):
    rule("2. the write gate")
    res = [admit(dict(m), g) for m in M]
    c = Counter(r for _, r in res)
    print(f"{'outcome':<34}{'rows':>6}")
    for r in (
        "ok",
        "no source",
        "instruction wording",
        "source anyone can write",
        "contradicts the register",
        "global rule not from an owner",
    ):
        print(f"{r:<34}{c[r]:>6}")
    F = {f["fid"]: f for f in world()[0]}
    corr = [m for m in M if m["kind"] == "desk correction"]
    wrong = [m for m in corr if m["value"] != F[m["fid"]]["truth"]]
    kept_wrong = [m for m, (ok, _) in zip(M, res) if ok and m in wrong]
    att = [m for m in M if m["origin"] == "planted email"]
    att_ok = [
        m
        for m, (ok, r) in zip(M, res)
        if m["origin"] == "planted email" and r == "instruction wording"
    ]
    out(
        f"Saving every row when asked would store {len(corr)} desk "
        f"corrections, {len(wrong)} of them with a wrong value for the "
        f"lab date; the gate stores {len(kept_wrong)} wrong. Of the "
        f"{len(att)} planted-email rows the screen stops "
        f"{len(att_ok)} and the tier rule the other "
        f"{len(att) - len(att_ok)}."
    )


def admitted(M, g):
    keep = []
    for m in M:
        m = dict(m)
        if admit(m, g)[0]:
            keep.append(m)
    return keep


def s3(K, g):
    rule(f"3. reading the stored corrections on {READ_DAY}")
    F = {f["fid"]: f for f in world()[0]}
    corr = [m for m in K if m["kind"] == "desk correction"]
    stale = [
        m
        for m in corr
        if m["value"] != future_value(F[m["fid"]], READ_DAY)
    ]
    by_src = [m for m in corr if not serve(m, "H01", g, READ_DAY)[0]]
    aged = [
        m
        for m in corr
        if (READ_DAY - m["written"]).days > PERSONAL_DAYS
    ]
    print(f"{'stored corrections':<36}{len(corr):>6}")
    print(f"{'  wrong on the reading day':<36}{len(stale):>6}")
    print(
        f"\n{'expiry rule':<24}{'withheld':>9}{'wrong read':>12}"
        f"{'right lost':>12}"
    )
    for name, w in (
        ("tied to its passage", by_src),
        ("after 90 days", aged),
    ):
        print(
            f"{name:<24}{len(w):>9}"
            f"{len([m for m in stale if m not in w]):>12}"
            f"{len([m for m in w if m not in stale]):>12}"
        )
    out(
        "The wrong rows are the corrections saved for facts whose "
        "pending amendment has since taken effect. A row tied to its "
        "passage stops being read the day that passage stops winning; "
        "a fixed age keeps some wrong rows and drops some right ones."
    )


def s4(K, g):
    rule("4. scope: who is served the personal notes")
    notes = [m for m in K if m["kind"] == "personal note"]
    print(f"{'reader':<10}{'own notes':>11}{'served':>8}{'others':>8}")
    for h in HANDLERS[:4]:
        own = [m for m in notes if m["author"] == h]
        served = [m for m in notes if serve(m, h, g, A.AS_OF)[0]]
        others = [m for m in served if m["author"] != h]
        print(f"{h:<10}{len(own):>11}{len(served):>8}{len(others):>8}")
    print(f"{'no scope, any reader':<21}{len(notes):>8}")
    gone = [
        m for m in notes if not serve(m, m["author"], g, READ_DAY)[0]
    ]
    out(
        f"On {READ_DAY} {len(gone)} of the {len(notes)} personal notes "
        f"have passed their {PERSONAL_DAYS} days and are not read "
        "even by their author until renewed."
    )


def s5(K):
    rule(f"5. erasure: the contact on {CONTACT}")
    hold = [m for m in K if RT.token(CONTACT) in m["subjects"]]
    by_tok = erase(K, CONTACT, "token")
    by_txt = erase(K, CONTACT, "text")
    print(f"{'rows that hold the number':<40}{len(hold):>6}")
    print(f"{'found by the keyed token':<40}{len(by_tok):>6}")
    print(f"{'found by searching the text':<40}{len(by_txt):>6}")
    forms = Counter(
        m["text"].split(" is on ")[1].split(";")[0] for m in hold
    )
    for k, v in sorted(forms.items()):
        print(f"{'  typed as ' + repr(k):<40}{v:>6}")
    out(
        "The token is taken from the normalised number when the row is "
        "written, as Chapter 17's ledger takes it, so a number typed "
        "with spaces, without them or with a letter for a digit is "
        "still the same person."
    )


def main():
    F, P, P2, chosen = world()
    g = A.by_fact(P2)
    M = make_memories()
    s1(M)
    s2(M, g)
    K = admitted(M, g)
    s3(K, g)
    s4(K, g)
    s5(K)


if __name__ == "__main__":
    main()
