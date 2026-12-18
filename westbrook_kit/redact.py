"""Chapter 17: redaction as a step that can fail, and a test of it.

A redacted page is what remains after boxes are drawn: the boxes, the
text layer the file still carries (if the mode keeps one), the words a
second reader can still see in the picture, and the document
properties. The leak test reads the output, never the detector.
Geometry is real; the readable-through-a-sliver threshold is an
assumption (`SEEN`).
"""
import math
from dataclasses import dataclass, field

from . import detect as D
from . import pagecorpus as P
from . import personal as PE

BOX_H = 11.0
SEEN = 0.70       # a word is readable if under 70% of it is covered
NARROW, WIDE = set("iltfjIJ.,:;'!|() "), set("mwMW@")


def glyph_width(text, size=10.0):
    """An assumed proportional font: narrow, default and wide glyphs
    (0.28, 0.55 and 0.85 em). Real fonts differ; the shape of the
    leak does not."""
    return size * sum(0.28 if c in NARROW else 0.85 if c in WIDE
                      else 0.55 for c in text)


@dataclass
class Redacted:
    pd: object
    mode: str
    flagged: set
    boxes: list
    layer: dict           # word index -> text kept in the file's layer
    visible: set          # word indexes a reader can see in the image
    meta: dict
    cover: dict = field(default_factory=dict)


def drift(page, word):
    """Vertical offset in points between where a detector found a
    word (on a deskewed copy) and where the box is drawn (on the
    page as scanned): rotation about the centre of the page."""
    xc = (word.box[0] + word.box[2]) / 2
    return (xc - P.PAGE_W / 2) * math.tan(math.radians(page.skew))


def _readable(truth, got):
    return P.norm(truth) == P.norm(got) and P.norm(truth) != ""


def layer_words(pd):
    """The text layer the original file carries (None if none)."""
    if pd.page.kind == "image_only":
        return None
    t = P.text_layer(pd.page)
    return None if t is None else t.words


def redact(pd, words, flags, mode="overlay", pad=2.0, strip_meta=False):
    """Draw boxes over flagged words. mode: `overlay` leaves the
    text layer alone; `excise` deletes flagged words from it;
    `raster` flattens the page to a picture and keeps no layer."""
    truth = P.truth_words(pd.page)
    boxes, cover, visible = [], {}, set()
    for i, w in enumerate(words):
        if i in flags:
            dy = drift(pd.page, w) if pd.page.kind != "born_digital" \
                else 0.0
            c = 1.0 if abs(dy) <= pad else \
                max(0.0, 1.0 - (abs(dy) - pad) / BOX_H)
            cover[i] = c
            boxes.append(w.box)
            if c < SEEN:
                visible.add(i)
        else:
            visible.add(i)
    layer = {}
    lw = layer_words(pd)
    if lw is not None and mode != "raster":
        for i, w in enumerate(lw):
            if mode == "excise" and i in flags:
                continue
            layer[i] = w.text
    meta = dict(pd.meta)
    if strip_meta:
        meta = {k: "" for k in meta}
    return Redacted(pd, mode, set(flags), boxes, layer, visible, meta,
                    cover)


def true_leaks(red):
    """The answer key's verdict: {identifier id: channels}."""
    pd, out = red.pd, {}
    truth = [w.text for w in P.truth_words(pd.page)]
    lw = layer_words(pd)
    for i, lab in enumerate(pd.labels):
        if not lab:
            continue
        ch = out.setdefault(lab[1], set())
        if i in red.visible:
            ch.add("picture")
        if i in red.layer and lw is not None and \
                _readable(truth[i], red.layer[i]):
            ch.add("text layer")
    leaks = {k: v for k, v in out.items() if v}
    if red.meta.get("Subject"):
        leaks["meta-subject"] = {"properties"}
    if red.meta.get("Author"):
        leaks["meta-author"] = {"properties"}
    return leaks


def output_lines(red, words):
    """Lines of words a reader of the output would get: the text
    layer when the file has one, else what is visible in the picture
    (read here as the printed words)."""
    pd = red.pd
    out, i = [], 0
    for l in pd.page.lines:
        n = len([t for t in l.text.split(" ") if t])
        ws = []
        for k in range(i, i + n):
            if red.layer and k in red.layer:
                ws.append(P.Word(red.layer[k], words[k].box))
            elif not red.layer and k in red.visible:
                ws.append(P.Word(words[k].text, words[k].box))
        out.append((i, ws))
        i += n
    return out


def rescan(red, words, names):
    """The production leak test: run the stack on what the output
    still says. True means an alarm."""
    lines = output_lines(red, words)
    fl = D.union(D.patterns(lines, True, True),
                 D.listed(lines, names, True), D.tagger(lines))
    meta = bool(red.meta.get("Subject")) or bool(red.meta.get("Author"))
    return bool(fl) or meta
