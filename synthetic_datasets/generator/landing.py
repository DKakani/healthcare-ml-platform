"""Turn clean tables into the files source systems would send, with realistic problems.

landing/client=<id>/source=<system>/table=<table>/load_date=<date>/   one history file, then daily changes
landing/client=<id>/source=<system>/stream=<name>/event_date=<date>/  JSON lines for streaming practice

A changed record (a coverage end, a decided claim, a finished visit) is sent again on the day it changes,
as it looked that day. Every injected problem is written to answer_key/injected_faults.
"""
import gzip, json
from pathlib import Path
import numpy as np
import pandas as pd
from .reference import CAL, LABS
from .schema import TABLES

DAYS = 14                                        # days of daily files after the history file
D1 = pd.Timedelta(days=1)
SOURCE = {t: s for s, ts in {
    "emr": "facility provider member member_condition appointment encounter encounter_diagnosis encounter_service vital_sign",
    "lab": "lab_result", "payer": "eligibility prior_authorization remittance remittance_line",
    "evv": "worker worker_credential care_episode home_visit evv_visit", "clearinghouse": "claim claim_line",
    "billing": "patient_statement patient_payment", "assets": "device device_assignment device_usage_weekly device_maintenance",
    "erp": "supply_usage purchase_order inventory_daily", "iot": "remote_reading"}.items() for t in ts.split()}
# How each client formats its files. The pipeline has to bring these to one standard.
US, US_TS = "%m/%d/%Y", "%m/%d/%Y %H:%M:%S"
FORMATS = [
    {"sep": ",", "date": "%Y-%m-%d", "ts": "%Y-%m-%d %H:%M:%S", "rename": {}, "sex": {}, "lower_status": False},
    {"sep": "|", "date": US, "ts": US_TS, "rename": {}, "sex": {}, "lower_status": False},
    {"sep": ",", "date": "%Y-%m-%d", "ts": "%Y-%m-%dT%H:%M:%SZ", "sex": {}, "lower_status": False,
     "rename": {"member_id": "patient_id", "birth_date": "dob", "service_code": "proc_cd", "billed_amount": "charge_amt", "primary_dx": "dx_1", "provider_id": "rendering_id"}},
    {"sep": ",", "date": US, "ts": US_TS, "rename": {"payer_id": "insurance_id", "start_date": "eff_date", "end_date": "term_date"}, "sex": {"F": "2", "M": "1"}, "lower_status": True},
    {"sep": "\t", "date": "%Y%m%d", "ts": "%Y%m%d%H%M%S", "sex": {}, "lower_status": True,
     "rename": {"facility_id": "site_id", "worker_id": "caregiver_id", "claim_id": "claim_ref", "status": "state_cd"}},
    {"sep": ";", "date": "%d-%b-%Y", "ts": "%d-%b-%Y %H:%M:%S", "sex": {"F": "Female", "M": "Male"}, "lower_status": False,
     "rename": {"member_id": "client_member_no", "units": "qty", "paid_amount": "amt_paid", "auth_id": "authorization_ref"}}]
STATUS = {"status", "claim_status", "line_status"}
NEW_NAME = {"appointment_ts": "appt_datetime"}   # client 1 renames this column without notice in the last week


def fmt_for(client): return FORMATS[(client - 1) % len(FORMATS)]


def as_text(df, table, f):
    """Exactly how a client writes the table: everything as text."""
    out = {}
    for c in TABLES[table]["cols"]:
        s, n = df[c["name"]], c["name"]
        if c["type"] == "date": s = s.dt.strftime(f["date"])
        elif c["type"] == "ts": s = s.dt.strftime(f["ts"])
        elif c["type"] == "money": s = s.map("{:.2f}".format)
        elif c["type"] == "bool": s = s.map({True: "Y", False: "N"})
        elif c["type"] == "num": s = s.map(lambda v: "" if pd.isna(v) else repr(float(v)))
        elif c["type"] in ("id", "int"): s = s.astype("Int64").astype("string")
        elif n == "sex" and f["sex"]: s = s.map(f["sex"])
        elif n in STATUS and f["lower_status"]: s = s.str.lower()
        out[f["rename"].get(n, n)] = s.astype("string").fillna("").to_numpy(object)
    return pd.DataFrame(out, dtype=object)


