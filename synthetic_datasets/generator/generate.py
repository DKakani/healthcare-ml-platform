"""Create a dataset.  python -m generator.generate --scale small"""
import argparse, json, shutil, time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from . import reference
from .landing import write_landing, write_reference
from .market import Market, NONE
from .schema import TABLES

ROOT = Path(__file__).resolve().parents[1]
SCALES = json.loads((ROOT / "scales.json").read_text())
PA = {"id": pa.int64(), "int": pa.int32(), "num": pa.float64(), "money": pa.decimal128(12, 2), "str": pa.string(), "bool": pa.bool_(), "date": pa.date32(), "ts": pa.timestamp("us")}


def frame(table, data):
    """Turn internal arrays (days, seconds, cents, -1) into properly typed columns."""
    out = {}
    names = [c["name"] for c in TABLES[table]["cols"]]
    assert list(data) == names, (table, set(names) ^ set(data))
    for c in TABLES[table]["cols"]:
        a, t = np.asarray(data[c["name"]]) if c["type"] != "str" else data[c["name"]], c["type"]
        if t == "date": s = pd.Series(np.where(a == NONE, np.datetime64("NaT", "D"), a.astype("datetime64[D]")).astype("datetime64[s]"))
        elif t == "ts": s = pd.Series(np.where(a == NONE, np.datetime64("NaT", "s"), a.astype("datetime64[s]")).astype("datetime64[s]"))
        elif t == "money": s = pd.Series(np.round(a.astype(float) / 100, 2))
        elif t in ("id", "int"):
            s = pd.Series(a.astype(np.int64))
            if c["null"]: s = s.astype("Int64").mask(a == -1)
        elif t == "bool": s = pd.Series(a.astype(bool))
        elif t == "num": s = pd.Series(a.astype(float)).round(6)
        else: s = pd.Series(np.asarray(a, dtype=object), dtype="str")
        out[c["name"]] = s
    return pd.DataFrame(out)


def save(df, table, folder, part, fmt):
    folder = Path(folder) / table
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"part-{part:05d}.{fmt}"
    if fmt == "csv":
        df = df.copy()
        for c in TABLES.get(table, {}).get("cols", []):
            if c["type"] == "date": df[c["name"]] = df[c["name"]].dt.strftime("%Y-%m-%d")
            elif c["type"] == "ts": df[c["name"]] = df[c["name"]].dt.strftime("%Y-%m-%d %H:%M:%S")
            elif c["type"] == "money": df[c["name"]] = df[c["name"]].map("{:.2f}".format)
        df.to_csv(f, index=False, lineterminator="\n")
    else:
        cols = {c["name"]: c["type"] for c in TABLES[table]["cols"]} if table in TABLES else None
        sch = pa.schema([(n, PA[t]) for n, t in cols.items()]) if cols else None
        if cols:
            arrays = [pa.array(df[n].map("{:.2f}".format)).cast(PA[t]) if t == "money" else pa.array(df[n], from_pandas=True).cast(PA[t]) for n, t in cols.items()]
            pq.write_table(pa.Table.from_arrays(arrays, schema=sch), f, compression="zstd")
        else: df.to_parquet(f)


def work(a):
    m, members, cfg, out, fmt = a
    data, key = Market(m, members, cfg).run()
    n, frames = {}, {}
    for t, d in data.items():
        df = frames[t] = frame(t, d)
        n[t] = len(df)
        save(df, t, Path(out) / "clean", m, fmt)
    for t, d in key.items():
        if len(next(iter(d.values()))): save(pd.DataFrame(d), t, Path(out) / "answer_key", m, "csv")
    if cfg["landing"]: write_landing(frames, m, cfg, Path(out))
    return n


def merge_csv(folder):
    """Small sets read better as one file per table."""
    for d in [p for p in Path(folder).iterdir() if p.is_dir()]:
        with open(d.with_suffix(".csv"), "wb") as w:
            for i, p in enumerate(sorted(d.glob("part-*.csv"))):
                with open(p, "rb") as r:
                    if i: r.readline()
                    shutil.copyfileobj(r, w)
        shutil.rmtree(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scale", choices=SCALES, default="small")
    ap.add_argument("--out", help="output folder (default data/<scale>)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    cfg = dict(SCALES[a.scale])
    if a.seed is not None: cfg["seed"] = a.seed
    out = Path(a.out) if a.out else ROOT / "data" / a.scale
    if out.exists():
        if not (out / "manifest.json").exists() and any(out.iterdir()): raise SystemExit(f"{out} has files this tool did not make; choose another folder")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "manifest.json").write_text("{}")
    t0, total = time.time(), {}
    for t, d in reference.tables(cfg["clients"]).items():
        df = frame(t, {k: np.asarray(v, dtype=object) if isinstance(v, list) and any(x is None for x in v) and not isinstance(next((x for x in v if x is not None), ""), str) else v for k, v in d.items()})
        total[t] = len(df)
        save(df, t, out / "clean", 0, cfg["format"])
        if cfg["landing"]: write_reference(df, t, cfg, out)
    jobs = [(m, cfg["members_per_market"], cfg, str(out), cfg["format"]) for m in range(cfg["markets"])]
    with ProcessPoolExecutor(min(a.workers, len(jobs))) as ex:
        for i, n in enumerate(ex.map(work, jobs), 1):
            for t, k in n.items(): total[t] = total.get(t, 0) + k
            if i % 20 == 0: print(f"{i}/{len(jobs)} markets, {time.time() - t0:.0f}s", flush=True)
    if cfg["format"] == "csv":
        merge_csv(out / "clean"); merge_csv(out / "answer_key")
    order = {t: total[t] for t in TABLES}
    (out / "manifest.json").write_text(json.dumps({"scale": a.scale, "config": cfg, "generated_at": datetime.now().isoformat(timespec="seconds"), "total_rows": sum(order.values()), "rows": order}, indent=1))
    print(f"{sum(order.values()):,} rows in {len(order)} tables, {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
