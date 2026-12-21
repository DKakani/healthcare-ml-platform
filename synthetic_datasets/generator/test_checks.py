"""Break the data on purpose and confirm the validator notices.  python -m generator.test_checks"""
import sys
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
from .validate import load, rules, structure


def broken(D):
    """Copies of the dataset, each with one mistake, plus the untouched one under None."""
    day = pd.Timedelta(days=1)
    def edit(t, c, fn, where=None):
        df = D[t].copy()
        i = (df.index if where is None else df.index[where(df)])[:3]
        df.loc[i, c] = fn(df.loc[i, c])
        return {**D, t: df}
    return {
        None: D,
        "claim points to a missing member": edit("claim", "member_id", lambda s: s + 10**12),
        "repeated visit id": {**D, "home_visit": pd.concat([D["home_visit"], D["home_visit"].iloc[:2]], ignore_index=True)},
        "empty required value": edit("claim", "submission_ts", lambda s: pd.NaT),
        "payment changed by 1 dollar": edit("remittance_line", "paid_amount", lambda s: s + 1),
        "claim total changed by 1 cent": edit("claim", "billed_amount", lambda s: s + .01),
        "encounter moved after death": edit("encounter", "start_ts", lambda s: s + 900 * day, lambda d: d.member_id.isin(D["member"].dropna(subset="death_date").member_id)),
        "visit given to another worker": edit("home_visit", "worker_id", lambda s: s + 1, lambda d: d.status == "COMPLETED"),
        "coverage stretched into the next year": edit("eligibility", "end_date", lambda s: s + 400 * day, lambda d: d.coverage_order == "PRIMARY"),
        "lab result given to another client's member": edit("lab_result", "member_id", lambda s: (s + 10**8).where((s + 10**8).isin(D["member"].member_id), s - 10**8)),
        "stock count changed": edit("inventory_daily", "closing_quantity", lambda s: s + 5),
        "denial code removed": edit("remittance_line", "carc_code", lambda s: None, lambda d: d.line_status == "DENIED"),
        "billed units raised": edit("claim_line", "units", lambda s: s + 2, lambda d: d.visit_id.notna()),
        "event after the as-of date": edit("lab_result", "resulted_ts", lambda s: s + 2000 * day)}


def prepare():
    global CASES
    CASES = broken(load("data/small"))


def problems(name):
    return structure(CASES[name]) or [k for k, v in rules(CASES[name], "2026-11-30").items() if v]


def main():
    prepare()
    with ProcessPoolExecutor(4, initializer=prepare) as ex: found = dict(zip(CASES, ex.map(problems, CASES)))
    assert not found.pop(None), "start from a valid dataset"
    missed = 0
    for name, hits in found.items():
        missed += not hits
        print(f"  {'caught' if hits else 'MISSED'}  {name}" + (f"  <- {hits[0]}" if hits else ""))
    print("RESULT    ", "PASSED" if not missed else f"{missed} MISSED")
    sys.exit(bool(missed))


if __name__ == "__main__":
    main()