def timeline(D):
    """For each table: when a row first exists and when it later changes."""
    day = lambda s: s.dt.normalize()
    get = lambda t, c: pd.Series(D[t][c].to_numpy(), index=D[t][TABLES[t]["pk"]].astype("int64").to_numpy())
    look = lambda s, m: pd.Series(pd.to_datetime(s.astype("Int64").map(m)).to_numpy(), index=s.index)
    hi = lambda *a: pd.concat(a, axis=1).max(axis=1)
    enc = day(get("encounter", "end_ts")).fillna(day(get("encounter", "start_ts")))
    E, V, Q = D["care_episode"], D["home_visit"], D["prior_authorization"]
    ep = look(E.referral_encounter_id, enc).fillna(E.start_date - 20 * D1)
    ep_m = pd.Series(ep.to_numpy(), index=E.episode_id.to_numpy())
    req = day(get("prior_authorization", "requested_ts"))
    decided = day(D["remittance_line"].drop_duplicates("claim_id").set_index("claim_id").remittance_id.map(get("remittance", "received_ts")))
    sent = day(get("claim", "submission_ts"))
    old = pd.Timestamp("2023-12-31")
    fixed = lambda t: pd.Series(old, index=D[t].index)
    W, WC = D["worker"], D["worker_credential"]
    hired = pd.Series((W.hire_date - 14 * D1).to_numpy(), index=W.worker_id.to_numpy())
    dev = D["device"].set_index("device_id").purchase_date
    T = {
        "facility": (fixed("facility"),), "provider": (fixed("provider"),), "member": (day(D["member"].created_ts), D["member"].death_date), "member_condition": (fixed("member_condition"),),
        "appointment": (day(D["appointment"].booked_ts), day(D["appointment"].appointment_ts)), "encounter": (day(D["encounter"].end_ts).fillna(day(D["encounter"].start_ts)),),
        **{t: (look(D[t].encounter_id, enc),) for t in ("encounter_diagnosis", "encounter_service", "vital_sign")},
        "lab_result": (hi(day(D["lab_result"].resulted_ts), look(D["lab_result"].encounter_id, enc)),), "eligibility": (day(D["eligibility"].received_ts), day(D["eligibility"].termination_received_ts)),
        "prior_authorization": (day(Q.requested_ts), day(Q.decision_ts)), "remittance": (day(D["remittance"].received_ts),), "remittance_line": (look(D["remittance_line"].remittance_id, day(get("remittance", "received_ts"))),),
        "worker": (W.hire_date - 14 * D1, W.termination_date), "worker_credential": (hi(WC.issue_date, look(WC.worker_id, hired)),), "care_episode": (ep,),
        "home_visit": (hi(day(V.scheduled_start_ts) - 14 * D1, look(V.episode_id, ep_m), look(V.auth_id, req), look(V.worker_id, hired)), day(V.scheduled_start_ts)), "evv_visit": (D["evv_visit"].service_date,),
        "claim": (day(D["claim"].submission_ts), look(D["claim"].claim_id, decided)), "claim_line": (look(D["claim_line"].claim_id, sent),),
        "patient_statement": (D["patient_statement"].statement_date,), "patient_payment": (D["patient_payment"].payment_date,), "device": (dev.reset_index(drop=True), D["device"].retired_date), "device_assignment": (D["device_assignment"].start_date,),
        "device_usage_weekly": (D["device_usage_weekly"].week_start + 6 * D1,), "device_maintenance": (D["device_maintenance"].maintenance_date,),
        "supply_usage": (hi(D["supply_usage"].usage_date, look(D["supply_usage"].encounter_id, enc)),), "purchase_order": (D["purchase_order"].order_date, D["purchase_order"].received_date),
        "inventory_daily": (D["inventory_daily"].stock_date,), "remote_reading": (day(D["remote_reading"].reading_ts),)}
    return {t: (v[0], v[1] if len(v) > 1 else pd.Series(pd.NaT, index=v[0].index)) for t, v in T.items()}


