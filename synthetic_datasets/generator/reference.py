"""Shared reference data: payers, codes, prices, items, device models, geography."""
import json
from datetime import date
from pathlib import Path
import numpy as np

CAL = json.loads((Path(__file__).resolve().parents[1] / "seeds/calibration.json").read_text(encoding="utf-8"))
day = lambda s: (date.fromisoformat(s) - date(1970, 1, 1)).days
YEARS = [2024, 2025, 2026]

# name, type, filing days, adjudication days, needs EVV, share of members under 65, share of members 65+
PAYERS = [
    ("Medicare", "MEDICARE_FFS", 365, 16, False, .05, .46),
    ("Silver Harbor Medicare Advantage", "MEDICARE_ADV", 180, 24, False, .01, .24),
    ("Evergreen Senior Health", "MEDICARE_ADV", 180, 27, False, .01, .18),
    ("State Medicaid", "MEDICAID_FFS", 180, 21, True, .14, .05),
    ("Community First Managed Medicaid", "MEDICAID_MCO", 120, 25, True, .21, .04),
    ("Blue Summit Health Plan", "COMMERCIAL", 180, 22, False, .24, .015),
    ("Northfield Mutual", "COMMERCIAL", 90, 29, False, .16, .01),
    ("Lakeshore Employers Trust", "COMMERCIAL", 120, 32, False, .11, .005)]
P_TYPE = np.array([p[1] for p in PAYERS])
P_FILING = np.array([p[2] for p in PAYERS])
P_ADJ = np.array([p[3] for p in PAYERS])
P_EVV = np.array([p[4] for p in PAYERS])
P_MEDICAID = np.array([t.startswith("MEDICAID") for t in P_TYPE])
P_MEDICARE = np.array([t.startswith("MEDICARE") for t in P_TYPE])
# payer index, name, type, coinsurance
PLANS = [(0, "Original Medicare Part B", "FFS", .20), (1, "Harbor Choice", "HMO", .10), (1, "Harbor Flex", "PPO", .15),
         (2, "Evergreen Classic", "HMO", .10), (3, "Medicaid State Plan", "FFS", 0.), (4, "Community Core", "HMO", 0.),
         (5, "Summit PPO 1500", "PPO", .20), (5, "Summit HSA 3000", "HDHP", .30), (6, "Northfield HMO", "HMO", .15),
         (6, "Northfield PPO", "PPO", .20), (7, "Lakeshore Select", "PPO", .20)]
PLAN_COINS = np.array([p[3] for p in PLANS])
PLANS_OF = [[i for i, p in enumerate(PLANS) if p[0] == k] for k in range(len(PAYERS))]

_m = CAL["medicare_prevalence"]
# code, description, category, prevalence child / adult / senior. Senior values scale the measured Medicare claimant
# prevalence down, because people with claims are sicker than all members.
CHRONIC = [
    ("I10", "High blood pressure", "CARDIAC", .01, .25, .60), ("E11.9", "Type 2 diabetes", "METABOLIC", .003, .09, .50 * _m["Diabetes"]),
    ("E78.5", "High cholesterol", "METABOLIC", .005, .18, .50), ("I50.9", "Heart failure", "CARDIAC", 0, .012, .35 * _m["Heartfailure"]),
    ("J44.9", "COPD", "RESPIRATORY", 0, .03, .60 * _m["ObstrPulmonary"]), ("N18.30", "Chronic kidney disease stage 3", "RENAL", 0, .02, .60 * _m["KidneyDisease"]),
    ("I25.10", "Coronary artery disease", "CARDIAC", 0, .03, .35 * _m["IschemicHeart"]), ("F32.A", "Depression", "BEHAVIORAL", .03, .12, .45 * _m["Depression"]),
    ("G30.9", "Alzheimer's disease", "NEURO", 0, 0, .33 * _m["Alzheimer"]), ("M17.9", "Knee osteoarthritis", "MUSCULOSKELETAL", 0, .05, .28),
    ("M81.0", "Osteoporosis", "MUSCULOSKELETAL", 0, .01, .60 * _m["Osteoporasis"]), ("M06.9", "Rheumatoid arthritis", "MUSCULOSKELETAL", .001, .012, .10 * _m["rheumatoidarthritis"]),
    ("C18.9", "Colon cancer", "ONCOLOGY", 0, .003, .20 * _m["Cancer"]), ("I69.354", "Weakness after stroke", "NEURO", 0, .005, .60 * _m["stroke"]),
    ("J45.909", "Asthma", "RESPIRATORY", .09, .08, .06), ("E66.9", "Obesity", "METABOLIC", .15, .33, .28), ("D64.9", "Anemia", "OTHER", .02, .04, .10),
    ("G20.A1", "Parkinson's disease", "NEURO", 0, .001, .02)]
