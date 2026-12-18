"""Chapter 56 exercises: four small drawings checked by system56."""

from . import system56 as S


def main():
    print("56.1 remove audit_log edge owner -> orphans, unaudited")
    cs = {k: v for k, v in S.COMPONENTS.items() if k != "lineage"}
    print("bad edges:", len(S.bad_edges(cs)))
    print("56.2 add a component without events")
    cs = dict(S.COMPONENTS, notifier=("act", "ops", ()))
    print("unaudited:", S.unaudited(cs))
    print("56.3 write paths:", len(S.write_paths()))
    print("56.4 action owners:", sorted({r[1] for r in S.action_rows()}))


if __name__ == "__main__":
    main()
