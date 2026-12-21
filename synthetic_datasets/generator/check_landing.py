"""Prove the landing files can be turned back into the clean tables.  python -m generator.check_landing --data data/small

Replays every file in arrival order, keeps the newest version of each record, and compares it with the clean table.
Every remaining difference must be listed in the answer key, and every listed value fault must be found.
It also checks that no record arrives before the record it points to, apart from the late and cut files.
"""
import argparse, io, gzip, json, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pandas as pd
from .generate import SCALES
from .landing import NEW_NAME, SOURCE, as_text, fmt_for
from .schema import TABLES
from .validate import load


def check(a):
    root, m, cfg = a
    root, client = Path(root), m % cfg["clients"] + 1
    f, small = fmt_for(client), cfg["format"] == "csv"
    D = load(root, m)
    fp = root / "answer_key" / ("injected_faults.csv" if small else f"injected_faults/part-{m:05d}.csv")
    K = pd.read_csv(fp, dtype=str, keep_default_na=False)
    K = K[K.client_id == str(client)]
    cells = K[K.fault_type.isin(["missing_value", "wrong_unit", "placeholder_value", "orphan_key", "impossible_value"])]
    known, found, bad, arrive = set(zip(cells.table, cells.row_id, cells.column)), set(), [], {}
    skip = set()
    files = 0
    for t, src in SOURCE.items():
        pk = TABLES[t]["pk"]
        parts = []
        fs = [p for p in (root / "landing" / f"client={client}" / f"source={src}" / f"table={t}").glob("load_date=*/*") if p.name.split("_history")[0].split(".")[0].startswith(f"{t}_{m:04d}")]
        for p in sorted(fs, key=lambda p: (p.parent.name, "_history" not in p.name, p.name)):
            files += 1
            raw = p.read_bytes()
            text = (gzip.decompress(raw) if p.suffix == ".gz" else raw).decode()
            whole = text.endswith("\n")
            if not whole: text = text[:text.rfind("\n") + 1]                 # drop the broken last row of a cut file
            df = pd.read_csv(io.StringIO(text), sep=f["sep"], dtype=str, keep_default_na=False)
            df = df.rename(columns={v: k for k, v in f["rename"].items()} | {v: k for k, v in NEW_NAME.items()})
            df["_d"] = p.parent.name[10:]
            df["_odd"] = not whole or "_for_" in p.name or "_resend" in p.name
            parts.append(df)
        want = D[t]
        if "client_id" in want: want = want[want.client_id == client]
        elif small: want = want[(want[pk] - 1) // 10**8 == m]
        want = as_text(want, t, f).rename(columns={v: k for k, v in f["rename"].items()}).set_index(pk)
        if not parts:
            if len(want): bad.append(f"{t}: no files")
            continue
        got = pd.concat(parts, ignore_index=True)
        arrive[t] = got.groupby(pk)._d.min()
        skip |= {(t, k) for k in got[got._odd][pk]}
        got = got.drop_duplicates(pk, keep="last").set_index(pk)
        if set(got.index) != set(want.index):
            bad.append(f"{t}: {len(set(want.index) - set(got.index))} rows missing, {len(set(got.index) - set(want.index))} extra")
        got = got.reindex(want.index)
        for c in want.columns:
            if c not in got: continue                                        # a client that sends local lab names has no standard code
            for k in want.index[(got[c] != want[c]).to_numpy()]:
                if (t, k, c) in known: found.add((t, k, c))
                else: bad.append(f"{t}.{c} row {k}: unexplained difference")
    early = Counter()
    orphan = set(cells[cells.fault_type == "orphan_key"].row_id)
    for t in arrive:
        for c in TABLES[t]["cols"]:
            if c["fk"] and c["fk"][0] in arrive and c["fk"][0] != t:
                df = D[t][[TABLES[t]["pk"], c["name"]]].dropna().astype("int64").astype(str)
                child, parent = df.iloc[:, 0].map(arrive[t]), df.iloc[:, 1].map(arrive[c["fk"][0]])
                q = df[(child < parent).to_numpy()]
                n = sum((c["fk"][0], v) not in skip for v in q.iloc[:, 1])
                if n: early[f"{t}.{c['name']}"] += n
    miss = known - found
    # streams: after removing repeats, events plus lost and not-yet-arrived ones match the batch records
    days = pd.Timestamp(cfg["as_of"]) - pd.Timedelta(days=13)
    ev = 0
    lost, late = set(K[K.fault_type == "lost_event"].row_id), set(K[K.fault_type == "late_event"].row_id)
    mine = lambda s: s[(s - 1) // 10**8 == m].astype(str)
    E, R = D["evv_visit"], D["remote_reading"]
    e, q = mine(E[E.service_date >= days].evv_id), mine(R[R.reading_ts >= days].reading_id)
    for name, src, ids in (("evv_clock_events", "evv", set("IN-" + e) | set("OUT-" + e)), ("remote_readings", "iot", set("RR-" + q))):
        seen = set()
        for p in (root / "landing" / f"client={client}" / f"source={src}" / f"stream={name}").glob(f"*/{name}_{m:04d}.jsonl*"):
            raw = p.read_bytes()
            for line in (gzip.decompress(raw) if p.suffix == ".gz" else raw).decode().splitlines():
                seen.add(json.loads(line)["event_id"]); ev += 1
        if seen - ids or (ids - seen) - lost - late or seen & lost: bad.append(f"stream {name}: events do not match the batch records")
    return bad, len(found), len(miss), early, dict(Counter(K.fault_type)), files, ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/small")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--markets", type=int, help="check only this many markets")
    a = ap.parse_args()
    cfg = json.loads((Path(a.data) / "manifest.json").read_text())["config"]
    n = min(a.markets or cfg["markets"], cfg["markets"])
    with ProcessPoolExecutor(min(a.workers, n)) as ex: res = list(ex.map(check, [(a.data, m, cfg) for m in range(n)]))
    bad = [b for r in res for b in r[0]]
    early, kinds = Counter(), Counter()
    for r in res: early.update(r[3]); kinds.update(r[4])
    print(f"LANDING    {sum(r[5] for r in res):,} files and {sum(r[6] for r in res):,} stream events replayed for {n} of {cfg['markets']} markets")
    print(f"  {len(bad)} unexplained differences from the clean tables; {sum(r[1] for r in res):,} value faults found, {sum(r[2] for r in res)} listed but not found")
    for b in bad[:20]: print("  FAIL", b)
    print(f"  {sum(early.values())} records arrive before the record they point to", dict(early) or "")
    print("  faults planted:", dict(sorted(kinds.items())))
    ok = not bad and not early and not sum(r[2] for r in res)
    print("RESULT    ", "PASSED" if ok else "PROBLEMS")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
