"""Chapter 19: drivers' voice notes as a channel.

A synthetic month of notes left by drivers when a consignee refuses,
or short-receives, a delivery. The fixture holds the words actually
spoken, with their times, the length of the recording and the dock
noise; a stand-in transcriber (not a speech model) substitutes and
drops words, misreads digits, and invents a fluent phrase in some
long silences, giving each word a time and a confidence. Its rates
are assumptions (configs/ch19.yaml), shaped by the published failure
modes the chapter cites; they are not measurements of any system.
"""
import datetime as dt
import random
import re
from dataclasses import dataclass

from . import mailthreads as MT
from . import personal as PE
from . import versions as V

DRIVERS = PE.PEOPLE[60:84]
NOTES = 300
WORD_MS = (280, 460)
INVENTED = (["thank", "you"], ["please", "call", "back"],
            ["delivery", "signed", "for"],
            ["two", "pallets", "refused"])
SOUNDALIKE = {"refused": "reviewed", "pallets": "palettes",
              "short": "sort", "damaged": "managed", "dock": "doc",
              "consignee": "consigning", "contact": "contract",
              "stop": "shop", "wrap": "rap", "torn": "turn"}
RATE = dict(sub=0.03, sub_noise=0.10, drop=0.01, drop_noise=0.03,
            digit=0.010, digit_noise=0.030, invent_after_ms=4000,
            invent=0.35, says_name=0.5, says_contact=0.4)
CODE = "asr-standin-v1"


@dataclass
class Note:
    nid: str
    driver: object
    when: dt.datetime
    ref: str
    pallets: int
    reason: str
    words: list          # [(word, start_ms, end_ms)] actually spoken
    speech_end: int
    length: int
    noise: float
    contact: object = None

    @property
    def audio_id(self):
        """The recording's content id (stands in for its bytes)."""
        return V.content_id(self.nid + "|" + " ".join(
            w for w, _, _ in self.words) + f"|{self.length}", "audio")


def _script(r, d, ref, p, reason, contact):
    s = []
    if r.random() < RATE["says_name"]:
        s += ["this", "is", d.first]
    s += ["at", "the", "stop", "for", "reference", ref]
    s += ["consignee", reason, str(p), "pallets"]
    if reason == "damaged":
        s += ["wrap", "torn", "on", "one"]
    if contact:
        s += ["contact", contact.first, contact.last, "on",
              contact.phone]
    s += ["back", "to", "the", "dock"]
    return s


def make_notes(seed=192, n=NOTES):
    r = random.Random(seed)
    out = []
    for i in range(n):
        d = r.choice(DRIVERS)
        ref = r.choice(MT.ORDERS)
        reason = r.choice(("refused", "short", "damaged"))
        p = r.randint(1, 6)
        c = r.choice(MT.CUSTOMERS) if r.random() < \
            RATE["says_contact"] else None
        t, ws = r.randint(300, 900), []
        for w in _script(r, d, ref, p, reason, c):
            dur = r.randint(*WORD_MS) * (3 if w[:1].isdigit() and
                                         len(w) > 3 else 1)
            ws.append((w, t, t + dur))
            t += dur + r.randint(40, 220)
        tail = r.choice([r.randint(400, 3000), r.randint(400, 3000),
                         r.randint(3000, 9000)])
        when = MT.START + dt.timedelta(minutes=r.randint(0, 26 * 1440))
        out.append(Note(f"vn-{i:03d}", d, when, ref, p, reason, ws, t,
                        t + tail, round(r.random(), 2), c))
    return out


def _misdigit(w, p, r):
    out = []
    for ch in w:
        if ch.isdigit() and r.random() < p:
            ch = str((int(ch) + r.choice([1, 3, 5, 7, 9])) % 10)
        out.append(ch)
    return "".join(out)


def transcribe(note, seed=193, code=CODE):
    """The stand-in transcriber: [(word, start, end, confidence)]."""
    r = random.Random(f"{seed}/{note.nid}/{code}")
    nz = note.noise if code == CODE else note.noise * 0.6
    ps = RATE["sub"] + RATE["sub_noise"] * nz
    pd = RATE["drop"] + RATE["drop_noise"] * nz
    pg = RATE["digit"] + RATE["digit_noise"] * nz
    out = []
    for w, a, b in note.words:
        if r.random() < pd:
            continue
        if any(ch.isdigit() for ch in w):
            got = _misdigit(w, pg, r)
        elif r.random() < ps:
            got = SOUNDALIKE.get(w, w[:-1] if len(w) > 3 else w)
        else:
            got = w
        c = r.uniform(0.80, 0.99) if got == w else r.uniform(0.45, 0.95)
        out.append((got, a, b, round(c, 3)))
    tail = note.length - note.speech_end
    if tail > RATE["invent_after_ms"] and r.random() < RATE["invent"]:
        t = note.speech_end + r.randint(600, 1500)
        for w in r.choice(INVENTED):
            out.append((w, t, t + 300, round(r.uniform(0.80, 0.98), 3)))
            t += 340
    return out


def wer(ref, hyp):
    """Word error rate parts by edit distance: (S, D, I, N)."""
    n, m = len(ref), len(hyp)
    d = [[(0, 0, 0, 0)] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = (i, 0, i, 0)
    for j in range(1, m + 1):
        d[0][j] = (j, 0, 0, j)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c, s, dl, ins = d[i - 1][j - 1]
            same = ref[i - 1] == hyp[j - 1]
            best = (c + (not same), s + (not same), dl, ins)
            c, s, dl, ins = d[i - 1][j]
            if c + 1 < best[0]:
                best = (c + 1, s, dl + 1, ins)
            c, s, dl, ins = d[i][j - 1]
            if c + 1 < best[0]:
                best = (c + 1, s, dl, ins + 1)
            d[i][j] = best
    _, s, dl, ins = d[n][m]
    return s, dl, ins, n


def evidence(tr, note, pad=250):
    """A transcript word's address is a span of the recording. Words
    whose span lies after the speech ended point at silence: they have
    no evidence, whatever their confidence."""
    return [w for w in tr if w[1] > note.speech_end + pad]


def heard_ref(tr):
    for w in tr:
        if MT.REF.fullmatch(w[0]):
            return w[0]
    return None


def heard_count(tr):
    """The first figure before the word that names the unit."""
    for i in range(len(tr) - 1):
        if tr[i][0].isdigit() and tr[i + 1][0].startswith(("pal",)):
            return int(tr[i][0])
    return None


PHONE = re.compile(r"^\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}$")


def personal_spans(tr, names):
    """Spans of a transcript to silence in the recording: phone-shaped
    words, and words of names on a known list (Chapter 17's approach,
    on words with times rather than boxes)."""
    known = {x for n in names for x in n.split()}
    return [(a, b) for w, a, b, _ in tr
            if PHONE.match(w) or w in known]
