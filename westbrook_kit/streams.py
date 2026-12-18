"""Streams, event time and state (Chapter 10).

Three continuous feeds at Westbrook and what an event-time pipeline
must decide about each: the carriers' geofence events at the Joliet
gate (event time, watermarks, windows, late data), the carriers' EDI
estimates for Pellham Foods' loads (keyed state, ordering, a delay
alert with an effect outside the pipeline), and the state such a job
keeps. Everything is deterministic (seeded) and synthetic; no model is
called. The one "model" here, `draft_text`, is a stand-in that words
the same alert differently on each call, as a sampled model may.

Sections: 1 the gate day; 2 watermarks; 3 windows and late data;
4 answers that carry their completeness; 5 the estimate stream and
delay alerts; 6 crashes and effects; 7 state retention; 8 stream
cards; 9 Harrow & Pike sessions; 10 Saltmarsh's recompute.
"""
from __future__ import annotations

import random
import zlib
from dataclasses import dataclass, field

from . import feeds as F

HOUR = 60
START, END = 360, 1080               # 06:00 to 18:00
CARRIERS = ("Lakeshore Line", "Ridgeway Haulage", "Prairie Express",
            "Kestrel Freight")
GRACE = 15                           # on time: at the gate by appt + 15
BOUND = 10                           # watermark lag behind max event
IDLE_TIMEOUT = 15                    # minutes before a carrier is idle
OUTAGE = (785, 900)                  # Kestrel's gateway, 13:05 to 15:00


# ------------------------------------------------------ 1. the gate day
@dataclass(frozen=True)
class Arrival:
    load: str
    carrier: str
    event: int        # minute the truck crossed the Joliet geofence
    seen: int         # minute the event reached Westbrook's stream
    appt: int         # the load's appointment at the gate
    cause: str = ""   # why it was delayed, if it was

    @property
    def missed(self):
        return self.event > self.appt + GRACE


def gate_day(seed=10, per_carrier=120, dead_zone=0.06):
    """Monday 20 July 2026 at Joliet. Each carrier's in-cab devices
    report a geofence crossing within 0 to 2 minutes, except a share
    that cross a stretch without coverage and buffer for 20 to 90
    minutes. Kestrel Freight's telematics gateway is down from 13:05
    to 15:00; its backlog arrives from 15:00 onwards."""
    r = random.Random(seed)
    rows = []
    for c in CARRIERS:
        for _ in range(per_carrier):
            ev = int(r.triangular(START, END - 1, 690))
            appt = ev + int(r.gauss(4, 16))
            d = r.randint(20, 90) if r.random() < dead_zone \
                else r.randint(0, 2)
            seen, why = ev + d, "no coverage" if d >= 20 else ""
            if c == "Kestrel Freight" and OUTAGE[0] <= seen < OUTAGE[1]:
                seen = OUTAGE[1] + (seen - OUTAGE[0]) // 15
                why = "gateway backlog"
            rows.append((ev, c, seen, appt, why))
    rows.sort()
    return [Arrival(f"JL-{i + 1:04d}", *row[1:2], row[0], *row[2:])
            for i, row in enumerate(rows)]


def redeliver(arrivals, seed, dead_zone=0.06):
    """The same trucks, the same crossings, delivered to the stream
    with fresh network delays: the replay a grader should run."""
    r = random.Random(seed)
    out = []
    for a in arrivals:
        d = r.randint(20, 90) if r.random() < dead_zone \
            else r.randint(0, 2)
        seen, why = a.event + d, "no coverage" if d >= 20 else ""
        if a.carrier == "Kestrel Freight" \
                and OUTAGE[0] <= seen < OUTAGE[1]:
            seen = OUTAGE[1] + (seen - OUTAGE[0]) // 15
            why = "gateway backlog"
        out.append(Arrival(a.load, a.carrier, a.event, seen, a.appt,
                           why))
    return out


def truth(arrivals, size=HOUR):
    """Per event-time window: (arrivals, missed appointments)."""
    out = {w: [0, 0] for w in range(START, END, size)}
    for a in arrivals:
        w = a.event // size * size
        out[w][0] += 1
        out[w][1] += a.missed
    return {w: tuple(v) for w, v in out.items()}


