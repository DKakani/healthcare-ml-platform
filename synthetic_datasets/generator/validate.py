"""Check a generated dataset.  python -m generator.validate --data data/small

1. Structure: columns, keys, relationships, required values
2. Business rules: things that must never happen in the clean tables
3. Realism: measured rates against expected ranges
4. ML signal: simple models, trained on older data and tested on newer data
"""
import argparse, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
from .reference import CAL
from .schema import TABLES


def load(root, part=None):
    out = {}
    for t, d in TABLES.items():
        f = Path(root) / "clean" / f"{t}.csv"
        if f.exists():
            dt = [c["name"] for c in d["cols"] if c["type"] in ("date", "ts")]
            ty = {c["name"]: "str" for c in d["cols"] if c["type"] == "str"} | {c["name"]: "Int64" for c in d["cols"] if c["type"] in ("id", "int")}
            out[t] = pd.read_csv(f, dtype=ty, parse_dates=dt, keep_default_na=False, na_values=[""])
        else:
            fs = sorted((Path(root) / "clean" / t).glob("*.parquet"))
            df = pd.read_parquet(fs[0] if len(fs) == 1 or part is None else fs[part])
            for c in d["cols"]:
                if c["type"] in ("date", "ts"): df[c["name"]] = pd.to_datetime(df[c["name"]])
                elif c["type"] == "money": df[c["name"]] = df[c["name"]].astype(float)
                elif c["type"] in ("id", "int"): df[c["name"]] = df[c["name"]].astype("Int64")
            out[t] = df
    return out


def structure(D):
    bad = []
    for t, d in TABLES.items():
        df = D[t]
        if list(df.columns) != [c["name"] for c in d["cols"]]: bad.append(f"{t}: columns differ from schema")
        if df[d["pk"]].isna().any() or df[d["pk"]].duplicated().any(): bad.append(f"{t}: primary key empty or repeated")
        for c in d["cols"]:
            v = df[c["name"]]
            if not c["null"] and v.isna().any(): bad.append(f"{t}.{c['name']}: {v.isna().sum()} empty values")
            if c["fk"]:
                k = v.dropna()
                miss = ~k.isin(D[c["fk"][0]][c["fk"][1]])
                if miss.any(): bad.append(f"{t}.{c['name']}: {miss.sum()} rows with no parent in {c['fk'][0]}")
    return bad


