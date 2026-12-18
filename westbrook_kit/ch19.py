"""Chapter 19 lab: emails, voice notes and photographs from the dock.

Run: python -m westbrook_kit.ch19
Sections: 1 three channels; 2 email threads; 3 what a thread says;
4 voice notes and their transcripts; 5 photographs and their clocks;
6 faces and the masking policies; 7 personal data in what was said;
8 one record across channels and an erasure; 9 the month in volumes.
No model, speech recogniser or face detector is called. Messages,
recordings, photographs, people and every rate are invented.
"""
import statistics
import textwrap
from collections import Counter

from . import dockphotos as D
from . import mailthreads as MT
from . import versions as V
from . import voicenotes as N

MONTH = dict(messages=6000, notes=2400, photos=9000)   # assumed
POLICIES = {
    "A whole photo": dict(),
    "B boxes, no pad": dict(fill="box", pad=0),
    "C boxes, pad 40": dict(fill="box", pad=40),
    "D crop + boxes": dict(crop=True, fill="box", pad=40),
    "E crop + blur": dict(crop=True, fill="blur", pad=40),
}
_C = {}


def say(s=""):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_long_words=False) if len(s) > 72 else s)


def mail():
    if "m" not in _C:
        ths, inbox = MT.make_threads(drivers=N.DRIVERS)
        _C["m"] = ths, inbox, MT.dedupe(inbox)
    return _C["m"]


def notes():
    if "n" not in _C:
        ns = N.make_notes()
        _C["n"] = ns, {n.nid: N.transcribe(n) for n in ns}
    return _C["n"]


def photos():
    if "p" not in _C:
        _C["p"] = D.make_photos()
    return _C["p"]


def note_stats(ns, trs):
    s = d = i = t = 0
    for n in ns:
        a, b, c, m = N.wer([w for w, _, _ in n.words],
                           [w[0] for w in trs[n.nid]])
        s, d, i, t = s + a, d + b, i + c, t + m
    return s, d, i, t


def checks(ns, trs, gate=0.70):
    orders = set(MT.ORDERS)
    out = Counter()
    for n in ns:
        tr = trs[n.nid]
        h = N.heard_ref(tr)
        inv = N.evidence(tr, n)
        out["ref_right"] += h == n.ref
        out["count_right"] += N.heard_count(tr) == n.pallets
        if h != n.ref:
            out["ref_wrong"] += 1
            out["ref_caught"] += h not in orders
        if inv:
            out["invented"] += 1
            out["invented_low"] += any(w[3] < gate for w in inv)
            out["invented_words"] += len(inv)
        out["low_conf_notes"] += any(w[3] < gate for w in tr)
    return out


def store():
    """Every channel's versions and steps in one provenance store."""
    if "st" in _C:
        return _C["st"]
    st = V.ProvStore()
    ths, _, msgs = mail()
    keep = {m.mid for m in msgs}
    a_thr = st.activity("thread", "threader@headers+subject+ref",
                        V.policy_hash({"key": "ref"}), "2026-12-11")
    a_ext = st.activity("extract", "count@latest-customer",
                        V.policy_hash({"rule": "latest"}), "2026-12-11")
    for th in ths:
        prev = None
        vs = MT.thread_versions(th)
        for m, v in zip(th.msgs, vs):
            if m.mid not in keep:
                continue
            e = st.entity("message", m.mid + m.body, f"T{th.tid}")
            for a in m.attach:
                st.record(st.activity("attach", "mime@1"), [e],
                          [st.entity("attachment", a, f"T{th.tid}")])
            tv = st.entity("thread", v, f"T{th.tid}")
            st.record(a_thr, [e] + ([prev] if prev else []), [tv])
            prev = tv
        val = st.entity("value", f"{th.tid}:{th.pallets[-1]}",
                        f"T{th.tid}", key=V.KEY)
        st.record(a_ext, [prev], [val])
    ns, trs = notes()
    a_tr = st.activity("transcribe", N.CODE, V.policy_hash(N.RATE),
                       "2026-12-11")
    for n in ns:
        au = st.entity("audio", n.audio_id, n.nid, driver=n.driver.pid)
        tx = st.entity("transcript", " ".join(w[0] for w in
                                              trs[n.nid]), n.nid)
        st.record(a_tr, [au], [tx])
        st.record(a_ext, [tx], [st.entity(
            "value", f"{n.nid}:{N.heard_ref(trs[n.nid])}", n.nid,
            key=V.KEY)])
    ps, _ = photos()
    pol = POLICIES["D crop + boxes"]
    a_m = st.activity("mask", "mask@1", V.policy_hash(pol),
                      "2026-12-11")
    a_c = st.activity("crop", "claims-tool@4", "", "2026-12-11")
    a_f = st.activity("flag", "damage-standin@1",
                      V.policy_hash(D.FLAG), "2026-12-11")
    for ph in ps:
        o = st.entity("photo", ph.bytes_id, ph.shipment,
                      device=ph.device, exif=ph.exif_local,
                      offset=ph.offset, driver=ph.driver.pid)
        mk = st.entity("masked", ph.bytes_id + "|D", ph.shipment)
        st.record(a_m, [o], [mk])
        if D.damage_flag(ph):
            st.record(a_f, [mk], [st.entity("flag", ph.pid,
                                            ph.shipment)])
        if int(ph.bytes_id, 16) % 100 < 100 * D.RATE["crop"]:
            st.record(a_c, [o], [st.entity("crop", ph.bytes_id + "|c",
                                           ph.shipment)])
    _C["st"] = st
    return st