def by_processing_time(arrivals, size=HOUR):
    """The dashboard as built: count what arrived in each clock hour."""
    out = {w: [0, 0] for w in range(START, END + 2 * HOUR, size)}
    for a in arrivals:
        w = a.seen // size * size
        out[w][0] += 1
        out[w][1] += a.missed
    return {w: tuple(v) for w, v in out.items()}


# ------------------------------------------------------ 2. watermarks
class Watermark:
    """Per-carrier watermarks; the job's watermark is their minimum,
    over carriers that are not idle. It never moves backwards."""

    def __init__(self, bound=BOUND, idle=None):
        self.bound, self.idle = bound, idle
        self.top, self.last, self.value = {}, {}, None

    def observe(self, carrier, event, now):
        self.top[carrier] = max(self.top.get(carrier, event), event)
        self.last[carrier] = now

    def heartbeat(self, carrier, now, transit=2):
        """The carrier's gateway is alive and has forwarded everything
        older than `transit` minutes, so its watermark may move even
        when no truck arrives."""
        self.observe(carrier, now - transit, now)

    def advance(self, now):
        live = [c for c in CARRIERS if c in self.top
                and (self.idle is None
                     or now - self.last[c] < self.idle)]
        if self.idle is None and len(self.top) < len(CARRIERS):
            return self.value
        if live:
            wm = min(self.top[c] for c in live) - self.bound
            if self.value is None or wm > self.value:
                self.value = wm
        return self.value


# ------------------------------------------- 3. windows and late data
@dataclass
class Emit:
    t: int            # processing minute the result left the job
    window: int
    count: tuple
    kind: str         # "on time", "update" or "final"


def heartbeats(every=5):
    """Each carrier's gateway sends a heartbeat every five minutes,
    except Kestrel's while it is down and until its backlog is sent."""
    down = (OUTAGE[0], OUTAGE[1] + 10)
    return [(t, c) for t in range(START, END + 3 * HOUR, every)
            for c in CARRIERS
            if not (c == "Kestrel Freight" and down[0] <= t < down[1])]


def timeline(arrivals, beats=False):
    feed = [(a.seen, 1, a.event, a) for a in arrivals]
    if beats:
        feed += [(t, 0, t, c) for t, c in heartbeats()]
    return [(x[0], x[3]) for x in sorted(feed, key=lambda x: x[:3])]


def event_windows(arrivals, bound=BOUND, idle=None, lateness=0,
                  size=HOUR, beats=False):
    """Tumbling event-time windows. A window fires when the watermark
    passes its end; a late arrival updates it until the watermark
    passes end + lateness; after that it is dropped to a side output.
    Returns (emits, dropped, peak windows held in state)."""
    wm = Watermark(bound, idle)
    held, fired, emits, dropped, peak = {}, set(), [], [], 0
    for now, a in timeline(arrivals, beats):
        if isinstance(a, str):
            wm.heartbeat(a, now)
            mark = wm.advance(now)
        else:
            w = a.event // size * size
            mark = wm.value
            if mark is not None and w + size + lateness <= mark:
                dropped.append(a)
            else:
                c = held.setdefault(w, [0, 0])
                c[0] += 1
                c[1] += a.missed
                if w in fired:
                    emits.append(Emit(now, w, tuple(c), "update"))
            wm.observe(a.carrier, a.event, now)
            mark = wm.advance(now)
        for w in sorted(held):
            if w not in fired and mark is not None and w + size <= mark:
                fired.add(w)
                emits.append(Emit(now, w, tuple(held[w]), "on time"))
        for w in [w for w in held if mark is not None
                  and w + size + lateness <= mark]:
            del held[w]
        peak = max(peak, len(held))
    t_end = max(a.seen for a in arrivals)
    for w in sorted(held):
        if w not in fired:
            emits.append(Emit(t_end, w, tuple(held[w]), "final"))
    return emits, dropped, peak


def latest(emits):
    out = {}
    for e in emits:
        out[e.window] = e.count
    return out


