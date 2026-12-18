"""Chapter 4 worked exercises. Run: python -m westbrook_kit.ch04_exercises
All "model" behaviour comes from the deterministic stand-ins in phase2.py."""
from collections import Counter

from . import phase2 as P


def ex1_contract_checker():
    print("== Exercise 4.1: wrong or invented? (contract twenty, configuration A)")
    ans = P.run_contracts(P.CONTRACT_CONFIGS["A Brightline demo: MSA only, required fields"])
    for v in (P.WRONG, P.INVENTED):
        rows = [f"{a.item.split()[0]}/{a.field}" for a in ans if a.verdict == v]
        print(f"{v:<9} {len(rows)}: " + "; ".join(rows))
    reg = sum(1 for a in ans if a.route == "register check")
    print(f"register check routes {reg} of 20 answers, {sum(1 for a in ans if a.route == 'register check' and a.verdict == P.RIGHT)} of them right")


def ex2_logs_window():
    print("== Exercise 4.2: does a bigger window fix the summaries? (20 failed runs)")
    for w in (200, 1_000, 10_000):
        t = P.tally(P.run_logs(window_lines=w))
        print(f"window {w:>6} lines: summariser right {t['right']:>2} of 20")
    long = [r for r in P.build_runs() if len(r.log) > 1000]
    for r in long:
        print(f"{r.run_id} {r.job}: {len(r.log):,} lines; first ERROR at line {next(i for i, l in enumerate(r.log, 1) if ' ERROR ' in l)}; "
              f"summary at 10,000 lines: {P.log_summariser(r, 10_000)}; checks: {P.log_checks(r)}")


def ex3_query_floor():
    print("== Exercise 4.3: query-log failures by cause, and the similarity floor")
    ans = P.run_query_log(0.0)
    causes = Counter()
    for a in ans:
        if a.verdict in (P.WRONG, P.INVENTED):
            sim = float(a.note.split("sim ")[1][:4])
            tag = "no similar question" if sim < 0.30 else (a.note.split("[")[1].rstrip("]") if "[" in a.note else "wrong question matched")
            causes[tag] += 1
    for k, v in sorted(causes.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"{v} {k}")
    for th in (0.0, 0.30, 0.50, 0.70):
        t = P.tally(P.run_query_log(th))
        dec = sum(1 for a in P.run_query_log(th) if "declined" in a.note)
        print(f"floor {th:.2f}: answered {20 - dec:>2}  right {t['right']:>2}  accepted wrong {t['accepted_wrong']}  declined {dec:>2}")


def ex4_photos():
    print("== Exercise 4.4: what does the expected count do to the photo reader?")
    for label, flag in (("blind", False), ("expected", True)):
        ans = [a for a in P.run_photos(flag) if a.field == "pallets"]
        by = Counter((a.note.split(",")[0], a.verdict) for a in ans)
        cells = "  ".join(f"{lay} {by[(lay, P.RIGHT)]}/{by[(lay, P.RIGHT)] + by[(lay, P.WRONG)]}" for lay in ("spaced", "adjacent", "double"))
        print(f"{label:<9} counts right by layout: {cells}; sent to a person {sum(1 for a in ans if a.route != 'accepted')}")
    for p in P.build_photos():
        if p.loaded != p.wms_pallets:
            print(f"{p.photo_id} door {p.door}: WMS {p.wms_pallets}, in the photo {p.loaded} ({p.layout}); blind read {P.photo_reader(p)[0]}, with expected {P.photo_reader(p, p.wms_pallets)[0]}")


def ex5_queue():
    print("== Exercise 4.5: who reads what? The review queue at Westbrook's monthly volumes (illustrative volumes)")
    volumes = {"carrier contracts": 40, "nightly run logs": 600, "dock photographs": 9_000, "analytics query logs": 1_200, "invoice-dispute emails": 700}
    res = P.run_all()
    for name, ans in res.items():
        t = P.tally(ans)
        per_item = t["n"] // 20
        key = (lambda a: (a.item, a.field)) if name == "carrier contracts" else (lambda a: a.item)
        routed_items = len({key(a) for a in ans if a.route != "accepted"})
        print(f"{name:<24} {volumes[name]:>6} a month; items with any answer sent to a person {routed_items:>2} of 20 -> about {round(volumes[name] * routed_items / 20):>5} a month; answers per item {per_item}")


if __name__ == "__main__":
    ex1_contract_checker(); ex2_logs_window(); ex3_query_floor(); ex4_photos(); ex5_queue()