ACUTE = [("Z00.00", "Routine check-up", "PREVENTIVE", 25), ("J06.9", "Common cold", "RESPIRATORY", 14), ("J20.9", "Acute bronchitis", "RESPIRATORY", 8),
         ("M54.50", "Low back pain", "MUSCULOSKELETAL", 12), ("N39.0", "Urinary tract infection", "OTHER", 7), ("R07.9", "Chest pain", "CARDIAC", 7),
         ("R10.9", "Abdominal pain", "OTHER", 8), ("S93.401A", "Ankle sprain", "MUSCULOSKELETAL", 6), ("K21.9", "Acid reflux", "OTHER", 7),
         ("R51.9", "Headache", "NEURO", 6)]
HOSPITAL_DX = [("J18.9", "Pneumonia", "RESPIRATORY", 18), ("A41.9", "Sepsis", "OTHER", 16), ("N17.9", "Acute kidney failure", "RENAL", 8), ("I63.9", "Stroke", "NEURO", 7),
               ("S72.001A", "Hip fracture", "MUSCULOSKELETAL", 8), ("L03.115", "Leg cellulitis", "OTHER", 8)]
OTHER_DX = [("J10.1", "Influenza", "RESPIRATORY"), ("Z23", "Vaccination", "PREVENTIVE")]
DX = [(c, d, g, True) for c, d, g, *_ in CHRONIC] + [(c, d, g, False) for c, d, g, *_ in ACUTE + HOSPITAL_DX] + [(c, d, g, False) for c, d, g in OTHER_DX]
DXI = {d[0]: i for i, d in enumerate(DX)}
DX_CODE = np.array([d[0] for d in DX], dtype=object)
DX_CAT = np.array([d[2] for d in DX])

# code, system, description, category, minutes per unit, price in dollars, payer types that need authorization
_MANAGED = ("MEDICARE_ADV", "MEDICAID_MCO", "COMMERCIAL")
_HOME = ("MEDICARE_ADV", "MEDICAID_FFS", "MEDICAID_MCO", "COMMERCIAL")
SERVICES = [
    ("99212", "CPT", "Office visit, brief", "EM", None, 57, ()), ("99213", "CPT", "Office visit, low complexity", "EM", None, 92, ()),
    ("99214", "CPT", "Office visit, moderate complexity", "EM", None, 130, ()), ("99215", "CPT", "Office visit, high complexity", "EM", None, 183, ()),
    ("99283", "CPT", "Emergency visit, moderate", "EM", None, 210, ()), ("99284", "CPT", "Emergency visit, high", "EM", None, 395, ()),
    ("99285", "CPT", "Emergency visit, critical", "EM", None, 580, ()), ("80053", "CPT", "Metabolic panel", "LAB", None, 14.5, ()),
    ("85025", "CPT", "Complete blood count", "LAB", None, 10.8, ()), ("83036", "CPT", "Hemoglobin A1c", "LAB", None, 13.3, ()),
    ("80061", "CPT", "Lipid panel", "LAB", None, 18.4, ()), ("93000", "CPT", "Electrocardiogram", "PROCEDURE", None, 17.5, ()),
    ("93306", "CPT", "Heart ultrasound", "IMAGING", None, 205, ("MEDICARE_ADV", "COMMERCIAL")), ("71046", "CPT", "Chest X-ray", "IMAGING", None, 33, ()),
    ("72148", "CPT", "Lower spine MRI", "IMAGING", None, 226, _MANAGED), ("70450", "CPT", "Head CT", "IMAGING", None, 118, ()),
    ("0120", "REV", "Hospital room and board, per day", "INPATIENT", None, 2650, _MANAGED),
    ("G0299", "HCPCS", "Home nursing visit (RN)", "HOME_SKILLED", None, 152, _HOME), ("G0151", "HCPCS", "Home physical therapy visit", "HOME_SKILLED", None, 165, _HOME),
    ("G0156", "HCPCS", "Home health aide visit", "HOME_SKILLED", None, 74, _HOME), ("T1019", "HCPCS", "Personal care, per 15 minutes", "HOME_PERSONAL", 15, 6.1, _HOME),
    ("E1390", "HCPCS", "Oxygen concentrator, monthly rental", "DME", None, 98, _HOME), ("K0001", "HCPCS", "Wheelchair, monthly rental", "DME", None, 46, _HOME),
    ("E0260", "HCPCS", "Hospital bed, monthly rental", "DME", None, 112, _HOME), ("99454", "CPT", "Remote monitoring device, monthly", "DME", None, 47, ())]