def rules(D, as_of):
    now = pd.Timestamp(as_of) + pd.Timedelta(hours=23, minutes=59, seconds=59)
    R = {}
    M, E, V, W, C, L, A = (D[k] for k in ("member", "encounter", "home_visit", "worker", "claim", "claim_line", "prior_authorization"))
    EL, RL, RM, EV, AP, EP = (D[k] for k in ("eligibility", "remittance_line", "remittance", "evv_visit", "appointment", "care_episode"))
    ix = lambda t, c: D[t].set_index(TABLES[t]["pk"])[c]
    def rule(name, mask): R[name] = int(np.asarray(pd.Series(mask).fillna(False).astype(bool)).sum())
    def overlap(df, key, a, b, strict=True):
        q = df.sort_values([key, a])
        same = q[key].eq(q[key].shift())
        return same & (q[a].lt(q[b].shift()) if strict else q[a].le(q[b].shift()))
    death = ix("member", "death_date")
    late = lambda m, d: d.dt.normalize() > m.map(death)
    # tenants: ids are issued in blocks per market, and a market belongs to one client
    home = lambda s: (s.dropna().astype("int64") - 1) // 10**8
    tenant = [t for t, d in TABLES.items() if d["domain"] != "reference" and t != "client"]
    n = 0
    for t in tenant:
        for c in TABLES[t]["cols"]:
            if c["fk"] and c["fk"][0] in tenant:
                q = D[t][[TABLES[t]["pk"], c["name"]]].dropna()
                n += int((home(q.iloc[:, 0]).to_numpy() != home(q.iloc[:, 1]).to_numpy()).sum())
    R["record points to another client's record"] = n
    rule("member and home facility belong to different clients", M.client_id != M.primary_facility_id.map(ix("facility", "client_id")))
    rule("claim and member belong to different clients", C.client_id != C.member_id.map(ix("member", "client_id")))
    rule("member born after death", M.death_date < M.birth_date)
    rule("encounter after death", late(E.member_id, E.start_ts))
    rule("home visit after death", late(V.member_id, V.scheduled_start_ts))
    rule("coverage continues after death (30 days allowed for the notice)", (EL.end_date > EL.member_id.map(death)) & (EL.member_id.map(death) < now - pd.Timedelta(days=31)))
    rule("coverage ends before it starts", EL.end_date < EL.start_date)
    rule("two primary coverages on one day", overlap(EL[EL.coverage_order == "PRIMARY"], "member_id", "start_date", "end_date", False))
    rule("early end without a reason or notice date", (EL.end_date < EL.original_end_date) & (EL.termination_reason.isna() | EL.termination_received_ts.isna()))
    rule("plan belongs to another payer", EL.plan_id.map(ix("plan", "payer_id")) != EL.payer_id)
    rule("two bookings in one provider slot", AP.duplicated(["provider_id", "appointment_ts"]))
    rule("booked after the appointment", AP.booked_ts > AP.appointment_ts)
    rule("future appointment already decided", (AP.appointment_ts > now) != (AP.status == "SCHEDULED"))
    done = AP[AP.status == "COMPLETED"].appointment_id
    linked = E.appointment_id.dropna()
    rule("completed appointment without encounter", ~done.isin(linked))
    rule("encounter from an appointment that was not completed", ~linked.isin(done))
    rule("encounter member differs from appointment member", E.dropna(subset="appointment_id").pipe(lambda q: q.appointment_id.map(ix("appointment", "member_id")) != q.member_id))
    rule("encounter at a facility that is not the provider's", E.provider_id.map(ix("provider", "facility_id")) != E.facility_id)
    stay = E[E.encounter_type == "INPATIENT"]
    rule("overlapping hospital stays", overlap(stay, "member_id", "start_ts", "end_ts"))
    rule("result before collection", D["lab_result"].resulted_ts < D["lab_result"].collected_ts)
    rule("worker double booked", overlap(V, "worker_id", "scheduled_start_ts", "scheduled_end_ts"))
    q = EV.merge(V[["visit_id", "worker_id", "member_id", "status", "service_code"]], on="visit_id", suffixes=("", "_v"))
    rule("EVV worker times overlap", overlap(EV, "worker_id", "clock_in_ts", "clock_out_ts"))
    rule("EVV disagrees with its visit", (q.worker_id != q.worker_id_v) | (q.member_id != q.member_id_v) | (q.service_code != q.service_code_v) | (q.status != "COMPLETED"))
    R["completed visits without exactly one EVV record"] = abs(int((V.status == "COMPLETED").sum()) - EV.visit_id.nunique()) + int(EV.visit_id.duplicated().sum())
    rule("clock out before clock in", EV.clock_out_ts <= EV.clock_in_ts)
    rule("visit by a worker not employed that day", (V.scheduled_start_ts.dt.normalize() < V.worker_id.map(ix("worker", "hire_date"))) | (V.scheduled_start_ts.dt.normalize() > V.worker_id.map(ix("worker", "termination_date"))))
    rule("visit by the wrong discipline", V.worker_id.map(ix("worker", "discipline")) != V.episode_id.map(ix("care_episode", "discipline")))
    rule("visit outside its episode", (V.scheduled_start_ts.dt.normalize() < V.episode_id.map(ix("care_episode", "start_date"))) | (V.scheduled_start_ts.dt.normalize() > V.episode_id.map(ix("care_episode", "end_date"))))
    q = V.dropna(subset="auth_id")
    d = q.scheduled_start_ts.dt.normalize()
    rule("visit linked to an authorization that does not cover it", (d < q.auth_id.map(ix("prior_authorization", "start_date"))) | (d > q.auth_id.map(ix("prior_authorization", "end_date"))) | (q.auth_id.map(ix("prior_authorization", "status")) != "APPROVED") | (q.auth_id.map(ix("prior_authorization", "member_id")) != q.member_id))
    rule("authorization decided before requested", A.decision_ts < A.requested_ts)
    q = L.dropna(subset="auth_id")
    rule("claim line uses an authorization that had not started", q.service_date < q.auth_id.map(ix("prior_authorization", "start_date")))
    q = E[E.encounter_type == "INPATIENT"].merge(A[A.service_code == "0120"], on="member_id")
    rule("hospital authorization requested before admission", (q.start_date == q.start_ts.dt.normalize()) & (q.requested_ts < q.start_ts))
    R["clinic hours with no appointments"] = 9 - int(AP.appointment_ts.dt.hour.nunique())
    rule("two loans of one device at once", overlap(D["device_assignment"], "device_id", "start_date", "end_date", False))
    rule("device used before purchase", D["device_assignment"].start_date < D["device_assignment"].device_id.map(ix("device", "purchase_date")))
    # money
    cents = lambda s: (s.astype(float) * 100).round().astype("int64")
    ls = L.assign(b=cents(L.billed_amount)).groupby("claim_id").b.sum()
    rule("claim total differs from its lines", C.claim_id.map(ls).astype("Int64") != cents(C.billed_amount))
    m = {k: cents(RL[k]) for k in ("billed_amount", "contractual_adjustment", "patient_responsibility", "paid_amount", "denied_amount", "allowed_amount")}
    rule("remittance line does not balance", m["billed_amount"] != m["contractual_adjustment"] + m["patient_responsibility"] + m["paid_amount"] + m["denied_amount"])
    rule("negative money", pd.concat(list(m.values())) < 0)
    rule("claim line decided twice", RL.claim_line_id.duplicated())
    rule("remittance line on the wrong claim", RL.claim_line_id.map(ix("claim_line", "claim_id")) != RL.claim_id)
    rule("remittance line billed amount differs", RL.claim_line_id.map(ix("claim_line", "billed_amount")).astype(float).sub(RL.billed_amount.astype(float)).abs() > .001)
    rs = RL.assign(p=m["paid_amount"]).groupby("remittance_id").p.sum()
    rule("remittance total differs from its lines", RM.remittance_id.map(rs) != cents(RM.total_paid))
    rule("remittance payer differs from claim payer", RL.claim_id.map(ix("claim", "payer_id")) != RL.remittance_id.map(ix("remittance", "payer_id")))
    rule("denial without a reason, or reason without denial", (RL.line_status == "DENIED") != RL.carc_code.notna())
    rule("paid before the payer had the claim", RL.remittance_id.map(ix("remittance", "payment_date")) < RL.claim_id.map(ix("claim", "payer_received_ts")).dt.normalize())
    g = RL.groupby("claim_id").line_status.agg(lambda s: "DENIED" if (s == "DENIED").all() else "PAID" if (s == "PAID").all() else "PARTIAL")
    rule("claim status disagrees with remittance", C.claim_id.map(g).fillna("PENDING") != C.claim_status)
    q = C.merge(EL[["eligibility_id", "member_id", "payer_id", "start_date", "original_end_date", "received_ts"]], on="eligibility_id", suffixes=("", "_e"))
    rule("claim billed to coverage of another member or payer", (q.member_id != q.member_id_e) | (q.payer_id != q.payer_id_e))
    rule("claim billed to coverage not known at submission", (q.received_ts > q.submission_ts) | (q.service_from < q.start_date) | (q.service_from > q.original_end_date))
    rule("submitted before the service", C.submission_ts.dt.normalize() < C.service_to)
    rule("replacement without an original", (C.frequency_code == "7") != C.original_claim_id.notna())
    rule("line does not have exactly one source", L[["visit_id", "encounter_service_id", "assignment_id"]].notna().sum(axis=1) != 1)
    q = L.dropna(subset="visit_id")
    rule("billed home visit was not completed", q.visit_id.map(ix("home_visit", "status")) != "COMPLETED")
    rule("billed units differ from EVV units", q.visit_id.map(EV.set_index("visit_id").billable_units) != q.units)
    S, P = D["patient_statement"], D["patient_payment"]
    rule("patient paid more than billed", P.groupby("statement_id").amount.sum().sub(S.set_index("statement_id").amount_due).gt(.005))
    rule("payment before statement", P.payment_date < P.statement_id.map(ix("patient_statement", "statement_date")))
    # stock
    I = D["inventory_daily"].sort_values(["facility_id", "item_id", "stock_date"])
    rule("stock does not balance", I.opening_quantity + I.received_quantity - I.issued_quantity != I.closing_quantity)
    same = I.facility_id.eq(I.facility_id.shift()) & I.item_id.eq(I.item_id.shift())
    rule("opening stock differs from previous close", same & (I.opening_quantity != I.closing_quantity.shift()))
    rule("negative stock", I[["opening_quantity", "closing_quantity", "issued_quantity"]].min(axis=1) < 0)
    U = D["supply_usage"].groupby(["facility_id", "item_id"]).quantity.sum()
    J = I.assign(n=I.issued_quantity + I.unmet_quantity).groupby(["facility_id", "item_id"]).n.sum()
    rule("stock used differs from usage records", U.sub(J, fill_value=0) != 0)
    PO = D["purchase_order"].groupby(["facility_id", "item_id"]).received_quantity.sum()
    rule("stock received differs from purchase orders", I.groupby(["facility_id", "item_id"]).received_quantity.sum().sub(PO, fill_value=0) != 0)
    for t, c in (("encounter", "start_ts"), ("claim", "submission_ts"), ("remittance", "received_ts"), ("evv_visit", "clock_in_ts"), ("lab_result", "resulted_ts"), ("eligibility", "termination_received_ts"), ("patient_payment", "payment_date")):
        rule(f"{t} dated after the as-of date", D[t][c] > now)
    return R


