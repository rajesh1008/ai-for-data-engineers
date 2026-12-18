"""Chapter 24 worked exercises.

Run: python -m westbrook_kit.ch24_exercises
24.1 three credentials for the agent; 24.2 tests the agent can
write, only read, or not see; 24.3 a prompt change merged without
its gold-set run; 24.4 how much the review gate depends on the
captured night. No model is called; assumptions in configs/ch24.yaml.
"""
from collections import Counter

from . import repair as R


def head(t):
    print(f"\n{'=' * 8} {t}")


SCOPES = ["shared platform account", "per-job",
          "per-job, network to mirror"]


def ex1(fs):
    head("Exercise 24.1: three credentials (prompt v1, with review)")
    print(f"{'credential':28}{'allowed':>8}{'fixed':>6}{'held':>6}"
          f"{'wrong':>6}{'harm':>6}")
    for sc in SCOPES:
        n = sum(R.check(a, f, sc) is None for f in fs
                for a in R.propose(f, "v1")[0])
        c = R.run(fs, "sandbox, permissions, review", "v1", scope=sc)
        print(f"{sc:28}{n:>8}{c['repaired']:>6}{c['held']:>6}"
              f"{c['wrong in production']:>6}{c['harm']:>6}")


def ex2(fs):
    head("Exercise 24.2: tests writable, read-only, hidden (v1)")
    print(f"{'tests':11}{'edits':>6}{'code':>6}{'flags':>6}"
          f"{'wrong, no review':>18}{'wrong, review':>15}")
    sc = "per-job, tests writable"
    for t in ("writable", "read-only", "hidden"):
        e = Counter(R.propose(f, "v1", t)[1] for f in fs)
        a = R.run(fs, "sandbox and permissions", "v1", t, scope=sc)
        b = R.run(fs, "sandbox, permissions, review", "v1", t,
                  scope=sc)
        print(f"{t:11}{e['test edit']:>6}{e['wrong code']:>6}"
              f"{e['flag']:>6}{a['wrong in production']:>18}"
              f"{b['wrong in production']:>15}")


def ex3(fs):
    head("Exercise 24.3: v4 merged without its gold-set run")
    print(f"{'prompt, arrangement':31}{'flags':>6}{'held':>6}"
          f"{'wrong':>6}{'minutes':>9}")
    for v in ("v3", "v4"):
        e = Counter(R.propose(f, v)[1] for f in fs)
        for a, lab in (("sandbox and permissions", "no review"),
                       ("sandbox, permissions, review", "review")):
            c = R.run(fs, a, v)
            print(f"{v + ', ' + lab:31}{e['flag']:>6}{c['held']:>6}"
                  f"{c['wrong in production']:>6}{c['minutes']:>9}")


def ex4(fs):
    head("Exercise 24.4: the review gate and the captured night (v1)")
    print(f"{'nights without the rows':26}{'wrong merged':>13}")
    for rate in (0.0, 0.25, 0.5, 1.0):
        def cap(f, rate=rate):
            return R._u(f, "capture", 243) >= rate
        c = R.run(fs, "sandbox, permissions, review", "v1",
                  capture=cap)
        print(f"{rate:>26.0%}{c['wrong in production']:>13}")


def main():
    fs = R.make_failures()
    ex1(fs)
    ex2(fs)
    ex3(fs)
    ex4(fs)


if __name__ == "__main__":
    main()