SI = {s[0]: i for i, s in enumerate(SERVICES)}
S_CODE = np.array([s[0] for s in SERVICES], dtype=object)
S_CAT = np.array([s[3] for s in SERVICES])
S_BASE = np.array([round(s[5] * 100) for s in SERVICES], dtype=np.int64)
AUTH_REQ = np.array([[t in s[6] for s in SERVICES] for t in P_TYPE])
_LEVEL = {"MEDICARE_FFS": 1.0, "MEDICARE_ADV": .97, "MEDICAID_FFS": .74, "MEDICAID_MCO": .78, "COMMERCIAL": 1.32}
_j = np.random.default_rng(7).normal(1, .05, (len(PAYERS), len(SERVICES)))
RATE = np.stack([np.round(np.array([_LEVEL[t] for t in P_TYPE])[:, None] * S_BASE * _j * (1.028 ** y)) for y in range(3)], axis=2).astype(np.int64)

DENIALS = [("16", "Missing or invalid information", "MISSING_INFO", True), ("18", "Exact duplicate claim", "DUPLICATE", False),
           ("27", "Service after coverage ended", "ELIGIBILITY", False), ("29", "Filed after the deadline", "TIMELY_FILING", False),
           ("197", "No prior authorization", "AUTH", False), ("198", "Authorization exceeded", "AUTH", False),
           ("11", "Diagnosis does not match the service", "CODING", True), ("50", "Not medically necessary", "MEDICAL_NECESSITY", False)]
CARC = np.array([d[0] for d in DENIALS], dtype=object)
CI = {c: i for i, c in enumerate(CARC)}

_q = CAL["lab_quantiles"]
# loinc, name, unit, low, high, mean, sd. Means and spreads come from the measured Synthea ranges where those are clinically
# plausible. Creatinine and A1c use standard clinical values, because the Synthea export has implausible ones (A1c 2.5%).
def _cal(k): return _q[k][1], (_q[k][2] - _q[k][0]) / 3.29
LABS = [("2339-0", "Glucose", "mg/dL", 70, 99, 92, 8), ("6299-2", "Urea nitrogen", "mg/dL", 7, 20, *_cal("6299-2")), ("38483-4", "Creatinine", "mg/dL", .6, 1.3, .9, .15),
        ("2947-0", "Sodium", "mmol/L", 135, 145, *_cal("2947-0")), ("6298-4", "Potassium", "mmol/L", 3.5, 5.1, *_cal("6298-4")), ("49765-1", "Calcium", "mg/dL", 8.5, 10.5, *_cal("49765-1")),
        ("4548-4", "Hemoglobin A1c", "%", 4, 5.6, 5.4, .25), ("2093-3", "Total cholesterol", "mg/dL", None, 200, *_cal("2093-3")), ("18262-6", "LDL cholesterol", "mg/dL", None, 130, *_cal("18262-6")),
        ("2085-9", "HDL cholesterol", "mg/dL", 40, None, 55, 12), ("2571-8", "Triglycerides", "mg/dL", None, 150, *_cal("2571-8")),
        ("718-7", "Hemoglobin", "g/dL", 12, 17, 14.1, 1.2), ("6690-2", "White blood cells", "10*3/uL", 4, 11, 7, 1.7), ("777-3", "Platelets", "10*3/uL", 150, 400, 255, 55)]
PANELS = {"80053": [0, 1, 2, 3, 4, 5], "83036": [6], "80061": [7, 8, 9, 10], "85025": [11, 12, 13]}