BEFORE = {  # how a record looked before its later change: column -> earlier value, or another column to copy
    "member": {"death_date": None}, "appointment": {"status": "SCHEDULED"}, "eligibility": {"end_date": "=original_end_date", "termination_reason": None, "termination_received_ts": None},
    "prior_authorization": {"decision_ts": None, "status": "PENDING", "denial_reason": None, "approved_units": 0}, "worker": {"termination_date": None}, "home_visit": {"status": "SCHEDULED", "cancel_reason": None},
    "claim": {"claim_status": "PENDING"}, "device": {"status": "ACTIVE", "retired_date": None}, "purchase_order": {"received_date": None, "received_quantity": 0, "status": "OPEN"}}


def state(df, table, changed, when):
    """Rows as they looked at the end of day `when`."""
    q = (changed > when).to_numpy()
    if table not in BEFORE or not q.any(): return df
    df = df.copy()
    for c, v in BEFORE[table].items():
        if isinstance(v, str) and v[0] == "=": df.loc[q, c] = df.loc[q, v[1:]]
        elif v is None: df[c] = df[c].mask(q)
        else: df.loc[q, c] = v
    return df


class Faults:
    def __init__(self): self.rows = []
    def add(self, kind, table, file="", key="", column="", original="", sent="", note=""):
        self.rows.append((kind, table, file, key, column, original, sent, note))
    def frame(self): return pd.DataFrame(self.rows, columns=["fault_type", "table", "file", "row_id", "column", "original_value", "sent_value", "note"])


def spoil_values(D, client, r, F):
    """Wrong or missing values inside otherwise normal files. Returns altered copies."""
    D = dict(D)
    def change(kind, table, col, share, fn, where=None, also=None):
        df = D[table] = D[table].copy()
        ok = np.ones(len(df), bool) if where is None else where(df).to_numpy()
        i = np.flatnonzero(ok & (r.random(len(df)) < share))
        if not len(i): return
        pk, old = df[TABLES[table]["pk"]].to_numpy()[i], df[col].to_numpy()[i]
        new = fn(old)
        df[col] = df[col].astype(object)
        df.iloc[i, df.columns.get_loc(col)] = new
        for k, a, b in zip(pk, old, new): F.add(kind, table, "", k, col, a, "" if b is None or b is pd.NA else b)
        if also:
            c2, v2 = also
            o2 = df[c2].to_numpy()[i]
            df.iloc[i, df.columns.get_loc(c2)] = v2
            for k, a in zip(pk, o2): F.add(kind, table, "", k, c2, a, v2)
    none = lambda a: [None] * len(a)
    change("missing_value", "member", "phone", .02, none)
    change("missing_value", "member", "zip_code", .01, none)
    change("missing_value", "encounter", "primary_dx", .002, none)
    change("wrong_unit", "lab_result", "result_value", .004, lambda a: np.round(a.astype(float) / 18.016, 2), lambda d: d.loinc_code == "2339-0", ("unit", "mmol/L"))
    change("placeholder_value", "lab_result", "result_value", .001, lambda a: np.full(len(a), -999.), lambda d: d.result_value > 0)
    change("orphan_key", "lab_result", "encounter_id", .0008, lambda a: a.astype("int64") + 9 * 10**15)
    change("impossible_value", "claim_line", "units", .0005, lambda a: -np.abs(a.astype("int64")))
    change("impossible_value", "vital_sign", "heart_rate", .0008, lambda a: a.astype("int64") * 10)
    for t in ("lab_result", "claim_line", "vital_sign"):
        for c in TABLES[t]["cols"]:
            if c["type"] in ("id", "int"): D[t][c["name"]] = D[t][c["name"]].astype("Int64")
            elif c["type"] == "num": D[t][c["name"]] = D[t][c["name"]].astype(float)
    return D