def score(emits, dropped, peak, arrivals, size=HOUR):
    """Final error against the truth, result latency and updates."""
    tr, got = truth(arrivals, size), latest(emits)
    err = sum(abs(got.get(w, (0, 0))[0] - tr[w][0]) for w in tr)
    err_m = sum(abs(got.get(w, (0, 0))[1] - tr[w][1]) for w in tr)
    first = {}
    for e in emits:
        first.setdefault(e.window, e.t - (e.window + size))
    lat = sorted(first.values())
    return {"dropped": len(dropped), "err": err, "err_missed": err_m,
            "median_latency": lat[len(lat) // 2],
            "max_latency": lat[-1],
            "updates": sum(e.kind == "update" for e in emits),
            "peak_windows": peak}


STRATEGIES = (
    ("A wait for every carrier", dict(bound=BOUND)),
    ("B idle after 15 min", dict(bound=BOUND, idle=IDLE_TIMEOUT)),
    ("C idle 15, bound 100", dict(bound=100, idle=IDLE_TIMEOUT)),
    ("D heartbeats", dict(bound=BOUND, beats=True)),
    ("E heartbeats, late 120", dict(bound=BOUND, beats=True,
                                    lateness=120)),
)


def causes(dropped):
    """Why each dropped arrival was late."""
    out = {"gateway backlog": 0, "no coverage": 0, "other": 0}
    for a in dropped:
        out[a.cause or "other"] += 1
    return out


# ------------------------- 4. answers that carry their completeness
def watermark_at(arrivals, t, **kw):
    """The job's watermark at processing minute t."""
    wm = Watermark(kw.get("bound", BOUND), kw.get("idle"))
    for now, a in timeline(arrivals, kw.get("beats", False)):
        if now > t:
            break
        if isinstance(a, str):
            wm.heartbeat(a, now)
        else:
            wm.observe(a.carrier, a.event, now)
        wm.advance(now)
    return wm.value


POLICIES = {"clock": None,
            "window": dict(bound=BOUND, idle=IDLE_TIMEOUT),
            "watermark": dict(bound=BOUND, beats=True, lateness=120)}


def answers(arrivals, policy, every=15, size=HOUR):
    """The Joliet yard lead asks every 15 minutes: how many inbound
    loads missed their appointment in the last full clock hour?
    'clock' counts what arrived in that hour; 'window' answers from
    the event-time window as it stands; 'watermark' answers only once
    the watermark, moved by heartbeats, has passed the hour's end, and
    otherwise says how far the data is complete. Returns (answered,
    wrong, declined)."""
    tr, kw = truth(arrivals, size), POLICIES[policy]
    emits = event_windows(arrivals, **kw)[0] if kw else []
    answered = wrong = declined = 0
    for t in range(START + size, END + every, every):
        w = t // size * size - size
        if policy == "clock":
            got = sum(a.missed for a in arrivals
                      if w <= a.seen < w + size and a.seen <= t)
        else:
            mark = watermark_at(arrivals, t, **kw)
            if policy == "watermark" and (mark is None
                                          or mark < w + size):
                declined += 1
                continue
            now = [e for e in emits if e.window == w and e.t <= t]
            got = now[-1].count[1] if now else sum(
                a.missed for a in arrivals
                if a.seen <= t and w <= a.event < w + size)
        answered += 1
        wrong += got != tr[w][1]
    return answered, wrong, declined


# --------------------------------- 5. the estimate stream and alerts
@dataclass(frozen=True)
class Estimate:
    load: str
    carrier: str
    sent: int         # carrier's own time on the message
    recv: int         # when Westbrook's gateway received it
    eta: int          # the estimated arrival it carries
    appt: int


ALERT_AFTER = 15                     # alert when eta > appt + 15


def estimate_day(seed=12, loads=900):
    """Wednesday 12 August 2026: estimates for the 900 loads due at
    Pellham Foods' and Halvorsen Home's sites, from four carriers,
    one every 25 to 55 minutes of carrier time.
    Three loads in ten drift late; one in ten runs late early and then
    recovers. 4% of messages are sent twice, minutes apart; six old
    messages are resent by a carrier's retry job three to five hours
    later. Lakeshore Line's gateway is down from 09:10 to 10:40; its
    backlog arrives from 10:41, newest first."""
    r = random.Random(seed)
    out = []
    for i in range(loads):
        c = CARRIERS[i % 4]
        appt = int(r.triangular(600, 1140, 840))
        drift = r.choice([0] * 6 + [1, 2, 3, -3])
        eta = appt + (r.randint(25, 45) if drift < 0
                      else r.randint(-20, 10))
        t = r.randint(START, 450)
        while t < appt - 30:
            eta += r.randint(-6, 6) + drift * r.randint(0, 9)
            recv = t + r.randint(0, 1)
            if c == "Lakeshore Line" and 550 <= t <= 640:
                recv = 641 + (640 - t) // 10
            out.append(Estimate(f"PF-{i + 1:03d}", c, t, recv, eta,
                                appt))
            t += r.randint(25, 55)
    extra = [Estimate(m.load, m.carrier, m.sent,
                      m.recv + r.randint(1, 10), m.eta, m.appt)
             for m in out if r.random() < 0.04]
    old = [m for m in out if m.recv < 700]
    resent = [Estimate(m.load, m.carrier, m.sent,
                       m.recv + r.randint(180, 300), m.eta, m.appt)
              for m in r.sample(old, 6)]
    msgs = out + extra + resent
    msgs.sort(key=lambda m: (m.recv, m.load, m.sent))
    return msgs


@dataclass(frozen=True)
class Ticket:
    load: str
    kind: str         # "late" or "clear"
    eta: int
    sent: int
    t: int            # processing minute the ticket was raised
    text: str

    @property
    def key(self):
        """Idempotency key: from the input, never from the text."""
        return f"{self.load}:{self.kind}:{self.sent}"


def hm(m):
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


_PHRASES = ("{l} now expected {e}, after its {a} window",
            "carrier estimate for {l} is {e}; appointment {a}",
            "{l} likely late: estimate {e} against {a}")


def draft_text(est, kind, call_no, now):
    """Stand-in for a model that words the ticket: the same input can
    come back worded differently on another call, and it says when it
    was written."""
    if kind == "clear":
        return f"{est.load} back inside its {hm(est.appt)} window " \
               f"(as of {hm(now)})"
    p = _PHRASES[call_no % len(_PHRASES)]
    return p.format(l=est.load, e=hm(est.eta), a=hm(est.appt)) \
        + f" (as of {hm(now)})"


class DelayAlert:
    """Keyed state per load: the estimate with the latest carrier time
    (ties broken by receipt, repeats of a (load, sent) pair counted
    once, as EA-1 version 2 says) and whether a late alert is open.
    Raises a ticket when the estimate crosses appointment + 15 and a
    clearing ticket when it comes back. `order` 'received' keeps the
    last message received instead."""

    def __init__(self, order="carrier", ttl=None):
        self.order, self.ttl = order, ttl
        self.state, self.calls = {}, 0

    def snapshot(self):
        return {k: dict(v) for k, v in self.state.items()}

    def restore(self, snap):
        """State comes back from the checkpoint; the model's sampling
        does not, so a replayed call may be worded differently."""
        self.state = {k: dict(v) for k, v in snap.items()}

    def expire(self, now):
        if self.ttl:
            for k in [k for k, s in self.state.items()
                      if now - s["touched"] >= self.ttl]:
                del self.state[k]

    def apply(self, m, now):
        s = self.state.setdefault(m.load, {"sent": -1, "open": False,
                                           "touched": now})
        s["touched"] = now
        if self.order != "received" and m.sent <= s["sent"]:
            return None
        s["sent"] = m.sent
        late = m.eta > m.appt + ALERT_AFTER
        if late == s["open"]:
            return None
        s["open"] = late
        kind = "late" if late else "clear"
        self.calls += 1
        return Ticket(m.load, kind, m.eta, m.sent, now,
                      draft_text(m, kind, self.calls, now))


def run_alerts(msgs, **kw):
    op, out = DelayAlert(**kw), []
    for m in msgs:
        op.expire(m.recv)
        t = op.apply(m, m.recv)
        if t:
            out.append(t)
    return out


def compare(got, ref):
    """Tickets the reference run would not raise, and reference
    tickets missing, matched on the idempotency key."""
    rk = {t.key for t in ref}
    gk = [t.key for t in got]
    extra = sum(1 for k in gk if k not in rk) + len(gk) - len(set(gk))
    return extra, len(rk - set(gk))


def truly_late(msgs):
    """Loads whose final estimate (latest carrier time) is past the
    appointment plus 15 minutes."""
    last = {}
    for m in sorted(msgs, key=lambda m: (m.sent, m.recv)):
        last[m.load] = m
    return {k for k, m in last.items() if m.eta > m.appt + ALERT_AFTER}


# ------------------------------------------- 6. crashes and effects
CHECKPOINT_EVERY = 10                # minutes of processing time
RESTART_MIN = 3


class TicketDesk:
    """The service centre's ticket API. With `dedupe` it refuses a
    second ticket with the same idempotency key (or, wrongly, the same
    text hash)."""

    def __init__(self, dedupe=None):
        self.dedupe, self.rows, self.seen = dedupe, [], set()

    def raise_ticket(self, t, visible_at):
        k = {"key": t.key, "text": zlib.crc32(t.text.encode()),
             None: None}[self.dedupe]
        if k is not None and k in self.seen:
            return
        self.seen.add(k)
        self.rows.append((t, visible_at))


def run_with_crash(msgs, crash_at, sink, every=CHECKPOINT_EVERY):
    """Process the day, crash at `crash_at` and restart RESTART_MIN
    later. Sinks: 'none' (no checkpoint: state lost, resume from the
    committed offset); 'plain', 'text', 'key' (state and offsets from
    the last checkpoint, input replayed, tickets sent at once with no
    dedupe, dedupe on a hash of the drafted text, or dedupe on the
    idempotency key); 'outbox' (tickets held and released only when a
    checkpoint completes; a crash discards the uncommitted ones)."""
    desk = TicketDesk({"key": "key", "text": "text"}.get(sink))
    op, outbox = DelayAlert(), []
    snap, snap_i, next_ck, i = op.snapshot(), 0, START + every, 0
    crashed, back = False, crash_at + RESTART_MIN
    while i < len(msgs):
        m = msgs[i]
        while m.recv >= next_ck and not (crashed is False
                                         and next_ck > crash_at):
            snap, snap_i = op.snapshot(), i
            for t in outbox:
                desk.raise_ticket(t, next_ck)
            outbox, next_ck = [], next_ck + every
        if not crashed and m.recv >= crash_at:
            crashed, outbox = True, []
            if sink == "none":
                op = DelayAlert()
            else:
                op.restore(snap)
                i = snap_i
            continue
        now = max(m.recv, back) if crashed else m.recv
        t = op.apply(m, now)
        if t:
            if sink == "outbox":
                outbox.append(t)
            else:
                desk.raise_ticket(t, now)
        i += 1
    for t in outbox:
        desk.raise_ticket(t, next_ck)
    return desk.rows


def effects(rows, ref):
    """Extra and lost tickets against the reference run, alerts worded
    more than one way, and the delay before each reference ticket was
    visible on the desk."""
    got = [t for t, _ in rows]
    extra, lost = compare(got, ref)
    texts, first = {}, {}
    for t, vis in rows:
        texts.setdefault(t.key, set()).add(t.text)
        first.setdefault(t.key, vis)
    worded = sum(1 for k, v in texts.items() if len(v) > 1)
    delays = sorted(first[t.key] - t.t for t in ref if t.key in first)
    return {"tickets": len(rows), "extra": extra, "lost": lost,
            "worded_twice": worded,
            "median_delay": delays[len(delays) // 2],
            "max_delay": delays[-1]}


SINKS = ("none", "plain", "text", "key", "outbox")


# ----------------------------------------------- 7. state retention
def ttl_sweep(msgs, ttls=(60, 240, None)):
    """Tickets that differ from the reference and the keys still held
    at 18:00, for each state time-to-live (None keeps every key)."""
    ref = run_alerts(msgs)
    out = []
    for ttl in ttls:
        op, got = DelayAlert(ttl=ttl), []
        for m in msgs:
            op.expire(m.recv)
            t = op.apply(m, m.recv)
            if t:
                got.append(t)
        op.expire(END)
        extra, lost = compare(got, ref)
        out.append((ttl, len(got), extra, lost, len(op.state)))
    return out


# --------------------------------------------------- 8. stream cards
STREAM_PROMISES = ("event_time", "watermark", "late_policy",
                   "state_retention", "effects", "replay")


@dataclass
class StreamCard(F.Card):
    """A feed card (Chapter 9) with the six promises of a stream."""
    promises: dict = field(default_factory=dict)

    def gaps(self):
        g = [p for p in STREAM_PROMISES
             if self.promises.get(p) is False]
        return (["owner"] if not self.owner else []) + g


def stream_cards(stage="20 July"):
    A = dict
    out = [
        StreamCard("Telematics to Joliet gate board",
                   "geofence events, hourly windows by arrival time",
                   "Erik Lundgren",
                   A(event_time=False, watermark=False,
                     late_policy=False, state_retention=None,
                     effects=None, replay=False)),
        StreamCard("EDI estimates to delay alerts",
                   "214 messages, keyed state per load", None,
                   A(event_time=True, watermark=None, late_policy=False,
                     state_retention=False, effects=False,
                     replay=False)),
        StreamCard("TMS log to staging (pilot)",
                   "logical slot, five-minute micro-batch",
                   "Erik Lundgren",
                   A(event_time=True, watermark=True, late_policy=True,
                     state_retention=True, effects=None, replay=True)),
    ]
    if stage == "4 September":
        out[0].mechanism = "geofence events, event-time windows"
        out[0].promises.update(event_time=True, watermark=True,
                               late_policy=True, replay=True)
        out[1].owner = "Kasia Dziedzic"
        out[1].promises.update(late_policy=True, state_retention=True,
                               effects=True)
    return out


# ------------------------------------------ 9. Harrow & Pike sessions
def pantry_events(seed=31, users=900, offline=0.05):
    """One day of Harrow & Pike app events for 900 shoppers: one to
    three visits each, a burst of taps per visit, a quarter of visits
    ending in an order; 5% of events buffered offline for 10 to 120
    minutes. (user, event minute, seen minute, is_order)."""
    r = random.Random(seed)
    ev = []
    for u in range(users):
        t = r.randint(360, 1200)
        for _ in range(r.randint(1, 3)):
            taps = r.randint(3, 12)
            buys = r.random() < 0.25
            for j in range(taps):
                t += r.randint(1, 9)
                late = r.randint(10, 120) if r.random() < offline else 0
                ev.append((u, t, t + late, buys and j == taps - 1))
            t += r.randint(45, 240)
    return ev


def sessions(events, gap=30, clock="event"):
    """Session windows per user: a new session after `gap` minutes of
    silence, by event time or by the time the events were seen."""
    idx = 1 if clock == "event" else 2
    per, n, orders = {}, 0, 0
    for e in sorted(events, key=lambda e: (e[0], e[idx])):
        per.setdefault(e[0], []).append(e[idx])
        orders += e[3]
    for ts in per.values():
        n += 1 + sum(1 for a, b in zip(ts, ts[1:]) if b - a > gap)
    return n, orders


# -------------------------------------------- 10. Saltmarsh recompute
def saltmarsh_recompute(every=15, events_per_year=None):
    """Recompute 'late loads today' from the replica every 15 minutes:
    rows read in a day and the worst staleness, with no watermark, no
    state and no stream processor."""
    n = (events_per_year or F.SALTMARSH_EVENTS_PER_YEAR) // 365
    runs = (24 * 60) // every
    rows = sum(n * (k + 1) // runs for k in range(runs))
    return {"events_a_day": n, "runs": runs, "rows_read": rows,
            "worst_staleness_min": every}