def main():
    ths, inbox, msgs = mail()
    ns, trs = notes()
    ps, seals = photos()
    say("== 1. Three channels")
    say(f"email: {len(ths)} threads, {len(inbox)} deliveries, "
        f"{len(msgs)} distinct Message-IDs ({len(inbox) - len(msgs)} "
        f"relay duplicates)")
    mins = sum(n.length for n in ns) / 60000
    say(f"voice: {len(ns)} notes, {mins:.0f} minutes, "
        f"{len({n.driver.pid for n in ns})} drivers")
    say(f"photos: {len(ps)} photographs from {len(D.DEVICES)} devices, "
        f"{len(seals)} trailers sealed")

    say("== 2. Email threads")
    say(f"{'method':<28}{'exact':>7}{'merged':>8}{'split':>7}")
    for name, args in (("headers", (True, False, False)),
                       ("subject only", (False, True, False)),
                       ("headers, then subject", (True, True, False)),
                       ("headers, subject + ref", (True, True, True))):
        e, m, s = MT.score(MT.thread_by(msgs, *args), ths)
        say(f"{name:<28}{e:>7}{m:>8}{s:>7}")
    nohead = sum(1 for m in msgs
                 if not m.irt and m.subject.startswith("Re:"))
    gen = sum(1 for t in ths if MT.base_subject(t.msgs[0].subject)
              in MT.GENERIC)
    say(f"replies without reply headers {nohead}; threads with a "
        f"generic subject {gen}")
    dup_ref = sum(c - 1 for c in Counter(t.ref for t in ths).values()
                  if c > 1)
    say(f"threads sharing an order reference with another: {dup_ref}")

    say("== 3. What a thread says")
    tw = sum(MT.words(m.body) for m in msgs)
    nw = sum(MT.words(MT.strip_quotes(m.body)) for m in msgs)
    say(f"words {tw}, of which quoted {tw - nw} ({1 - nw / tw:.1%}); "
        f"new text {nw}")
    corr = [t for t in ths if len(t.pallets) > 1]
    say(f"threads whose count was corrected later: {len(corr)}")
    for f in (MT.count_first, MT.count_last_in_body,
              MT.count_latest_customer):
        ok = sum(f(t) == t.pallets[-1] for t in ths)
        okc = sum(f(t) == t.pallets[-1] for t in corr)
        say(f"  {f.__name__:<24} right {ok:>3} of {len(ths)}; "
            f"corrected {okc:>2} of {len(corr)}")
    orders = set(MT.ORDERS)
    typed = [t for t in ths if t.ref not in t.msgs[0].new]
    caught = sum(MT.REF.findall(t.msgs[0].new)[0] not in orders
                 for t in typed)
    fixed = sum(any(t.ref in m.new for m in t.msgs if not m.customer)
                for t in typed)
    say(f"references mistyped {len(typed)}; not in the order table "
        f"{caught}; corrected in an agent's reply {fixed}")
    att = [a for m in msgs for a in m.attach]
    say(f"attachments {len(att)}, distinct by content {len(set(att))}")
    stale = sum(1 for t in corr if len(t.msgs) > 1)
    vers = sum(len(t.msgs) for t in ths)
    say(f"thread versions {vers}; claims opened on version 1 whose "
        f"count later changed {stale}")

    say("== 4. Voice notes and their transcripts")
    s, d, i, t = note_stats(ns, trs)
    say(f"words spoken {t}; substituted {s}, dropped {d}, inserted {i}"
        f"; WER {(s + d + i) / t:.1%}")
    c = checks(ns, trs)
    say(f"reference heard right {c['ref_right']} of {len(ns)}; count "
        f"right {c['count_right']}")
    say(f"reference wrong {c['ref_wrong']}; not in the order table "
        f"{c['ref_caught']}")
    say(f"notes with words in silence {c['invented']} "
        f"({c['invented_words']} words); of those, any word under "
        f"0.70 confidence {c['invented_low']}")
    say(f"notes with any word under 0.70: {c['low_conf_notes']}")
    confs = [w[3] for n in ns for w in N.evidence(trs[n.nid], n)]
    say(f"invented words' median confidence "
        f"{statistics.median(confs):.2f}")
    tr2 = {n.nid: N.transcribe(n, code="asr-standin-v2") for n in ns}
    ch = sum(1 for n in ns if [w[0] for w in tr2[n.nid]] !=
             [w[0] for w in trs[n.nid]])
    chr_ = sum(1 for n in ns if N.heard_ref(tr2[n.nid]) !=
               N.heard_ref(trs[n.nid]))
    s2, d2, i2, t2 = note_stats(ns, tr2)
    ok2 = sum(N.heard_ref(tr2[n.nid]) == n.ref for n in ns)
    say(f"transcriber v2: {ch} transcripts change, {chr_} references; "
        f"WER {(s2 + d2 + i2) / t2:.1%}; reference right {ok2}")

    say("== 5. Photographs and their clocks")
    p0 = sum(D.placed(p, seals, D.read_time(p)) for p in ps)
    say(f"placed before their seal by metadata as written: {p0} of "
        f"{len(ps)}")
    by = Counter(p.device for p in ps if not D.placed(p, seals,
                                                     D.read_time(p)))
    say("not placed, by device: " + ", ".join(
        f"{k} {v}" for k, v in sorted(by.items())))
    sh = D.clock_shifts(ps, seals)
    say("device clocks learnt from the WMS seals (minutes): " +
        ", ".join(f"{k} {v:+d}" for k, v in sorted(sh.items())))
    p1 = sum(D.placed(p, seals, D.read_time(p, device_shift=sh))
             for p in ps)
    say(f"placed with the learnt corrections: {p1} of {len(ps)}")
    nz = sum(1 for p in ps if not p.offset)
    say(f"no zone offset written: {nz}; with a position: "
        f"{sum(1 for p in ps if p.gps)}")
    st = store()
    crops = [e for e in st.ent.values() if e.kind == "crop"]
    found = sum(1 for e in crops if any(
        st.ent[a].kind == "photo" and st.ent[a].attrs.get("exif")
        for a in st.ancestors(e.eid)))
    say(f"claims-desk crops {len(crops)}: metadata in the copy 0; "
        f"time recovered through the record {found}")
    missing = len(seals) - len({p.shipment for p in ps})
    say(f"sealed trailers with no photograph {missing}; burst "
        f"repeats {len(D.near_repeats(ps))}; dark or blurred "
        f"{sum(p.sharp < 0.35 for p in ps)}")

    say("== 6. Faces and the masking policies")
    wf = [p for p in ps if p.faces]
    nf = sum(len(p.faces) for p in ps)
    say(f"photos with a face {len(wf)}; faces {nf}"
        f"; people {len({f.person.pid for p in ps for f in p.faces})}")
    say(f"{'policy':<18}{'photos':>8}{'faces':>7}{'people':>8}"
        f"{'blurred':>9}{'damage':>8}")
    for name, pol in POLICIES.items():
        ms = [D.mask(p, pol) for p in ps]
        say(f"{name:<18}{sum(bool(m['shown']) for m in ms):>8}"
            f"{sum(len(m['shown']) for m in ms):>7}"
            f"{len({f.person.pid for m in ms for f in m['shown']}):>8}"
            f"{sum(len(m['reversible']) for m in ms):>9}"
            f"{sum(m['hidden'] for m in ms):>8}")
    say("photos = with a face still visible; blurred = covered only "
        "by a reversible blur; damage = a mask over the damage")
    dmg = sum(1 for p in ps if p.damage)
    fl = [p for p in ps if D.damage_flag(p)]
    say(f"damage in {dmg} photos; stand-in flags {len(fl)}, of which "
        f"true {sum(1 for p in fl if p.damage)}")

    say("== 7. Personal data in what was said")
    spoken = [n for n in ns if n.contact]
    names = [c.name for c in MT.CUSTOMERS]
    hits = ph_ok = nm_ok = 0
    for n in spoken:
        tr = trs[n.nid]
        sp = N.personal_spans(tr, names)
        truth = [(a, b) for w, a, b in n.words
                 if w in (n.contact.first, n.contact.last,
                          n.contact.phone)]
        hits += sum(1 for x in truth if x in sp)
        heard = [w[0] for w in tr]
        ph_ok += n.contact.phone in heard
        nm_ok += n.contact.last in heard
    say(f"notes naming a contact {len(spoken)}; phone heard exactly "
        f"{ph_ok}; surname heard exactly {nm_ok}")
    say(f"spans to silence found {hits} of {3 * len(spoken)}")
    said = sum(1 for n in ns if n.words[0][0] == "this")
    say(f"drivers who say their own name {said} of {len(ns)}; every "
        f"recording carries its driver's voice: {len(ns)}")

    say("== 8. One record across channels, and an erasure")
    n_ent = Counter(e.kind for e in st.ent.values())
    say("entities: " + ", ".join(f"{k} {v}" for k, v in
                                 sorted(n_ent.items())))
    drv = Counter(n.driver.pid for n in ns).most_common(1)[0][0]
    person = next(p for p in N.DRIVERS if p.pid == drv)
    say(f"subject: driver {drv}")
    em = [m for m in msgs if person.name in m.body]
    em_new = [m for m in em if person.name in m.new]
    say(f"emails holding the name {len(em)} (written there "
        f"{len(em_new)}, quoted copies {len(em) - len(em_new)}); "
        f"text search finds {len(em)}")
    mine = [n for n in ns if n.driver.pid == drv]
    srch = [n for n in mine if any(w[0] == person.first
                                   for w in trs[n.nid])]
    rec = [e for e in st.ent.values() if e.kind == "audio" and
           e.attrs.get("driver") == drv]
    say(f"voice notes by the driver {len(mine)}: text search finds "
        f"{len(srch)}; the record finds {len(rec)} recordings")
    face = [p for p in ps if any(f.person.pid == drv for f in p.faces)]
    cand = [e for e in st.ent.values() if e.kind == "photo" and
            e.attrs.get("driver") == drv]
    say(f"photos showing the driver {len(face)}: text search finds 0;"
        f" the record names {len(cand)} photos of the driver's loads "
        f"for a person to look at")
    desc = set()
    for e in rec + cand:
        desc |= set(st.descendants(e.eid))
    say("descendants to rebuild or remove: " + ", ".join(
        f"{k} {v}" for k, v in sorted(st.by_kind(desc).items())))

    say("== 9. The month in volumes")
    n_rec, b = st.size()
    items = len(msgs) + len(ns) + len(ps)
    say(f"records {n_rec}, {b:,} bytes; per item {b / items:,.0f} "
        f"bytes")
    scale = {"messages": len(msgs), "notes": len(ns), "photos": len(ps)}
    for k, v in MONTH.items():
        say(f"  {k:<9} {v:>6,} a month (assumed); lab {scale[k]}")
    held = [n for n in ns if N.heard_ref(trs[n.nid]) not in orders
            or N.evidence(trs[n.nid], n)]
    q_n = len(held) / len(ns) * MONTH["notes"]
    q_p = len(fl) / len(ps) * MONTH["photos"]
    q_f = sum(bool(D.mask(p, POLICIES["D crop + boxes"])["shown"])
              for p in ps) / len(ps) * MONTH["photos"]
    say(f"voice notes held for a person: {len(held)} in the lab, about "
        f"{q_n:,.0f} a month")
    say(f"damage flags to the claims desk: about {q_p:,.0f} a month")
    say(f"photos leaving with a visible face under D: about "
        f"{q_f:,.0f} a month")


if __name__ == "__main__":
    main()
