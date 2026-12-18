"""Chapter 19: dock photographs as a channel.

A synthetic four weeks of photographs taken at Joliet's dock doors
before a trailer is sealed. Each carries the metadata its handheld
scanner writes (local time, with or without a zone offset; position
on the devices that have it), the faces of loaders and drivers in
frame with their size and angle, a box for the load and, on some, a
damage box; the WMS knows when each trailer was sealed. A stand-in
face detector (not a model) finds faces at assumed rates by size and
angle. Devices, clocks, rates and boxes are invented
(configs/ch19.yaml).
"""
import datetime as dt
import random
import statistics
from dataclasses import dataclass, field

from . import personal as PE
from . import versions as V

START = dt.datetime(2026, 11, 16, 6, 0)          # local (CST, UTC-6)
CST = dt.timedelta(hours=-6)
DEVICES = [f"D{i:02d}" for i in range(1, 15)]
NO_ZONE = {"D10", "D11", "D12", "D13"}            # older firmware
UTC_CLOCK = {"D13"}                               # clock set to UTC
SLOW = {"D14": 47}                                # minutes slow
GPS = set(DEVICES[:6])
LOADERS = PE.PEOPLE[84:108]
DRIVERS = PE.PEOPLE[60:84]
PHOTOS = 600
W, H = 4000, 3000
LOAD = (600, 900, 2800, 2000)                     # x, y, w, h
DETECT = {("large", True): 0.98, ("small", True): 0.90,
          ("large", False): 0.80, ("small", False): 0.60}
FLAG = dict(recall=0.90, false=0.05)      # damage stand-in
RATE = dict(loaders=(0.60, 0.30, 0.10), in_load=0.5, driver=0.06,
            frontal=0.6, large=0.5, damage=0.07, crop=0.08,
            missing=0.04, burst=0.05, dark=0.06, false_face=0.03)


@dataclass
class Face:
    person: object
    role: str            # loader | driver
    box: tuple
    size: str
    frontal: bool


@dataclass
class Photo:
    pid: str
    device: str
    door: int
    shipment: str
    taken: dt.datetime   # true time, UTC
    exif_local: str      # DateTimeOriginal as written
    offset: str          # OffsetTimeOriginal, "" if not written
    gps: tuple
    faces: list = field(default_factory=list)
    damage: tuple = None
    sharp: float = 1.0
    burst_of: str = ""
    driver: object = None

    @property
    def bytes_id(self):
        return V.content_id(f"{self.pid}|{self.device}|{self.taken}",
                            "jpeg")


