"""Chapter 3 fixtures: proofs of delivery as the OCR step hands them to a model, the TMS events
they must agree with, and the token ledger from Kasia's spring 2026 extraction pilot.

Every record is synthetic. Halvorsen Home, Pellham Foods, Corrigan Tools and every consignee,
receiver, driver and shipment here are fictional.
"""
import random
from dataclasses import dataclass
from typing import Optional

# The page Ray put on the table: POD-CHI11-2026-0388, as the OCR service returned it.
# Lines the OCR service marked as handwriting carry the prefix "[hw]".
POD_0388 = """WESTBROOK LOGISTICS   PROOF OF DELIVERY   POD-CHI11-2026-0388
Shipment WB-2026-118204   Customer: Halvorsen Home   Customer PO HH-4471902
Origin: CHI-11 Joliet IL   Ship date: 2026-03-31   Carrier pro 0047-318-226
Consignee: Halvorsen Home Store 214, 2150 Argentia Rd, Mississauga ON L5N 2K7
Pieces: 14 pallets   Declared weight: 9,860 lb
Received in good order except as noted:
[hw] 1 plt shrink wrap torn, contents OK
[hw] Received by: M. Tremblay   Date: 03/04/26   Time: 10:40
Driver: R. Okafor   Trailer 5312"""

# Identifier formats that appear on Westbrook's documents (Exercise 3.1).
IDENTIFIERS = [
    ("POD number", "POD-CHI11-2026-0388"),
    ("Westbrook shipment", "WB-2026-118204"),
    ("Halvorsen PO", "HH-4471902"),
    ("Pellham Foods PO", "312-555-0198"),
    ("carrier pro number", "0047-318-226"),
    ("handwritten date", "03/04/26"),
    ("ISO date", "2026-04-03"),
    ("Canadian postcode", "L5N 2K7"),
    ("declared weight", "9,860 lb"),
]


@dataclass(frozen=True)
class Pod:
    pod_id: str
    consignee_country: str          # US | CA | MX
    written_date: str               # as handwritten by the receiver
    day_first: bool                 # True when the receiver wrote day/month (known from the TMS event)
    ship_date: str                  # printed by the TMS, ISO 8601
    tms_delivered: str              # delivery event from the driver app, ISO 8601
    scanned: str                    # date the page was scanned at the depot
    receiver: Optional[str]         # None when the receiver line is blank
    pieces_written: int
    pieces_tms: int


# Twelve proofs of delivery from the pilot's hard cases (Exercise 3.3).
PODS = [
    Pod("POD-0388", "CA", "03/04/26", True,  "2026-03-31", "2026-04-03", "2026-04-06", "M. Tremblay", 14, 14),
    Pod("POD-0391", "US", "04/02/26", False, "2026-03-31", "2026-04-02", "2026-04-06", "D. Price", 6, 6),
    Pod("POD-0402", "CA", "02/04/26", True,  "2026-04-01", "2026-04-02", "2026-04-06", "L. Gagnon", 22, 22),
    Pod("POD-0417", "MX", "06/04/26", True,  "2026-04-02", "2026-04-06", "2026-04-09", "J. Morales", 9, 9),
    Pod("POD-0420", "US", "04/06/26", False, "2026-04-03", "2026-04-06", "2026-04-09", None, 11, 11),
    Pod("POD-0433", "CA", "07/04/26", True,  "2026-04-06", "2026-04-07", "2026-04-09", "S. Roy", 3, 3),
    Pod("POD-0436", "US", "04/07/26", False, "2026-04-06", "2026-04-07", "2026-04-09", "K. Ng", 18, 16),
    Pod("POD-0441", "CA", "08/04/26", True,  "2026-04-06", "2026-04-08", "2026-04-13", None, 5, 5),
    Pod("POD-0452", "US", "04/09/26", False, "2026-04-08", "2026-04-09", "2026-04-13", "A. Fox", 7, 7),
    Pod("POD-0458", "MX", "05/04/26", True,  "2026-04-03", "2026-04-05", "2026-05-11", "P. Ruiz", 12, 12),   # mailed back; scanned five weeks late
    Pod("POD-0466", "CA", "13/04/26", True,  "2026-04-10", "2026-04-13", "2026-04-15", "E. Martin", 8, 8),
    Pod("POD-0471", "US", "04/13/26", False, "2026-04-10", "2026-04-13", "2026-04-15", "T. Hale", 20, 20),
]

# Token ledger from the spring 2026 pilot: 1,000 PODs and 1,000 bills of lading read by the
# pilot's configured system (one page image plus OCR text per page, schema-constrained output,
# reasoning enabled). Counts are per document. The ledger is synthetic, generated from fixed
# parameters and seed 3 so that the book's numbers reproduce; the parameters are the pilot's
# measured means.
LEDGER_PARAMS = {
    #                   prefix  text/page  pages  output  reasoning  retry rate
    "proof_of_delivery": (1_150, 420, 1, 140, 900, 0.03),
    "bill_of_lading":    (1_400, 680, 2, 380, 2_100, 0.05),
}
VISUAL_TOKENS_PER_PAGE = 1_496       # a 300 dpi US-letter scan (2550 x 3300 px) on the standard image tier: lm.visual_tokens (R068)


def pilot_ledger(n_each=1_000, seed=3):
    r = random.Random(seed)
    rows = []
    for doc_type, (prefix, text, pages, out, reason, retry) in LEDGER_PARAMS.items():
        for _ in range(n_each):
            t = max(60, int(r.gauss(text, text * 0.25))) * pages
            o = max(40, int(r.gauss(out, out * 0.20)))
            th = max(0, int(r.expovariate(1 / reason)))      # reasoning tokens vary a lot per document
            attempts = 2 if r.random() < retry else 1
            rows.append(dict(doc_type=doc_type, prefix=prefix, text=t, image=VISUAL_TOKENS_PER_PAGE * pages,
                             output=o, reasoning=th, attempts=attempts))
    return rows


# Price cards in US dollars per million tokens. Values are the published list prices on the
# pricing pages read on 28 November 2026 (R066, R067) for three tiers; names are the book's.
PRICE_CARDS = {
    "top tier":    dict(input=8.00, output=40.00, cached=0.40),
    "middle tier": dict(input=2.00, output=10.00, cached=0.10),
    "small tier":  dict(input=0.10, output=0.50, cached=0.01),
}
BATCH_MULTIPLIER = 0.5               # both labs' batch prices are half the standard price (R066, R067)
PILOT_CARD = "middle tier"

# Context windows the book uses for arithmetic (R060: 1M tokens on current models, 200k on others).
CONTEXT_WINDOW = 200_000