VENDORS = [("Cedar Medical Supply", "CONSUMABLES", 5, .94), ("Granite Healthcare Products", "WOUND_CARE", 9, .88), ("Bluewater Clinical", "LAB", 7, .91), ("Prairie Protective", "PPE", 12, .82)]
# item, category, unit, cost, vendor index
ITEMS = [("Exam gloves", "PPE", "box", 8.9, 3), ("Face masks", "PPE", "box", 6.5, 3), ("Isolation gowns", "PPE", "each", 1.4, 3), ("Foam wound dressing", "WOUND_CARE", "each", 4.8, 1),
         ("Gauze pads", "WOUND_CARE", "pack", 2.1, 1), ("Saline flush syringe", "CONSUMABLES", "each", .7, 0), ("Alcohol swabs", "CONSUMABLES", "box", 3.2, 0),
         ("Adult briefs", "INCONTINENCE", "pack", 11.5, 0), ("Blood collection tubes", "LAB", "each", .35, 2), ("Syringe with needle", "CONSUMABLES", "each", .28, 0), ("IV start kit", "CONSUMABLES", "each", 3.9, 0)]
# type, maker, model, life years, service days, rental code, weekly hours, base weekly failure rate
MODELS = [("Infusion Pump", "Aldermed", "AP-200", 8, 180, None, 60, .0022), ("Infusion Pump", "Corvex", "CX-Flow", 8, 180, None, 60, .0042), ("Patient Monitor", "Aldermed", "VM-7", 9, 365, None, 110, .0016),
          ("Defibrillator", "Helion", "HD-1", 9, 180, None, 3, .0012), ("Ventilator", "Helion", "AirCore 3", 9, 90, None, 70, .0035), ("X-Ray Machine", "Tessera Imaging", "TX-90", 12, 180, None, 35, .0030),
          ("CT Scanner", "Tessera Imaging", "CT-64", 11, 90, None, 50, .0060), ("Oxygen Concentrator", "Corvex", "OxyHome 5", 6, 180, "E1390", 95, .0040), ("Oxygen Concentrator", "Aldermed", "PureAir", 6, 180, "E1390", 95, .0022),
          ("Wheelchair", "Rowan Mobility", "RM-Std", 6, 365, "K0001", 35, .0012), ("Hospital Bed", "Rowan Mobility", "RM-Bed2", 10, 365, "E0260", 100, .0010), ("Blood Pressure Monitor", "Corvex", "CuffLink", 5, 365, "99454", 2, .0020)]
FAIL_CODES = np.array(["BATTERY", "SENSOR", "MOTOR", "SOFTWARE", "PHYSICAL_DAMAGE"], dtype=object)

# Real places (approximate centre points); street addresses are invented
GEO = {"NC": [("Raleigh", "27601", 35.78, -78.64), ("Durham", "27701", 36.00, -78.90), ("Cary", "27511", 35.76, -78.78)],
       "OH": [("Columbus", "43215", 39.96, -83.00), ("Dublin", "43017", 40.10, -83.11), ("Westerville", "43081", 40.12, -82.92)],
       "PA": [("Pittsburgh", "15222", 40.45, -79.99), ("Bethel Park", "15102", 40.33, -80.04), ("Monroeville", "15146", 40.42, -79.76)],
       "AZ": [("Phoenix", "85004", 33.45, -112.07), ("Mesa", "85201", 33.43, -111.85), ("Tempe", "85281", 33.42, -111.93)],
       "GA": [("Atlanta", "30303", 33.75, -84.39), ("Decatur", "30030", 33.77, -84.30), ("Marietta", "30060", 33.95, -84.54)],
       "MI": [("Grand Rapids", "49503", 42.96, -85.66), ("Wyoming", "49509", 42.91, -85.71), ("Kentwood", "49508", 42.87, -85.62)],
       "TN": [("Nashville", "37203", 36.15, -86.79), ("Franklin", "37064", 35.92, -86.87), ("Brentwood", "37027", 36.00, -86.79)],
       "WA": [("Seattle", "98101", 47.61, -122.33), ("Renton", "98057", 47.48, -122.21), ("Kent", "98032", 47.38, -122.23)]}
