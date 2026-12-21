"""Measure the Kaggle sources and write seeds/calibration.json (aggregate statistics only).

Run: python -m generator.build_seeds   (missing sources are downloaded first)
"""
import collections as C, csv, io, json, urllib.request, zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"
API = "https://www.kaggle.com/api/v1/datasets/download/"
SOURCES = {
    "synthea.zip": "faizan729/syntheticmass-synthea-synthetic-ehr-dataset",
    "denialiq.zip": "nudratabbas/denialiq-120k-medical-claims-x12-denial-codes",
    "prior_auth.zip": "richardoneil67/synthetic-prior-authorization-dataset",
    "noshow.zip": "joniarroba/noshowappointments",
    "provider_fraud.zip": "rohitrox/healthcare-provider-fraud-detection-analysis",
    "device_failure.zip": "antoinepierreno/medical-device-failure-dataset-anonymized",
    "messy_labs.zip": "nudratabbas/multi-hospital-lab-results-messy-data",
    "ehp_equipment.csv": "moid1234/health-care-data-set-20-tables/STG_EHP_DATASET%2FSTG_EHP__EQPM.csv",
}


def rows(name, member):
    z = zipfile.ZipFile(SRC / name)
    f = next(x for x in z.namelist() if x.split("/")[-1].startswith(member))
    return csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8-sig", errors="replace"))


def rate(pairs):
    d = C.defaultdict(lambda: [0, 0])
    for k, y in pairs:
        d[k][0] += 1
        d[k][1] += y
    return {str(k): round(v[1] / v[0], 4) for k, v in sorted(d.items())}


def main():
    SRC.mkdir(exist_ok=True)
    for f, ref in SOURCES.items():
        if not (SRC / f).exists():
            print("downloading", ref)
            urllib.request.urlretrieve(API + ref, SRC / f)
    out = {"_note": "Aggregate statistics measured from the listed sources. No source rows are copied.", "_sources": SOURCES}

    # Real no-show behaviour (Brazil, 2016): rate by booking lead time and by age
    ns = list(rows("noshow.zip", "KaggleV2"))
    lead = lambda r: (date.fromisoformat(r["AppointmentDay"][:10]) - date.fromisoformat(r["ScheduledDay"][:10])).days
    edges = [0, 3, 7, 14, 30]
    bucket = lambda d: sum(d > e for e in edges)
    y = lambda r: r["No-show"] == "Yes"
    out["noshow_lead_edges_days"] = edges
    out["noshow_by_lead_bucket"] = list(rate((bucket(lead(r)), y(r)) for r in ns).values())
    out["noshow_by_age15"] = list(rate((min(max(int(r["Age"]), 0) // 15, 5), y(r)) for r in ns).values())
    out["noshow_overall"] = round(sum(map(y, ns)) / len(ns), 4)

    # Chronic disease prevalence among Medicare claimants
    b = list(rows("provider_fraud.zip", "Train_Beneficiarydata"))
    out["medicare_prevalence"] = {k[12:]: round(sum(r[k] == "1" for r in b) / len(b), 4) for k in b[0] if k.startswith("ChronicCond_")}
    fr = list(rows("provider_fraud.zip", "Train-"))
    out["provider_fraud_rate"] = round(sum(r["PotentialFraud"] == "Yes" for r in fr) / len(fr), 4)

    # Lab ranges (5th, 50th, 95th percentile)
    v = C.defaultdict(list)
    for r in rows("synthea.zip", "observations.csv"):
        if r["CATEGORY"] == "laboratory":
            try: v[r["CODE"]].append(float(r["VALUE"]))
            except ValueError: pass
    out["lab_quantiles"] = {k: [sorted(x)[int(len(x) * q)] for q in (.05, .5, .95)] for k, x in v.items() if len(x) >= 1000}

    # Authorization turnaround and decision mix
    pa = list(rows("prior_auth.zip", "prior_auth"))
    t = C.Counter(int(r["Turn_Around"]) for r in pa)
    out["auth_turnaround_days"] = {str(k): round(n / len(pa), 4) for k, n in sorted(t.items())}
    dr = C.Counter(r["Denial_Reason"] for r in pa if r["PA_Status"] == "Denied")
    out["auth_denial_reasons"] = {k: round(n / sum(dr.values()), 4) for k, n in dr.most_common()}

    # Denial mix and filing limits
    dl = C.Counter(r["denial_category"] for r in rows("denialiq.zip", "denial_labels"))
    out["denial_category_mix"] = {k: round(n / sum(dl.values()), 4) for k, n in dl.most_common()}
    pr = list(rows("denialiq.zip", "payer_rules"))
    out["auth_required_share_by_code"] = rate((r["cpt_code"], r["requires_prior_auth"] == "True") for r in pr)
    out["payment_turnaround_days_mean"] = round(sum(int(r["avg_payment_turnaround_days"]) for r in pr) / len(pr), 1)

    out["device_types"] = sorted({r["Device_Type"] for r in rows("device_failure.zip", "Medical_Device")})
    lab_names = C.defaultdict(set)
    for r in rows("messy_labs.zip", "multi_hospital"): lab_names[r["hospital"]].add(r["test_name"])
    out["messy_lab_names"] = {k: sorted(x) for k, x in sorted(lab_names.items())}
    with open(SRC / "ehp_equipment.csv", encoding="utf-8") as f:
        out["equipment_names"] = sorted({r["EQP_NAME"] for r in csv.DictReader(f)})
    (ROOT / "seeds").mkdir(exist_ok=True)
    (ROOT / "seeds/calibration.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote seeds/calibration.json")


if __name__ == "__main__":
    main()
