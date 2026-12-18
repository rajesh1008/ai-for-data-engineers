"""Chapter 19 worked exercises.
Run: python -m westbrook_kit.ch19_exercises
Every message, recording, photograph and rate is invented."""
import datetime as dt
import statistics

from . import ch19 as L
from . import dockphotos as D
from . import mailthreads as MT
from . import validation as VA
from . import voicenotes as N

say = L.say


def five_messages():
    """Exercise 19.1's hand-made inbox: one thread of four messages,
    one reply without reply headers, and a stranger with the same
    generic subject."""
    t0 = dt.datetime(2026, 12, 14, 9, 0)
    mk = lambda mid, th, subj, irt, refs, body, h: MT.Msg(
        mid, th, "x", t0 + dt.timedelta(hours=h), subj, irt, refs,
        body, "", (), True)
    a = mk("<a@m>", 1, "Delivery problem", "", (),
           "WB-4711002: 3 pallets refused.", 0)
    b = mk("<b@w>", 1, "Re: Delivery problem", "<a@m>", ("<a@m>",),
           "Logged WB-4711002.", 1)
    c = mk("<c@m>", 1, "Re: Delivery problem", "", (),
           "Correction: 2 pallets. WB-4711002", 2)
    d = mk("<d@w>", 1, "Re: Delivery problem", "<c@m>", ("<c@m>",),
           "Updated WB-4711002 to 2.", 3)
    x = mk("<x@m>", 2, "Delivery problem", "", (),
           "WB-5820019: 1 pallet damaged.", 4)
    return [a, b, c, d, x]


def ex1():
    say("== Exercise 19.1: five messages, three ways to thread them")
    msgs = five_messages()
    for name, args in (("headers", (True, False, False)),
                       ("headers, then subject", (True, True, False)),
                       ("headers, subject + ref", (True, True, True))):
        g = MT.thread_by(msgs, *args)
        txt = " | ".join(" ".join(sorted(m[1] for m in grp))
                         for grp in sorted(g, key=lambda s: min(s)))
        say(f"{name:<24} {txt}")


def ex2():
    say("== Exercise 19.2: word error rate on one note")
    ns, trs = L.notes()
    n = next(n for n in ns if N.evidence(trs[n.nid], n) and
             n.contact is None and len(n.words) < 20)
    ref = [w for w, _, _ in n.words]
    hyp = [w[0] for w in trs[n.nid]]
    say("spoken: " + " ".join(ref))
    say("heard:  " + " ".join(hyp))
    s, d, i, t = N.wer(ref, hyp)
    say(f"S {s}, D {d}, I {i}, N {t}: WER {(s + d + i) / t:.1%}")
    inv = N.evidence(trs[n.nid], n)
    say(f"speech ends at {n.speech_end} ms of {n.length}; words after "
        f"it: " + ", ".join(f"{w[0]} ({w[3]:.2f})" for w in inv))


def ex3():
    say("== Exercise 19.3: a device's clock from the seals")
    ps, seals = L.photos()
    for dev in ("D01", "D13", "D14"):
        g = [(seals[p.shipment] - D.read_time(p)).total_seconds() / 60
             for p in ps if p.device == dev]
        say(f"{dev}: {len(g)} photos, seal minus photo median "
            f"{statistics.median(g):+.1f} min, range "
            f"{min(g):+.0f} to {max(g):+.0f}")


def ex4():
    say("== Exercise 19.4: how many notes must a person hear?")
    ns, trs = L.notes()
    sample = ns[::5][:60]
    wrong = sum(1 for n in sample
                if N.heard_ref(trs[n.nid]) != n.ref or
                N.heard_count(trs[n.nid]) != n.pallets)
    say(f"listened {len(sample)}, key value wrong in {wrong}: rate "
        f"{wrong / len(sample):.1%}, 95% upper bound "
        f"{VA.upper_bound(wrong, len(sample)):.1%}")
    for k in (0, 1):
        n = next(n for n in range(10, 400)
                 if VA.upper_bound(k, n) <= 0.05)
        say(f"to bound the rate under 5% with {k} wrong: {n} notes")


def ex5():
    say("== Exercise 19.5: the padding of a face box")
    ps, _ = L.photos()
    say(f"{'pad':>5}{'photos with a face':>20}{'damage masked':>15}")
    for pad in (0, 20, 40, 60, 80, 120):
        ms = [D.mask(p, dict(crop=True, fill="box", pad=pad))
              for p in ps]
        say(f"{pad:>5}{sum(bool(m['shown']) for m in ms):>20}"
            f"{sum(m['hidden'] for m in ms):>15}")


def ex6():
    say("== Exercise 19.6: a transcriber upgrade")
    ns, trs = L.notes()
    tr2 = {n.nid: N.transcribe(n, code="asr-standin-v2") for n in ns}
    r1 = {n.nid: N.heard_ref(trs[n.nid]) == n.ref for n in ns}
    r2 = {n.nid: N.heard_ref(tr2[n.nid]) == n.ref for n in ns}
    fixed = sum(1 for k in r1 if r2[k] and not r1[k])
    broke = sum(1 for k in r1 if r1[k] and not r2[k])
    inv2 = sum(1 for n in ns if N.evidence(tr2[n.nid], n))
    say(f"references right: v1 {sum(r1.values())}, v2 "
        f"{sum(r2.values())}; fixed {fixed}, broken {broke}")
    say(f"notes with words in silence: v1 "
        f"{sum(1 for n in ns if N.evidence(trs[n.nid], n))}, v2 {inv2}")


def main():
    for f in (ex1, ex2, ex3, ex4, ex5, ex6):
        f()


if __name__ == "__main__":
    main()