STATES = list(GEO)
CLIENT_NAMES = ["Maplewood Care Partners", "Riverbend Health Services", "Summit Ridge Healthcare", "Desert Willow Home Care", "Peachtree Community Health", "Great Lakes Care Network", "Cumberland Health Group", "Cascade Home and Health"]
FIRST_F = "Mary Patricia Jennifer Linda Elizabeth Barbara Susan Jessica Karen Sarah Nancy Lisa Margaret Betty Sandra Ashley Emily Donna Michelle Carol Amanda Melissa Deborah Stephanie Rebecca Laura Sharon Cynthia Maria Rosa Priya Mei Fatima Aaliyah Grace Olivia Sofia Hannah Chloe Ruth".split()
FIRST_M = "James Robert John Michael David William Richard Joseph Thomas Charles Christopher Daniel Matthew Anthony Mark Donald Steven Andrew Paul Joshua Kenneth Kevin Brian Timothy Ronald Jason Jeffrey Ryan Jacob Gary Carlos Luis Jose Raj Wei Omar Malik Ethan Noah Samuel".split()
LAST = "Smith Johnson Williams Brown Jones Garcia Miller Davis Rodriguez Martinez Hernandez Lopez Gonzalez Wilson Anderson Thomas Taylor Moore Jackson Martin Lee Perez Thompson White Harris Sanchez Clark Ramirez Lewis Robinson Walker Young Allen King Wright Scott Torres Nguyen Hill Flores Green Adams Nelson Baker Hall Rivera Campbell Mitchell Carter Roberts Patel Kim Chen Shah Okafor Ali Cohen Murphy Kelly Reed".split()
STREETS = "Oak Maple Cedar Pine Elm Walnut Birch Willow Chestnut Spruce Highland Park Lake Hill Sunset Meadow River Forest Church Mill".split()

HOLIDAYS = np.array([day(d) for d in ("2024-01-01 2024-05-27 2024-07-04 2024-09-02 2024-11-28 2024-12-25 2025-01-01 2025-05-26 2025-07-04 2025-09-01 2025-11-27 2025-12-25 "
                                      "2026-01-01 2026-05-25 2026-07-03 2026-09-07 2026-11-26 2026-12-25 2027-01-01").split()])


def clients(n):
    return [(CLIENT_NAMES[i % 8] + ("" if i < 8 else f" {i // 8 + 1}"), STATES[i % 8]) for i in range(n)]


def tables(n_clients):
    """Reference tables as {table: {column: list}} with money in cents and dates in epoch days."""
    ids = lambda n: np.arange(1, n + 1)
    z = lambda rows, *names: dict(zip(names, map(list, zip(*rows))))
    np_, ns = len(PAYERS), len(SERVICES)
    pi, si = np.repeat(np.arange(np_), ns), np.tile(np.arange(ns), np_)
    fp, fs, fy = [a.ravel() for a in np.meshgrid(np.arange(np_), np.arange(ns), np.arange(3), indexing="ij")]
    return {
        "payer": {"payer_id": ids(np_), **z([p[:5] for p in PAYERS], "payer_name", "payer_type", "timely_filing_days", "avg_adjudication_days", "requires_evv")},
        "plan": {"plan_id": ids(len(PLANS)), "payer_id": [p[0] + 1 for p in PLANS], **z([p[1:] for p in PLANS], "plan_name", "plan_type", "coinsurance_pct")},
        "diagnosis_code": z(DX, "icd10_code", "description", "category", "is_chronic"),
        "service_code": {**z([s[:4] for s in SERVICES], "service_code", "code_system", "description", "category"), "unit_minutes": [s[4] or -1 for s in SERVICES], "base_rate": S_BASE},
        "payer_service_rule": {"rule_id": ids(np_ * ns), "payer_id": pi + 1, "service_code": S_CODE[si], "requires_auth": AUTH_REQ[pi, si]},
        "fee_schedule": {"fee_id": ids(len(fp)), "payer_id": fp + 1, "service_code": S_CODE[fs], "effective_date": [day(f"{YEARS[y]}-01-01") for y in fy],
                         "end_date": [day(f"{YEARS[y]}-12-31") for y in fy], "allowed_rate": RATE[fp, fs, fy]},
        "denial_code": z(DENIALS, "carc_code", "description", "category", "is_correctable"),
        "lab_test": z([l[:5] for l in LABS], "loinc_code", "test_name", "unit", "ref_low", "ref_high"),
        "vendor": {"vendor_id": ids(len(VENDORS)), **z(VENDORS, "vendor_name", "vendor_type", "avg_lead_time_days", "on_time_rate")},
        "item": {"item_id": ids(len(ITEMS)), **z([i[:3] for i in ITEMS], "item_name", "item_category", "unit_of_measure"), "unit_cost": [round(i[3] * 100) for i in ITEMS], "vendor_id": [i[4] + 1 for i in ITEMS]},
        "device_model": {"device_model_id": ids(len(MODELS)), **z([m[:6] for m in MODELS], "device_type", "manufacturer", "model_number", "expected_life_years", "maintenance_interval_days", "service_code")},
        "client": {"client_id": ids(n_clients), **z(clients(n_clients), "client_name", "state")},
    }