def realism(D):
    """Counts as (numerator, denominator), so results from many parts can be added up."""
    AP, C, RL, EV, V, EL, L, E, A, P = (D[k] for k in ("appointment", "claim", "remittance_line", "evv_visit", "home_visit", "eligibility", "claim_line", "encounter", "prior_authorization", "provider"))
    f = lambda m: (int(m.sum()), int(len(m)))
    past = AP[AP.status.isin(["COMPLETED", "NO_SHOW"])]
    lead = (past.appointment_ts.dt.normalize() - past.booked_ts.dt.normalize()).dt.days
    o = RL[RL.claim_id.isin(C[C.frequency_code == "1"].claim_id)]
    dn = o[o.line_status == "DENIED"].carc_code
    I = D["inventory_daily"]
    st = E[E.encounter_type == "INPATIENT"].sort_values(["member_id", "start_ts"])
    gap = (st.start_ts.shift(-1) - st.end_ts).dt.days.where(st.member_id.eq(st.member_id.shift(-1)))
    age = (pd.Timestamp("2024-01-01") - D["member"].birth_date).dt.days / 365.25
    dm = D["member_condition"][D["member_condition"].icd10_code == "E11.9"].member_id
    lab = D["lab_result"][D["lab_result"].loinc_code == "4548-4"]
    q = C[C.frequency_code == "1"]
    billed = L.visit_id.dropna().nunique()
    prov = o.merge(L[["claim_line_id", "service_code"]], on="claim_line_id")
    return {
        "no-show rate": (*f(past.status == "NO_SHOW"), .14, .25), "no-show rate, same day": (*f(past[lead == 0].status == "NO_SHOW"), .02, .09), "no-show rate, over 14 days": (*f(past[lead > 14].status == "NO_SHOW"), .20, .38),
        "claim lines denied first time": (*f(o.line_status == "DENIED"), .05, .16),
        "denials: coverage ended": (*f(dn == "27"), .05, .35), "denials: authorization": (*f(dn.isin(["197", "198"])), .15, .60), "denials: missing information": (*f(dn == "16"), .08, .40), "denials: medical necessity": (*f(dn == "50"), .08, .40),
        "denials: late filing": (*f(dn == "29"), .005, .12), "coverage ended early": (*f(EL.end_date < EL.original_end_date), .03, .14), "early endings reported late": (*f((EL.termination_received_ts > EL.end_date + pd.Timedelta(days=1))[EL.end_date < EL.original_end_date]), .15, .65),
        "home visits missed": (*f(V[V.status != "SCHEDULED"].status == "MISSED"), .01, .06), "EVV with manual edit": (*f(EV.is_manual_edit), .02, .15), "EVV with exception": (*f(EV.exception_code.notna()), .02, .16), "EVV not verified": (*f(~EV.is_verified), .001, .03),
        "completed home visits billed": (billed, int((V.status == "COMPLETED").sum()), .85, .995), "authorizations refused": (*f(A[A.status != "PENDING"].status == "DENIED"), .02, .12),
        "readmitted within 30 days": (*f((gap <= 30)[st.end_ts.notna()]), .08, .25), "stock-out days": (*f(I.unmet_quantity > 0), .0005, .05),
        "seniors with diabetes": (int(dm.isin(D["member"][age >= 65].member_id).sum()), int((age >= 65).sum()), .22, .42), "diabetics with A1c 6.5 or more": (*f(lab[lab.member_id.isin(dm)].result_value >= 6.5), .65, .95), "others with A1c 6.5 or more": (*f(lab[~lab.member_id.isin(dm)].result_value >= 6.5), 0, .05),
        "payer pays of billed": (int(RL.paid_amount.astype(float).sum()), int(RL.billed_amount.astype(float).sum()), .25, .70)}