def _face_box(r, inside):
    s = "large" if r.random() < RATE["large"] else "small"
    w = r.randint(220, 420) if s == "large" else r.randint(70, 200)
    x0, y0, lw, lh = LOAD
    if inside:
        x = r.randint(x0, x0 + lw - w)
        y = r.randint(y0, y0 + lh // 2)
    else:
        x = r.choice([r.randint(0, x0 - w), r.randint(x0 + lw, W - w)])
        y = r.randint(200, 1400)
    return (x, y, w, int(w * 1.25)), s


def make_photos(seed=194, n=PHOTOS):
    r = random.Random(seed)
    out, seals = [], {}
    k = 0
    while len(out) < n:
        dev = r.choice(DEVICES)
        ship = f"SH-{700000 + k}"
        drv = r.choice(DRIVERS)
        k += 1
        local = START + dt.timedelta(minutes=r.randint(0, 26 * 1440))
        utc = local - CST
        seals[ship] = utc + dt.timedelta(minutes=r.randint(1, 6))
        if r.random() < RATE["missing"]:
            continue                       # sealed, never photographed
        clock = utc if dev in UTC_CLOCK else local
        clock -= dt.timedelta(minutes=SLOW.get(dev, 0))
        ph = Photo(f"ph-{len(out):03d}", dev, r.randint(1, 24), ship,
                   utc, clock.strftime("%Y:%m:%d %H:%M:%S"),
                   "" if dev in NO_ZONE else "-06:00",
                   (41.52, -88.08) if dev in GPS else None,
                   driver=drv)
        for _ in range(r.choices([0, 1, 2], RATE["loaders"])[0]):
            inside = r.random() < RATE["in_load"]
            box, s = _face_box(r, inside)
            ph.faces.append(Face(r.choice(LOADERS), "loader", box, s,
                                 r.random() < RATE["frontal"]))
        if r.random() < RATE["driver"]:
            box, s = _face_box(r, False)
            ph.faces.append(Face(drv, "driver", box, s,
                                 r.random() < RATE["frontal"]))
        if r.random() < RATE["damage"]:
            x0, y0, lw, lh = LOAD
            w, h = r.randint(200, 600), r.randint(200, 500)
            ph.damage = (r.randint(x0, x0 + lw - w),
                         r.randint(y0, y0 + lh - h), w, h)
        ph.sharp = round(r.uniform(0.05, 0.3) if r.random() <
                         RATE["dark"] else r.uniform(0.4, 1.0), 2)
        out.append(ph)
        if r.random() < RATE["burst"] and len(out) < n:
            b = Photo(f"ph-{len(out):03d}", dev, ph.door, ship,
                      ph.taken + dt.timedelta(seconds=1),
                      ph.exif_local, ph.offset, ph.gps,
                      list(ph.faces), ph.damage, ph.sharp, ph.pid,
                      drv)
            out.append(b)
    return out, seals


def read_time(ph, site=CST, device_shift=None):
    """The time a photograph was taken, in UTC, from its metadata.
    With an offset tag, use it; without one, assume the site's zone.
    device_shift: minutes to add per device, learnt from the record."""
    t = dt.datetime.strptime(ph.exif_local, "%Y:%m:%d %H:%M:%S")
    off = dt.timedelta(hours=int(ph.offset[:3])) if ph.offset else site
    t = t - off
    if device_shift:
        t += dt.timedelta(minutes=device_shift.get(ph.device, 0))
    return t


def placed(ph, seals, t, window=15):
    """Does the photograph fall in the minutes before its seal?"""
    gap = (seals[ph.shipment] - t).total_seconds() / 60
    return 0 <= gap <= window


def clock_shifts(photos, seals, lead=3.5):
    """Each device's clock against the WMS seal events: the median
    gap, less the usual lead of a photograph over its seal, rounded."""
    gaps = {}
    for ph in photos:
        gaps.setdefault(ph.device, []).append(
            (seals[ph.shipment] - read_time(ph)).total_seconds() / 60)
    return {d: round(statistics.median(g) - lead)
            for d, g in gaps.items()
            if abs(statistics.median(g) - lead) > 10}


def detect_faces(ph, seed=195):
    """The stand-in detector: boxes it finds, by size and angle, plus
    an occasional box on something that is not a face."""
    r = random.Random(f"{seed}/{ph.burst_of or ph.pid}")
    got = []
    for f in ph.faces:
        if r.random() < DETECT[(f.size, f.frontal)]:
            x, y, w, h = f.box
            j = int(0.15 * w)
            got.append((x + r.randint(-j, j), y + r.randint(-j, j),
                        w, h))
    if r.random() < RATE["false_face"]:
        x0, y0, lw, lh = LOAD
        got.append((r.randint(x0, x0 + lw - 300),
                    r.randint(y0, y0 + lh - 300), 300, 300))
    return got


def _inter(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h)


def _pad(b, p):
    return (b[0] - p, b[1] - p, b[2] + 2 * p, b[3] + 2 * p)


def mask(ph, policy):
    """What leaves Westbrook under a policy, as metadata: faces still
    visible, faces covered, and whether a mask hides the damage.
    policy: crop (bool), fill ('box' | 'blur' | None), pad (px)."""
    region = LOAD if policy.get("crop") else (0, 0, W, H)
    faces = [f for f in ph.faces if _inter(f.box, region) >=
             0.5 * f.box[2] * f.box[3]]
    boxes = [_pad(b, policy.get("pad", 0)) for b in detect_faces(ph)] \
        if policy.get("fill") else []
    shown = [f for f in faces
             if not any(_inter(f.box, b) >= 0.9 * f.box[2] * f.box[3]
                        for b in boxes)]
    hidden = bool(ph.damage) and any(
        _inter(ph.damage, b) > 0.3 * ph.damage[2] * ph.damage[3]
        for b in boxes)
    reversible = [f for f in faces if f not in shown] \
        if policy.get("fill") == "blur" else []
    return dict(shown=shown, covered=len(faces) - len(shown),
                hidden=hidden, reversible=reversible,
                sent_meta=False)


def near_repeats(photos):
    """Burst shots: the same device and shipment within two seconds;
    their bytes differ, so a content id cannot see them."""
    seen, out = {}, []
    for ph in sorted(photos, key=lambda p: p.taken):
        k = (ph.device, ph.shipment)
        if k in seen and (ph.taken - seen[k]).total_seconds() <= 2:
            out.append(ph.pid)
        seen[k] = ph.taken
    return out


def damage_flag(ph, seed=196):
    """The stand-in damage classifier on the masked crop: a flag for a
    person at the claims desk, never a decision."""
    r = random.Random(f"{seed}/{ph.pid}")
    return r.random() < (FLAG["recall"] if ph.damage else FLAG["false"])