def messy_names():
    """Names other labs use for our tests, taken from the messy-labs source."""
    names = CAL["messy_lab_names"]
    names = names if isinstance(names, list) else [x for v in names.values() for x in (v if isinstance(v, list) else [v])]
    out = {}
    for code, full, *_ in LABS:
        word = full.split()[-1].lower() if full != "Total cholesterol" else "total"
        near = [n for n in names if isinstance(n, str) and word in n.lower()]
        out[code] = [full, full.upper(), full.lower().replace(" ", "_"), " " + full + " "] + near[:3]
    return out


def write_landing(D, m, cfg, out):
    r = np.random.default_rng([cfg["seed"], m, 1])
    client, F = m % cfg["clients"] + 1, Faults()
    f = fmt_for(client)
    root, gz = Path(out) / "landing" / f"client={client}", cfg["format"] != "csv"
    last = pd.Timestamp(cfg["as_of"])
    cut = last - DAYS * D1
    when = timeline(D)
    S = spoil_values(D, client, r, F)
    names = messy_names()

    def put(text, table, date, tag="", raw=None):
        p = root / f"source={SOURCE[table]}" / f"table={table}" / f"load_date={date:%Y-%m-%d}"
        p.mkdir(parents=True, exist_ok=True)
        p = p / f"{table}_{m:04d}{tag}.csv{'.gz' if gz else ''}"
        raw = raw if raw is not None else text.to_csv(index=False, sep=f["sep"], lineterminator="\n")
        p.write_bytes(gzip.compress(raw.encode(), 5, mtime=0) if gz else raw.encode())
        return p.relative_to(Path(out) / "landing").as_posix(), raw

    days = [cut + i * D1 for i in range(1, DAYS + 1)]
    sizes = when["claim"][0].value_counts()
    busy = [d for d in days[1:-4] if sizes.get(d, 0) >= 5] or days[1:-4]
    twice, cutoff = busy[int(r.integers(len(busy)))], busy[int(r.integers(len(busy)))]
    pays = [d for d in days[:-4] if (when["remittance_line"][0] == d).any()]
    late = pays[int(r.integers(len(pays)))] if pays else None
    for t in SOURCE:
        first, changed = when[t]
        changed = changed.where(changed <= last)
        changed = changed.where(~(changed < first), first)
        for date in [cut] + days:
            q = (first <= cut) if date == cut else (first == date) | (changed == date)
            q = q.to_numpy()
            if not q.any(): continue
            df = as_text(state(S[t][q], t, changed[q], date), t, f)
            if t == "lab_result":                                             # one client sends local test names, not standard codes
                codes = df["loinc_code"].to_numpy()
                pick = r.random(len(df))
                df.insert(4, "local_test_name", [names[c][int(u * len(names[c]))] for c, u in zip(codes, pick)])
                if client % 4 == 0: df = df.drop(columns="loinc_code")
            tag = "_history" if date == cut else ""
            if date == cut and t in ("appointment", "claim"):
                i = np.flatnonzero(r.random(len(df)) < .003)
                for k in df.iloc[i, 0]: F.add("duplicate_row", t, "history file", k, note="exact copy later in the same file")
                df = pd.concat([df, df.iloc[i]])
            if t == "appointment" and client % 4 == 1 and date > last - 7 * D1:
                df = df.rename(columns=NEW_NAME)
                F.add("renamed_column", t, f"load_date={date:%Y-%m-%d}", column="appointment_ts", sent=NEW_NAME["appointment_ts"], note="sent without notice")
            if t == "claim_line" and date == cutoff:
                full = df.to_csv(index=False, sep=f["sep"], lineterminator="\n")
                half = full[:len(full) // 2]
                name, _ = put(None, t, date, raw=half)
                again, _ = put(None, t, date + D1, "_resend", raw=full)
                F.add("truncated_file", t, name, note=f"cut at about half size; complete file is {again}")
                continue
            if t == "remittance_line" and date == late:
                name, _ = put(df, t, date + 3 * D1, f"_for_{date:%Y%m%d}")
                F.add("late_file", t, name, note=f"should have arrived on {date:%Y-%m-%d}")
                continue
            name, raw = put(df, t, date, tag)
            if t == "claim" and date == twice:
                name, _ = put(None, t, date, "_copy", raw=raw)
                F.add("duplicate_upload", t, name, note="same content uploaded twice")

    # streams
    iso = lambda s: s.dt.strftime("%Y-%m-%dT%H:%M:%SZ").to_numpy()
    def stream(name, source, table, ev):
        """ev needs event_id and ts; adds delays, repeats, disorder and losses."""
        n = len(ev)
        if not n: return
        ev = ev.reset_index(drop=True)
        delay = np.where(r.random(n) < .03, r.uniform(1800, 2 * 86400, n), r.exponential(8, n))
        ev["sent"] = ev.ts + pd.to_timedelta(delay.astype(int), unit="s")
        lost = r.random(n) < .003
        for k in ev.event_id[lost]: F.add("lost_event", name, key=k, note="never sent; the daily batch file has the record")
        for k in ev.event_id[~lost & (delay >= 1800)]: F.add("late_event", name, key=k)
        ev = ev[~lost]
        rep = ev[r.random(len(ev)) < .01].copy()
        rep["sent"] += pd.to_timedelta(r.integers(1, 600, len(rep)), unit="s")
        for k in rep.event_id: F.add("duplicate_event", name, key=k)
        ev = pd.concat([ev, rep])
        ev = ev[ev.sent <= last + D1].sort_values("sent", kind="stable")
        ev["event_ts"], ev["sent_ts"], ev["day"] = iso(ev.ts), iso(ev.sent), ev.sent.dt.strftime("%Y-%m-%d")
        for d, g in ev.drop(columns=["ts", "sent"]).groupby("day"):
            p = root / f"source={source}" / f"stream={name}" / f"event_date={d}"
            p.mkdir(parents=True, exist_ok=True)
            body = g.drop(columns="day").to_json(orient="records", lines=True)
            p = p / f"{name}_{m:04d}.jsonl{'.gz' if gz else ''}"
            p.write_bytes(gzip.compress(body.encode(), 5, mtime=0) if gz else body.encode())
    e = D["evv_visit"][D["evv_visit"].service_date > cut]
    base = e[["visit_id", "worker_id", "member_id", "service_code", "capture_method"]].astype({"visit_id": "int64", "worker_id": "int64", "member_id": "int64"})
    a = base.assign(event_id="IN-" + e.evv_id.astype(str), event_type="CLOCK_IN", latitude=e.clock_in_latitude, longitude=e.clock_in_longitude, ts=e.clock_in_ts)
    b = base.assign(event_id="OUT-" + e.evv_id.astype(str), event_type="CLOCK_OUT", latitude=np.nan, longitude=np.nan, ts=e.clock_out_ts)
    stream("evv_clock_events", "evv", "evv_visit", pd.concat([a, b]))
    q = D["remote_reading"][D["remote_reading"].reading_ts >= cut + D1]
    stream("remote_readings", "iot", "remote_reading", q[["assignment_id", "member_id", "systolic_bp", "diastolic_bp", "heart_rate", "spo2_pct"]].astype("int64").assign(event_id="RR-" + q.reading_id.astype(str), ts=q.reading_ts))
    p = Path(out) / "answer_key" / "injected_faults"
    p.mkdir(parents=True, exist_ok=True)
    F.frame().assign(client_id=client).to_csv(p / f"part-{m:05d}.csv", index=False, lineterminator="\n")


def write_reference(df, table, cfg, out):
    p = Path(out) / "landing" / "reference" / f"table={table}"
    p.mkdir(parents=True, exist_ok=True)
    as_text(df, table, FORMATS[0]).to_csv(p / f"{table}.csv", index=False, lineterminator="\n")
    key = Path(out) / "answer_key"
    key.mkdir(exist_ok=True)
    (key / "client_formats.json").write_text(json.dumps({str(c + 1): fmt_for(c + 1) for c in range(cfg["clients"])}, indent=1))