def signal(D):
    """Out-of-time AUC for the planned models, using only facts known at prediction time."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    out = {}
    def fit(name, X, y, when, lo, hi):
        o = np.argsort(when.to_numpy(), kind="stable")
        X, y = X.iloc[o].astype(float).to_numpy(), y.iloc[o].astype(int).to_numpy()
        k = int(.75 * len(y))
        if y[:k].sum() < 20 or y[k:].sum() < 10: out[name] = (None, len(y), float(y.mean()), lo, hi); return
        m = HistGradientBoostingClassifier(max_iter=120, learning_rate=.06, max_leaf_nodes=12, min_samples_leaf=40, l2_regularization=2, random_state=0).fit(X[:k], y[:k])
        out[name] = (float(roc_auc_score(y[k:], m.predict_proba(X[k:])[:, 1])), len(y), float(y.mean()), lo, hi)
    code = lambda s: pd.Series(pd.factorize(s, sort=True)[0], index=s.index)
    birth, cond = D["member"].set_index("member_id").birth_date, D["member_condition"].groupby("member_id").size()
    # no-show, with each member's own history up to the booking
    a = D["appointment"].sort_values("appointment_ts")
    a = a[a.status.isin(["COMPLETED", "NO_SHOW"])].copy()
    a["y"] = a.status == "NO_SHOW"
    g = a.groupby("member_id").y
    a["prev"], a["seen"] = g.cumsum() - a.y, g.cumcount()
    X = pd.DataFrame({"lead": (a.appointment_ts - a.booked_ts).dt.total_seconds() / 86400, "age": (a.appointment_ts - a.member_id.map(birth)).dt.days, "remind": a.reminder_sent, "tele": code(a.visit_type), "rate": (a.prev + 1) / (a.seen + 5), "seen": a.seen})
    fit("appointment no-show", X, a.y, a.appointment_ts, .62, .90)
    # denial at submission
    C, L, RL, A, EL = D["claim"], D["claim_line"], D["remittance_line"], D["prior_authorization"].set_index("auth_id"), D["eligibility"].set_index("eligibility_id")
    c = C[C.frequency_code == "1"].merge(RL.assign(y=RL.line_status == "DENIED").groupby("claim_id").y.max().rename("y"), left_on="claim_id", right_index=True)
    l = L[L.claim_id.isin(c.claim_id)].merge(C[["claim_id", "payer_id"]], on="claim_id").merge(D["payer_service_rule"][["payer_id", "service_code", "requires_auth"]], on=["payer_id", "service_code"])
    ap = l.auth_id.map(A.payer_id)
    l["gap"] = l.requires_auth.astype(bool) & (ap.isna() | (ap != l.payer_id)).fillna(True).astype(bool)
    l["unv"] = l.visit_id.map(D["evv_visit"].set_index("visit_id").is_verified).eq(False)
    l["cat"] = code(l.service_code)
    h = l.groupby("claim_id").agg(lines=("line_number", "size"), gap=("gap", "sum"), unv=("unv", "sum"), cat=("cat", "max"), units=("units", "sum"))
    c = c.merge(h, left_on="claim_id", right_index=True)
    known = c.eligibility_id.map(EL.termination_received_ts) <= c.submission_ts
    X = pd.DataFrame({"payer": c.payer_id, "type": code(c.claim_type), "lag": (c.submission_ts - c.service_to).dt.days, "miss": c.missing_field_count, "amt": c.billed_amount.astype(float), "lines": c.lines, "gap": c.gap, "unv": c.unv, "cat": c["cat"], "units": c.units, "age": (c.service_from - c.member_id.map(birth)).dt.days,
                      "dx": code(c.primary_dx), "ncond": c.member_id.map(cond).fillna(0), "ended": known & (c.eligibility_id.map(EL.end_date) < c.service_to)})
    fit("claim denial", X, c.y, c.submission_ts, .72, .95)
    # device failure within 6 weeks
    u = D["device_usage_weekly"].sort_values(["device_id", "week_start"]).copy()
    dv = D["device"].set_index("device_id")
    f = D["device_maintenance"]
    fx = f[f.maintenance_type == "CORRECTIVE"].sort_values("maintenance_date")[["device_id", "maintenance_date"]].assign(device_id=lambda q: q.device_id.astype("int64"))
    u["device_id"] = u.device_id.astype("int64")
    u = u.sort_values("week_start")
    u["now"] = (u.week_start + pd.Timedelta(days=6)).astype("datetime64[us]")
    fx["maintenance_date"] = fx.maintenance_date.astype("datetime64[us]")
    n = pd.merge_asof(u, fx, left_on="now", right_on="maintenance_date", by="device_id", direction="forward", allow_exact_matches=False)
    n["y"] = (n.maintenance_date - n.now).dt.days <= 35
    pm = f.sort_values("maintenance_date")[["device_id", "maintenance_date"]].assign(device_id=lambda q: q.device_id.astype("int64"), maintenance_date=lambda q: q.maintenance_date.astype("datetime64[us]")).rename(columns={"maintenance_date": "last"})
    n = pd.merge_asof(n, pm, left_on="now", right_on="last", by="device_id")
    r = n.sort_values(["device_id", "week_start"]).groupby("device_id").error_count
    n["e3"] = r.transform(lambda s: s.rolling(3, 1).mean())
    X = pd.DataFrame({"model": n.device_id.map(dv.device_model_id), "age": (n.now - n.device_id.map(dv.purchase_date)).dt.days, "err": n.error_count, "e3": n.e3, "bat": n.battery_health_pct, "hrs": n.usage_hours, "since": (n.now - n["last"]).dt.days.fillna(999)})
    cut = n.now <= n.now.max() - pd.Timedelta(days=36)
    fit("device failure in 5 weeks", X[cut], n.y[cut], n.now[cut], .65, .97)
    return out


def demand(D):
    """Does stock demand have a weekly pattern? Correlation of each day's total with the same weekday average."""
    I = D["inventory_daily"]
    s = (I.issued_quantity + I.unmet_quantity).groupby(I.stock_date).sum().astype(float)
    k = int(len(s) * .75)
    prof = s.iloc[:k].groupby(s.index[:k].day_of_week).mean()
    return float(np.corrcoef(s.iloc[k:], prof.loc[s.index[k:].day_of_week])[0, 1])


