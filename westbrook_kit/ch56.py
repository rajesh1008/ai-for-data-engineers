"""Chapter 56 lab: the end-to-end system as one checked drawing.

Run: python -m westbrook_kit.ch56
Sections: 1 components and owners; 2 edges and orphans; 3 the audit
event each write path emits; 4 the action types; 5 a replayed
sequence with its audit chain; 6 a defective drawing; 7 the register.
Nothing is called; no model, network or vendor.
"""

from . import system56 as S


def rule(t):
    print(f"\n{'=' * 8} {t}")


def main():
    rule("1. components and owners (verified: computed from fixture)")
    for c, (layer, o, ev) in S.COMPONENTS.items():
        print(f"{c:<13}{layer:<7}{o:<15}{len(ev)} events")
        print("    " + ", ".join(ev))
    print(f"without owner: {S.owners_check()}")
    rule("2. edges and orphans")
    print(f"{len(S.EDGES)} edges; orphans {S.orphans()}; "
          f"bad {S.bad_edges()}")
    rule("3. write paths and their audit events")
    for s, t, ok in S.audit_coverage():
        print(f"{s:<13}-> {t:<13}audited: {ok}")
    rule("4. action types (Chapter 28)")
    for r in S.action_rows():
        print(f"{r[0]}: owner {r[1]}; writes {r[3]}")
        print("    roles: " + ", ".join(r[2].split("|")))
    rule("5. one sequence, hash-chained (verified)")
    log = S.replay()
    for e in log:
        print(f"{e['seq']} {e.get('event', e.get('refused'))} "
              f"{e.get('chain', 'refused')}")
    print(f"chain verifies: {S.verify(log)}")
    rule("6. a defective drawing (illustrative)")
    cs = dict(S.COMPONENTS)
    cs["memory_store"] = ("agent", "", ())
    cs["shadow_cache"] = ("agent", "", ())
    print(f"no owner: {S.owners_check(cs)}")
    print(f"orphans: {S.orphans(cs)}")
    print(f"unaudited: {S.unaudited(cs)}")
    bad = S.replay(components=cs)
    print(f"refused steps: {[e['seq'] for e in bad if 'refused' in e]}")
    rule("7. the register")
    es = S.register56()
    print(f"{len(es)} lines; head {es[-1]['chain']}; "
          f"digest {es[-1]['digest']}")
    print(S.mermaid().splitlines()[0])


if __name__ == "__main__":
    main()