def one(a):
    root, part, as_of = a
    D = load(root, part)
    bad = structure(D)
    if any("primary key" in b for b in bad): return bad, None, None, None   # the other checks need unique keys
    return bad, rules(D, as_of), realism(D), {t: len(D[t]) for t in TABLES}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/small")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    man = json.loads((Path(a.data) / "manifest.json").read_text())
    cfg = man["config"]
    parts = [None] if cfg["format"] == "csv" else list(range(cfg["markets"]))
    jobs = [(a.data, p, cfg["as_of"]) for p in parts]
    with ProcessPoolExecutor(min(a.workers, len(jobs))) as ex: res = list(ex.map(one, jobs))
    fail = 0
    st = sorted({x for r in res for x in r[0]})
    print(f"STRUCTURE  {len(TABLES)} tables, {sum(bool(c['fk']) for d in TABLES.values() for c in d['cols'])} relationships: {'all valid' if not st else ''}")
    for x in st[:30]: print("  FAIL", x)
    if any(r[1] is None for r in res): sys.exit("RESULT     stopped: fix the keys first, the remaining checks depend on them")
    ru = {k: sum(r[1][k] for r in res) for k in res[0][1]}
    broken = {k: v for k, v in ru.items() if v}
    print(f"RULES      {len(ru) - len(broken)} of {len(ru)} rules hold with zero violations")
    for k, v in broken.items(): print(f"  FAIL {k}: {v}")
    fail += len(st) + len(broken)
    print("REALISM    measured | expected range")
    real = {}
    for k in res[0][2]:
        n, d, lo, hi = sum(r[2][k][0] for r in res), sum(r[2][k][1] for r in res), *res[0][2][k][2:]
        v = n / max(d, 1)
        real[k] = v
        ok = lo <= v <= hi
        fail += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {k:38s} {v:7.3f} | {lo} to {hi}")
    D = load(a.data, parts[0]) if len(parts) == 1 else None
    if D is None:                                                             # pool a few parts for the models
        q = [load(a.data, p) for p in parts[:12]]
        ref = {t for t, d in TABLES.items() if d["domain"] == "reference" or t == "client"}
        D = {t: q[0][t] if t in ref else pd.concat([x[t] for x in q], ignore_index=True) for t in TABLES}
    print("ML SIGNAL  out-of-time AUC | expected range")
    sig = signal(D)
    for k, (v, n, base, lo, hi) in sig.items():
        ok = v is not None and lo <= v <= hi
        few = v is None
        fail += not ok and not few
        print(f"  {'ok  ' if ok else 'few ' if few else 'FAIL'} {k:38s} {'too few cases at this size' if few else f'{v:7.3f}'} | {lo} to {hi}   ({n:,} rows, {base:.1%} positive)")
    dm = demand(D)
    fail += dm < .5
    print(f"  {'ok  ' if dm >= .5 else 'FAIL'} supply demand follows weekday pattern   {dm:7.3f} | 0.5 or more")
    rep = dict(rows=man["total_rows"], structure_errors=st, rules=ru, realism=real, ml_auc={k: v[0] for k, v in sig.items()}, demand_weekday_correlation=dm, passed=not fail)
    (Path(a.data) / "validation_report.json").write_text(json.dumps(rep, indent=1))
    print("RESULT    ", "PASSED" if not fail else f"{fail} PROBLEM(S)")
    sys.exit(bool(fail))


if __name__ == "__main__":
    main()
