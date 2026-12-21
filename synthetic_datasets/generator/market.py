"""Simulate one market: a hospital, clinics, a home health branch and their patients.

Markets are independent, so any number can run in parallel. Everything that happens has a cause in the
simulation, and nothing dated after the as-of date is visible.

Internal conventions: dates are epoch days, timestamps are epoch seconds, money is cents,
members/providers/etc. are positions 0..n-1 until written, and -1 / NONE mean empty.
"""
import heapq
import numpy as np
import pandas as pd
from .reference import *

NONE = -10**12
START, DAY = day("2024-01-01"), 86400
STRIDE = 10**8                                   # id space per market
sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))
weekday = lambda d: (np.asarray(d) + 3) % 7      # Monday = 0
year_ix = lambda d: np.clip((np.asarray(d, dtype="datetime64[D]").astype("datetime64[Y]").astype(int) + 1970) - 2024, 0, 2)
month = lambda d: np.asarray(d, dtype="datetime64[D]").astype("datetime64[M]").astype(int) % 12 + 1


def take(d, m):
    return {k: v[m] for k, v in d.items()}


def cat(parts):
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


class Market:
    def __init__(self, m, members, cfg):
        self.m, self.n, self.cfg = m, members, cfg
        self.rng = np.random.default_rng([cfg["seed"], m])
        self.end = day(cfg["as_of"])
        self.now = (self.end + 1) * DAY - 1
        self.client = m % cfg["clients"]
        self.base = m * STRIDE
        self.out, self.key = {}, {}

    def ids(self, n): return self.base + np.arange(1, n + 1, dtype=np.int64)
    def ref(self, ix): return np.where(np.asarray(ix) >= 0, self.base + np.asarray(ix) + 1, -1)
    def hit(self, p, n=None): return self.rng.random(n if n is not None else len(p)) < p
    def ints(self, lo, hi, n): return self.rng.integers(lo, hi + 1, n)
    def pick(self, a, n, p=None): return self.rng.choice(np.asarray(a, dtype=object if isinstance(a[0], str) else None), n, p=p)

    def run(self):
        for step in (self.org, self.members, self.stays, self.eligibility, self.encounters, self.clinical, self.episodes, self.visits,
                     self.devices, self.claims, self.statements, self.inventory, self.finish):
            step()
        return self.out, self.key

    # ---------------------------------------------------------------- organization
    def org(self):
        r, n = self.rng, self.n
        name, st = clients(self.cfg["clients"])[self.client]
        self.geo = GEO[st]
        n_clin = 2 if n >= 400 else 1
        kinds = ["HOSPITAL"] + ["CLINIC"] * n_clin + ["HOME_HEALTH"]
        self.f_kind = np.array(kinds)
        self.f_home = len(kinds) - 1
        g = [self.geo[i % 3] for i in range(len(kinds))]
        label = {"HOSPITAL": "Medical Center", "CLINIC": "Clinic", "HOME_HEALTH": "Home Health"}
        tag = f" {self.m // self.cfg['clients'] + 1}" if self.cfg["markets"] > self.cfg["clients"] else ""
        k = len(kinds)
        self.out["facility"] = {"facility_id": self.ids(k), "client_id": np.full(k, self.client + 1),
            "facility_name": np.array([f"{name.split()[0]} {g[i][0]} {label[t]}{tag}" + (f" #{i}" if t == "CLINIC" else "") for i, t in enumerate(kinds)], dtype=object),
            "facility_type": np.array(kinds, dtype=object), "address_line": self.address(k), "city": np.array([x[0] for x in g], dtype=object), "state": np.full(k, st, dtype=object),
            "zip_code": np.array([x[1] for x in g], dtype=object), "latitude": np.array([x[2] for x in g]) + r.normal(0, .01, k), "longitude": np.array([x[3] for x in g]) + r.normal(0, .01, k),
            "bed_count": np.where(self.f_kind == "HOSPITAL", max(60, n // 10), 0)}
        # providers: hospital roles first, then clinic specialties
        specs = ["HOSPITALIST", "HOSPITALIST", "EMERGENCY", "EMERGENCY", "PEDIATRICS", "FAMILY", "INTERNAL", "FAMILY", "INTERNAL", "CARDIOLOGY", "ENDOCRINOLOGY", "ORTHOPEDICS"]
        extra = max(0, n // 110 - len(specs))
        specs += list(self.pick(["FAMILY", "INTERNAL", "PEDIATRICS", "CARDIOLOGY", "ENDOCRINOLOGY", "ORTHOPEDICS", "HOSPITALIST", "EMERGENCY"], extra, [.27, .27, .12, .08, .06, .08, .07, .05])) if extra else []
        self.p_spec = np.array(specs)
        k = self.np = len(specs)
        hosp = np.isin(self.p_spec, ["HOSPITALIST", "EMERGENCY"])
        self.p_fac = np.where(hosp, 0, 1 + np.arange(k) % n_clin)
        self.p_fraud = np.zeros(k, bool)
        clin = np.flatnonzero(~hosp)
        # share of flagged providers follows the measured provider-fraud data
        self.p_fraud[clin[self.hit(CAL["provider_fraud_rate"], len(clin))]] = True
        sex = r.random(k) < .5
        self.out["provider"] = {"provider_id": self.ids(k), "npi": np.array([f"9{self.m:05d}{i:04d}" for i in range(k)], dtype=object), "first_name": np.where(sex, self.pick(FIRST_F, k), self.pick(FIRST_M, k)),
            "last_name": self.pick(LAST, k), "credential": np.where(np.isin(self.p_spec, ["FAMILY", "INTERNAL"]), self.pick(["MD", "DO", "NP", "PA"], k, [.45, .15, .28, .12]), self.pick(["MD", "DO"], k, [.85, .15])),
            "specialty": self.p_spec.astype(object), "facility_id": self.ref(self.p_fac), "hire_date": START - self.ints(30, 6000, k)}
        self.key["fraud_provider"] = {"provider_id": self.ref(np.flatnonzero(self.p_fraud)), "pattern": np.full(self.p_fraud.sum(), "UPCODING_AND_EXTRA_TESTS", dtype=object)}

    def address(self, n):
        return (pd.Series(self.ints(100, 9899, n)).astype(str) + " " + pd.Series(self.pick(STREETS, n)) + " " + pd.Series(self.pick(["St", "Ave", "Dr", "Ln", "Rd"], n))).to_numpy(dtype=object)

    # ---------------------------------------------------------------- members
    def members(self):
        r, n = self.rng, self.n
        band = r.choice(3, n, p=[.16, .46, .38])
        age = np.where(band == 0, r.uniform(0, 18, n), np.where(band == 1, r.uniform(18, 65, n), 65 + np.minimum(r.gamma(2.2, 5.2, n), 34)))
        self.birth = (START - age * 365.25).astype(np.int64)
        self.age = age                                                       # age at the start of the simulation
        self.senior, self.child = age >= 65, age < 18
        self.female = self.hit(np.where(self.senior, .57, .51))
        self.z = r.normal(0, 1, n)                                           # hidden frailty: drives conditions, stays, falls, home care
        self.unreliable = r.normal(0, 1, n)                                  # hidden habit: drives no-shows and missed visits
        cond = []
        for c, _, _, pc, pa, ps in CHRONIC:
            p = np.where(self.child, pc, np.where(self.senior, ps * np.clip(.72 + (age - 65) / 60, .7, 1.3), pa * np.clip(.35 + (age - 18) / 36, .35, 1.6)))
            p = np.clip(p, 1e-9, .95)
            cond.append((p > 1e-8) & self.hit(sig(logit(p) + .65 * self.z - .1)))
        self.has = np.stack(cond, 1)
        self.has[:, 14] &= ~self.has[:, 4]                                   # asthma or COPD, not both
        self.ncond = self.has.sum(1)
        mi, ci = np.nonzero(self.has)
        self.c_off, self.c_dx = np.concatenate([[0], np.cumsum(self.ncond)]), ci
        p_death = 1 - np.exp(-(.0015 + .030 * np.where(self.senior, np.exp((age - 80) / 11), 0)) * np.exp(.5 * self.z) * (self.end - START) / 365)
        self.death = np.where(self.hit(p_death), START + 20 + (r.random(n) * (self.end - START - 20)).astype(np.int64), 10**7)
        g = r.integers(0, 3, n)
        self.lat = np.array([x[2] for x in self.geo])[g] + r.normal(0, .035, n)
        self.lon = np.array([x[3] for x in self.geo])[g] + r.normal(0, .035, n)
        # usual provider by age group
        clin = {s: np.flatnonzero(self.p_spec == s) for s in set(self.p_spec)}
        self.clin = clin
        self.pcp = np.where(self.child, self.pick(clin["PEDIATRICS"], n), np.where(self.senior, self.pick(clin["INTERNAL"], n), self.pick(clin["FAMILY"], n))).astype(np.int64)
        self.diabetic, self.ckd = self.has[:, 1], self.has[:, 5]
        first, last = np.where(self.female, self.pick(FIRST_F, n), self.pick(FIRST_M, n)), self.pick(LAST, n)
        seq = pd.Series(self.ids(n))
        self.m_first, self.m_last = first, last
        self.out["member"] = {"member_id": self.ids(n), "client_id": np.full(n, self.client + 1), "mrn": ("MRN" + seq.astype(str).str.zfill(11)).to_numpy(object), "first_name": first, "last_name": last,
            "birth_date": self.birth, "sex": np.where(self.female, "F", "M").astype(object), "race": self.pick(["White", "Black", "Asian", "Other", "Native American"], n, [.70, .15, .06, .08, .01]),
            "ethnicity": self.pick(["Not Hispanic", "Hispanic"], n, [.83, .17]), "address_line": self.address(n), "city": np.array([x[0] for x in self.geo], dtype=object)[g], "state": np.full(n, self.out["facility"]["state"][0], dtype=object),
            "zip_code": np.array([x[1] for x in self.geo], dtype=object)[g], "latitude": self.lat, "longitude": self.lon, "phone": ("555-01" + pd.Series(self.ints(0, 99, n)).astype(str).str.zfill(2)).to_numpy(object),
            "email": (pd.Series(first).str.lower() + "." + pd.Series(last).str.lower() + seq.astype(str) + "@example.com").to_numpy(object),
            "ssn": ("9" + pd.Series(self.ints(0, 99, n)).astype(str).str.zfill(2) + "-" + pd.Series(self.ints(1, 99, n)).astype(str).str.zfill(2) + "-" + pd.Series(self.ints(1, 9999, n)).astype(str).str.zfill(4)).to_numpy(object),
            "primary_facility_id": self.ref(self.p_fac[self.pcp]), "primary_provider_id": self.ref(self.pcp), "death_date": None, "created_ts": (START - self.ints(1, 900, n)) * DAY + self.ints(8 * 3600, 17 * 3600, n)}
        on = np.maximum(START - (r.exponential(1800, len(mi))).astype(np.int64) - 1, self.birth[mi] + 1)
        self.out["member_condition"] = {"condition_id": self.ids(len(mi)), "member_id": self.ref(mi), "icd10_code": DX_CODE[ci], "onset_date": np.minimum(on, START)}

    # ---------------------------------------------------------------- coverage
    def eligibility(self):
        r, n = self.rng, self.n
        w65, w = np.array([p[6] for p in PAYERS]), np.array([p[5] for p in PAYERS])
        w65, w = w65 / w65.sum(), w / w.sum()
        draw = lambda s: np.where(s, r.choice(8, n, p=w65), r.choice(8, n, p=w))
        pay = draw(self.senior)
        pay = np.where(self.child & P_MEDICARE[pay], 4, pay)
        pay = np.where(~self.senior & self.hit(np.where(self.child, .04, .10), n), -1, pay)
        dual = np.zeros(n, bool)
        rows = []
        add = lambda i, p, s, e, oe, rec, tr, why, order: rows.append(dict(member=i, payer=p, start=s, orig=oe, stop=e, recv=rec, trecv=tr, why=why, order=np.full(len(i), order)))
        for y, yy in enumerate(YEARS):
            a, z = day(f"{yy}-01-01"), day(f"{yy}-12-31")
            old = self.age + y >= 65
            if y:
                turned = old & ~self.senior & ~np.where(pay >= 0, P_MEDICARE[pay], False)
                new = draw(old)
                new = np.where(self.child & P_MEDICARE[new], 4, new)
                move = turned & self.hit(.85, n) | self.hit(np.where(pay < 0, .35, .09), n)
                pay = np.where(move, new, pay)
                pay = np.where(~old & (pay >= 0) & self.hit(.02, n), -1, pay)
            i = np.flatnonzero((pay >= 0) & (self.death > a))
            p, k = pay[i], len(i)
            t = P_TYPE[p]
            churn = np.where(P_MEDICAID[p], .15, np.where(t == "COMMERCIAL", .07, .012))
            term = self.hit(churn)
            stop = np.where(term, a + self.ints(45, 320, k), z)
            retro = self.hit(np.where(P_MEDICAID[p], .45, .22))
            tr = np.where(term, (stop + np.where(retro, self.ints(12, 80, k), -self.ints(1, 20, k))) * DAY + self.ints(6 * 3600, 20 * 3600, k), NONE)
            why = np.where(term, np.where(P_MEDICAID[p], self.pick(["RENEWAL_INCOMPLETE", "INCOME_CHANGE"], k), self.pick(["JOB_CHANGE", "NON_PAYMENT"], k)), None)
            died = self.death[i] <= stop
            stop = np.where(died, self.death[i], stop)
            tr = np.where(died, (stop + self.ints(3, 30, k)) * DAY + 40000, tr)
            why = np.where(died, "DECEASED", why)
            hidden = tr > self.now                                            # the ending has not been reported yet
            stop, tr, why = np.where(hidden, z, stop), np.where(hidden, NONE, tr), np.where(hidden, None, why)
            late = P_MEDICAID[p] & self.hit(.05, k)
            rec = np.where(late, a + self.ints(5, 40, k), a - self.ints(5, 45, k)) * DAY + self.ints(6 * 3600, 20 * 3600, k)
            add(i, p, np.full(k, a), stop, np.full(k, z), rec, tr, why, 0)
            # some people come back later in the year, possibly with another payer
            back = term & ~died & self.hit(.62, k)
            s2 = stop + self.ints(30, 120, k)
            back &= (s2 < z - 20) & (self.death[i] > s2) & (s2 <= self.end)
            j = np.flatnonzero(back)
            p2 = np.where(self.hit(.7, len(j)), p[j], draw(old)[i[j]])
            p2 = np.where(self.child[i[j]] & P_MEDICARE[p2], 4, p2)
            q = np.flatnonzero(self.death[i[j]] > z)                          # keep the simple case: alive all year
            add(i[j][q], p2[q], s2[j][q], np.full(len(q), z), np.full(len(q), z), (s2[j][q] - self.ints(0, 12, len(q))) * DAY + 30000, np.full(len(q), NONE), np.full(len(q), None, dtype=object), 0)
            # low-income Medicare members also have Medicaid as secondary
            if y == 0:
                dual = np.where(pay >= 0, P_MEDICARE[pay], False) & self.hit(np.clip(.17 + .05 * self.z, .02, .5))
            i = np.flatnonzero(dual & (self.death > a) & np.where(pay >= 0, P_MEDICARE[pay], False))
            k = len(i)
            died = self.death[i] <= z
            tr = np.where(died, (self.death[i] + 14) * DAY, NONE)
            died &= tr <= self.now
            add(i, np.full(k, 3), np.full(k, a), np.where(died, self.death[i], z), np.full(k, z), np.full(k, (a - 20) * DAY + 36000), np.where(died, tr, NONE), np.where(died, "DECEASED", None), 1)
        self.dual = dual
        e = cat(rows)
        e = take(e, e["recv"] <= self.now)
        e = take(e, np.lexsort((e["order"], e["start"], e["member"])))
        k = len(e["member"])
        e["plan"] = np.array([PLANS_OF[p][int(u * len(PLANS_OF[p]))] for p, u in zip(e["payer"], r.random(n)[e["member"]])])
        self.e = e
        slot = np.arange(k) - np.searchsorted(e["member"], e["member"])
        self.cov = np.full((n, slot.max() + 1), -1)
        self.cov[e["member"], slot] = np.arange(k)
        pol = pd.Series(e["payer"] + 1).astype(str) + "-" + pd.Series(self.ref(e["member"])).astype(str).str.zfill(11)
        self.out["eligibility"] = {"eligibility_id": self.ids(k), "member_id": self.ref(e["member"]), "payer_id": e["payer"] + 1, "plan_id": e["plan"] + 1, "policy_number": pol.to_numpy(object),
            "coverage_order": np.where(e["order"] == 0, "PRIMARY", "SECONDARY").astype(object), "start_date": e["start"], "original_end_date": e["orig"], "end_date": e["stop"], "termination_reason": e["why"], "received_ts": e["recv"], "termination_received_ts": e["trecv"]}

    def lookup(self, m, d, known=None, medicaid=False):
        """Coverage row for member m on day d, or -1. With `known`, use only what had been received by that time."""
        e, found = self.e, np.full(len(m), -1)
        for s in range(self.cov.shape[1]):
            c = self.cov[m, s]
            stop = e["stop"][c] if known is None else np.where(e["trecv"][c] > known, e["orig"][c], e["stop"][c])
            ok = (c >= 0) & (e["start"][c] <= d) & (d <= stop) & (P_MEDICAID[e["payer"][c]] if medicaid else e["order"][c] == 0)
            if known is not None: ok &= e["recv"][c] <= known
            found = np.where(ok, c, found)
        return found

    # ---------------------------------------------------------------- hospital stays
    def days(self, n, winter=1.0):
        """Random days, busier in winter."""
        d = np.arange(START, self.end + 1)
        w = 1 + .22 * winter * np.cos((d - day("2024-01-20")) / 365.25 * 2 * np.pi)
        return self.rng.choice(d, n, p=w / w.sum())

    def stays(self):
        yrs = (self.end - START) / 365
        rate = .035 * np.exp(.75 * self.z) * np.where(self.senior, 3.6, np.where(self.child, .35, 1)) * (1 + .10 * self.ncond)
        m = np.repeat(np.arange(self.n), self.rng.poisson(rate * yrs))
        d = self.days(len(m))
        los = lambda k: np.clip(self.rng.lognormal(1.25, .62, k), 1, 35).astype(np.int64)
        s = dict(m=m, d=d, los=los(len(m)))
        back = self.hit(np.clip(.13 + .05 * self.z[m], .02, .5))              # readmitted within 30 days
        again = dict(m=m[back], d=(d + s["los"] + self.ints(2, 29, len(m)))[back], los=los(back.sum()))
        s = cat([s, again])
        s = take(s, (s["d"] <= self.end) & (s["d"] + s["los"] < self.death[s["m"]]))
        s = take(s, np.lexsort((s["d"], s["m"])))
        while True:                                                          # no overlapping stays
            bad = np.r_[False, (s["m"][1:] == s["m"][:-1]) & (s["d"][1:] <= (s["d"] + s["los"])[:-1])]
            if not bad.any(): break
            s = take(s, ~bad)
        s["out"] = s["d"] + s["los"]
        last = np.r_[s["m"][1:] != s["m"][:-1], True]
        died = last & (self.death[s["m"]] > self.end) & (s["out"] <= self.end) & self.hit(np.where(self.senior[s["m"]], .035, .008))
        self.expired = died
        self.death[s["m"][died]] = s["out"][died]
        self.s = s
        self.s_key = s["m"] * 10**6 + s["d"]

    def in_hospital(self, m, d):
        i = np.searchsorted(self.s_key, m * 10**6 + d, side="right") - 1
        ok = i >= 0
        i = np.maximum(i, 0)
        return ok & (self.s["m"][i] == m) & (d <= self.s["out"][i]) if len(self.s_key) else np.zeros(len(m), bool)

    def alive(self, m, d): return d < self.death[m]

    # ---------------------------------------------------------------- appointments and encounters
    def encounters(self):
        r, n, yrs = self.rng, self.n, (self.end - START) / 365
        st = self.s
        # clinic bookings, some of them still in the future
        rate = (1.5 + .75 * np.minimum(self.ncond, 7)) * r.gamma(4, .25, n)
        m = np.repeat(np.arange(n), r.poisson(rate * (yrs + .12)))
        d = np.arange(START, self.end + 46)
        d = d[(weekday(d) < 5) & ~np.isin(d, HOLIDAYS)]
        w = np.array([1.15, 1.08, 1, 1, .85])[weekday(d)] * (1 + .10 * np.cos((d - day("2024-01-20")) / 365.25 * 2 * np.pi))
        d = r.choice(d, len(m), p=w / w.sum())
        k = len(m)
        b = r.choice(6, k, p=[.14, .13, .18, .20, .21, .14])
        lead = np.array([0, 1, 4, 8, 15, 31])[b] + (r.random(k) * np.array([1, 3, 4, 7, 16, 45])[b]).astype(int)
        booked = (d - lead) * DAY + np.where(lead == 0, self.ints(6 * 3600, 7 * 3600 + 3000, k), self.ints(8 * 3600, 17 * 3600, k))
        spec = self.hit(.22, k) & ~self.child[m]
        pools = np.concatenate([self.clin[s] for s in ("CARDIOLOGY", "ENDOCRINOLOGY", "ORTHOPEDICS")])
        a = dict(m=m, d=d, lead=lead, b=b, booked=booked, p=np.where(spec, self.pick(pools, k), self.pcp[m]).astype(np.int64))
        a = take(a, (a["booked"] <= self.now) & self.alive(m, d))
        # one patient per provider slot: 20 minute slots from 08:00
        a = take(a, np.lexsort((r.random(len(a["m"])), a["d"], a["p"])))
        code = a["p"] * 10**6 + a["d"]
        slot = np.arange(len(code)) - np.searchsorted(code, code)
        a["slot"] = slot
        a = take(a, slot < 27)
        a["slot"] = (a["d"] * 11 + a["p"] * 5 + a["slot"] * 10) % 27               # spread over the day; 10 and 27 share no factor, so slots stay unique
        # and one booking per patient per day
        _, u = np.unique(a["m"] * 10**6 + a["d"], return_index=True)
        a = take(a, np.sort(u))
        a = take(a, np.lexsort((a["slot"], a["d"])))
        k, m, d = len(a["m"]), a["m"], a["d"]
        ts = d * DAY + 8 * 3600 + a["slot"] * 1200
        tele = self.hit(.16, k)
        remind = (a["lead"] >= 2) & self.hit(.78, k)
        cov = self.lookup(m, d)
        medicaid = (cov >= 0) & P_MEDICAID[self.e["payer"][cov]]
        lead_p, age_p, tot = np.array(CAL["noshow_by_lead_bucket"]), np.array(CAL["noshow_by_age15"]), CAL["noshow_overall"]
        p = sig(logit(lead_p[a["b"]]) + logit(age_p[np.minimum(self.age[m] // 15, 5).astype(int)]) - logit(tot) + .75 * self.unreliable[m] + .35 * medicaid + .45 * (cov < 0) - .55 * remind - .40 * tele - .05)
        future = ts > self.now
        away = self.in_hospital(m, d)
        status = np.where(future, "SCHEDULED", np.where(away | self.hit(.085, k), "CANCELLED", np.where(self.hit(p), "NO_SHOW", "COMPLETED"))).astype(object)
        self.out["appointment"] = {"appointment_id": self.ids(k), "member_id": self.ref(m), "provider_id": self.ref(a["p"]), "facility_id": self.ref(self.p_fac[a["p"]]), "booked_ts": a["booked"], "appointment_ts": ts,
            "visit_type": np.where(tele, "TELEHEALTH", "OFFICE").astype(object), "reminder_sent": remind, "status": status}
        ok = np.flatnonzero(status == "COMPLETED")
        t0 = ts[ok] + self.ints(-2, 14, len(ok)) * 60
        enc = [dict(m=m[ok], p=a["p"][ok], appt=ok, kind=np.where(tele[ok], 1, 0), t0=t0, t1=t0 + self.ints(12, 38, len(ok)) * 60, stay=np.full(len(ok), -1))]
        for kind, base, tilt, role in ((2, .30, .25, "FAMILY"), (3, .20, .6, "EMERGENCY")):
            mm = np.repeat(np.arange(n), r.poisson(base * np.exp(tilt * self.z) * (1.25 if kind == 3 else 1) * yrs))
            dd = self.days(len(mm), 1.4)
            q = self.alive(mm, dd) & ~self.in_hospital(mm, dd)
            mm, dd = mm[q], dd[q]
            t = dd * DAY + (self.ints(9 * 3600, 19 * 3600, len(mm)) if kind == 2 else self.ints(0, DAY - 1, len(mm)))
            dur = self.ints(20, 70, len(mm)) if kind == 2 else np.clip(r.lognormal(5.2, .45, len(mm)), 45, 900).astype(int)
            enc.append(dict(m=mm, p=self.pick(self.clin[role], len(mm)).astype(np.int64), appt=np.full(len(mm), -1), kind=np.full(len(mm), kind), t0=t, t1=t + dur * 60, stay=np.full(len(mm), -1)))
        k = len(st["m"])
        t0 = st["d"] * DAY + self.ints(6 * 3600, 22 * 3600, k)
        t1 = st["out"] * DAY + self.ints(9 * 3600, 17 * 3600, k)
        enc.append(dict(m=st["m"], p=self.pick(self.clin["HOSPITALIST"], k).astype(np.int64), appt=np.full(k, -1), kind=np.full(k, 4), t0=t0, t1=np.where(t1 > self.now, NONE, t1), stay=np.arange(k)))
        x = cat(enc)
        x = take(x, (x["t0"] <= self.now) & ((x["t1"] <= self.now)))
        x = take(x, np.argsort(x["t0"], kind="stable"))
        k, m = len(x["m"]), x["m"]
        x["d"] = x["t0"] // DAY
        # diagnosis: an existing condition or a new complaint
        nc = self.ncond[m]
        rnd = r.integers(0, 10**6, k)
        own = lambda j: self.c_dx[np.minimum(self.c_off[m] + (rnd + j) % np.maximum(nc, 1), max(len(self.c_dx) - 1, 0))]
        aw, hw = np.array([q[3] for q in ACUTE], float), np.array([q[3] for q in HOSPITAL_DX], float)
        ac = r.choice([DXI[q[0]] for q in ACUTE], k, p=aw / aw.sum())
        ac = np.where((ac == DXI["J06.9"]) & np.isin(month(x["d"]), [12, 1, 2]) & self.hit(.4, k), DXI["J10.1"], ac)
        ac = np.where((x["kind"] >= 2) & (ac == DXI["Z00.00"]), DXI["J06.9"], ac)
        hosp = r.choice([DXI[q[0]] for q in HOSPITAL_DX], k, p=hw / hw.sum())
        flare = np.where(self.has[m, 3], 3, np.where(self.has[m, 4], 4, np.where(self.has[m, 1], 1, -1)))
        use_own = (nc > 0) & self.hit(np.array([.62, .66, .12, .22, 0])[x["kind"]])
        x["dx"] = np.where(x["kind"] == 4, np.where((flare >= 0) & self.hit(.45, k), flare, hosp), np.where(use_own, own(0), ac))
        extra = [np.where((nc > j) & (own(j) != x["dx"]), own(j), -1) for j in (1, 2)]
        senior = self.age[m] >= 65
        disp = np.full(k, None, dtype=object)
        inp = x["kind"] == 4
        home = self.hit(np.where(senior, .42, .12))
        disp[inp] = np.where(home, "HOME_HEALTH", np.where(senior & self.hit(.22, k), "SKILLED_NURSING", "HOME"))[inp]
        gone = inp & (x["t1"] != NONE) & np.where(x["stay"] >= 0, self.expired[x["stay"]] if len(self.expired) else False, False)
        disp[gone] = "EXPIRED"
        disp[inp & (x["t1"] == NONE)] = None
        x["disp"] = disp
        self.x = x
        self.out["encounter"] = {"encounter_id": self.ids(k), "member_id": self.ref(m), "provider_id": self.ref(x["p"]), "facility_id": self.ref(self.p_fac[x["p"]]), "appointment_id": self.ref(x["appt"]),
            "encounter_type": np.array(["OFFICE", "TELEHEALTH", "URGENT", "EMERGENCY", "INPATIENT"], dtype=object)[x["kind"]], "start_ts": x["t0"], "end_ts": x["t1"], "primary_dx": DX_CODE[x["dx"]], "discharge_disposition": disp}
        e = np.concatenate([np.arange(k)] + [np.flatnonzero(q >= 0) for q in extra])
        q = np.concatenate([np.ones(k, int)] + [np.full((v >= 0).sum(), j + 2) for j, v in enumerate(extra)])
        c = np.concatenate([x["dx"]] + [v[v >= 0] for v in extra])
        o = np.lexsort((q, e))
        e, c = e[o], c[o]
        self.out["encounter_diagnosis"] = {"encounter_diagnosis_id": self.ids(len(e)), "encounter_id": self.ref(e), "sequence_no": np.arange(len(e)) - np.searchsorted(e, e) + 1, "icd10_code": DX_CODE[c]}

    # ---------------------------------------------------------------- services, vitals, labs
    def clinical(self):
        r, x = self.rng, self.x
        k, m, kind = len(x["m"]), x["m"], x["kind"]
        fraud, group = self.p_fraud[x["p"]], DX_CAT[x["dx"]]
        done = x["t1"] != NONE
        u = r.random(k)
        office = np.where(fraud, np.select([u < .10, u < .35], [1, 2], 3), np.select([u < .06, u < .55, u < .93], [0, 1, 2], 3))
        ed = SI["99283"] + np.select([u < .35, u < .78], [0, 1], 2)
        rows = [(np.flatnonzero(done), np.where(kind == 4, SI["0120"], np.where(kind == 3, ed, office)))]
        test = lambda code, p: rows.append((np.flatnonzero(done & self.hit(np.where(fraud & (kind < 2) & (S_CAT[SI[code]] in ("LAB", "PROCEDURE")), np.maximum(p, .55), p))), np.full(k, SI[code])))
        clinic, sick = kind != 1, kind >= 3
        test("80053", clinic * np.where(sick, .75, .16 + .03 * np.minimum(self.ncond[m], 6)))
        test("85025", clinic * np.where(sick, .70, .15))
        test("83036", clinic * np.where(self.diabetic[m], .42, .05))
        test("80061", clinic * np.where(self.has[m, 2], .30, .07))
        test("93000", clinic * np.where(group == "CARDIAC", .38, np.where(sick, .3, .02)))
        test("93306", clinic * np.where(group == "CARDIAC", .10, 0))
        test("71046", clinic * np.where(group == "RESPIRATORY", .30, np.where(sick, .2, .01)))
        test("72148", (kind == 0) * np.where(x["dx"] == DXI["M54.50"], .22, 0))
        test("70450", clinic * np.where((x["dx"] == DXI["R51.9"]) & sick, .5, np.where(x["dx"] == DXI["I63.9"], .9, 0)))
        e = np.concatenate([q for q, _ in rows])
        s = np.concatenate([v[q] for q, v in rows])
        o = np.lexsort((np.arange(len(e)), e))
        e, s = e[o], s[o]
        units = np.where(S_CAT[s] == "INPATIENT", np.maximum((x["t1"][e] // DAY) - x["d"][e], 1), 1)
        self.svc = dict(e=e, s=s, units=units)
        self.out["encounter_service"] = {"encounter_service_id": self.ids(len(e)), "encounter_id": self.ref(e), "service_code": S_CODE[s], "units": units}
        self.bmi = np.clip(np.where(self.child, 18, 27) + 6.5 * self.has[:, 15] + r.normal(0, 3.2, self.n), 13, 58)
        self.sbp = np.where(self.child, 104, 121) + 13 * self.has[:, 0] + r.normal(0, 7, self.n)
        v = np.flatnonzero(kind != 1)
        q, ill = m[v], kind[v] >= 3
        sbp = np.clip(self.sbp[q] + r.normal(0, 9, len(v)) + 4 * ill, 78, 225).round()
        self.out["vital_sign"] = {"vital_id": self.ids(len(v)), "encounter_id": self.ref(v), "member_id": self.ref(q), "measured_ts": x["t0"][v] + 300, "systolic_bp": sbp, "diastolic_bp": np.clip(sbp * .61 + r.normal(4, 5, len(v)), 40, 130).round(),
            "heart_rate": np.clip(np.where(self.child[q], 92, 76) + 9 * ill + r.normal(0, 10, len(v)), 42, 170).round(), "spo2_pct": np.clip(97.6 - 3.2 * self.has[q, 4] - 1.5 * ill + r.normal(0, 1.1, len(v)), 78, 100).round(),
            "temperature_f": (98.2 + r.normal(0, .5, len(v)) + 1.1 * (np.isin(DX_CODE[x["dx"][v]], ["J10.1", "J18.9", "A41.9", "J06.9"]))).round(1), "bmi": np.clip(self.bmi[q] + r.normal(0, .5, len(v)), 12, 60).round(1)}
        # labs follow the member's conditions, so A1c and glucose agree and stay stable over time
        self.a1c = np.where(self.diabetic, np.clip(7.5 + r.normal(0, 1.2, self.n), 5.7, 13), np.clip(5.35 + .02 * (self.bmi - 27) + r.normal(0, .22, self.n), 4.4, 6.4))
        self.lipid, self.creat = r.normal(0, 1, self.n), np.where(self.ckd, r.uniform(1.4, 2.4, self.n), r.normal(.9, .13, self.n))
        parts = []
        for code, tests in PANELS.items():
            q = e[s == SI[code]]
            parts += [(q, np.full(len(q), t)) for t in tests]
        q, t = np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
        o = np.lexsort((t, q))
        q, t = q[o], t[o]
        mm, sick = m[q], kind[q] >= 3
        mu, sd = np.array([l[5] for l in LABS])[t], np.array([l[6] for l in LABS])[t]
        val = mu + sd * r.normal(0, 1, len(t))
        a = self.a1c[mm] + r.normal(0, .15, len(t))
        val = np.where(t == 6, a, np.where(t == 0, np.clip(28.7 * a - 46.7 + r.normal(0, 14, len(t)), 48, 480), val))
        val = np.where(t == 2, self.creat[mm] * r.normal(1, .06, len(t)) + .25 * sick * r.random(len(t)), np.where(t == 1, val + 11 * self.ckd[mm], val))
        val = np.where(np.isin(t, [7, 8, 10]), mu + sd * (.75 * self.lipid[mm] + .5 * r.normal(0, 1, len(t)) + .7 * self.has[mm, 2]), val)
        val = np.where(t == 11, val - 2.6 * self.has[mm, 16] - .7 * self.female[mm], np.where(t == 12, val + sick * r.gamma(2, 1.7, len(t)), val))
        val = np.maximum(val, np.array([l[5] * .25 for l in LABS])[t]).round(2)
        lo, hi = np.array([l[3] or -1 for l in LABS], float)[t], np.array([l[4] or 1e9 for l in LABS], float)[t]
        ct = x["t0"][q] + 1200
        rt = ct + (np.where(sick, r.uniform(1, 5, len(t)), r.uniform(8, 60, len(t))) * 3600).astype(np.int64)
        seen = rt <= self.now
        self.out["lab_result"] = take({"lab_result_id": self.ids(len(t)), "encounter_id": self.ref(q), "member_id": self.ref(mm), "loinc_code": np.array([l[0] for l in LABS], dtype=object)[t], "collected_ts": ct, "resulted_ts": rt, "result_value": val,
            "unit": np.array([l[2] for l in LABS], dtype=object)[t], "abnormal_flag": np.where(val < lo, "L", np.where(val > hi, "H", "N")).astype(object)}, seen)

    # ---------------------------------------------------------------- home care episodes and authorizations
    def turnaround(self, n):
        d = CAL["auth_turnaround_days"]
        return self.rng.choice([int(k) for k in d], n, p=np.array(list(d.values())) / sum(d.values()))

    def episodes(self):
        r, x, n = self.rng, self.x, self.n
        parts = []
        def add(m, start, dur, disc, freq, dx, src):
            k = len(m)
            parts.append(dict(m=m, a=start, z=start + dur - 1, disc=np.full(k, disc), freq=freq, dx=dx, src=src))
        h = np.flatnonzero((x["disp"] == "HOME_HEALTH"))
        s0 = x["t1"][h] // DAY + self.ints(1, 4, len(h))
        add(x["m"][h], s0, np.full(len(h), 60), 0, self.pick([1, 2, 3], len(h), [.2, .45, .35]).astype(int), x["dx"][h], h)
        q = np.flatnonzero(self.hit(.55, len(h)))
        add(x["m"][h][q], s0[q] + 1, self.pick([30, 45, 60], len(q)).astype(int), 1, self.pick([2, 3], len(q), [.6, .4]).astype(int), x["dx"][h][q], h[q])
        chronic = lambda m: self.c_dx[self.c_off[m] + r.integers(0, 10**6, len(m)) % self.ncond[m]]
        yrs = (self.end - START) / 365
        for disc, rate, durs, freqs in ((0, .05, (60, 120), (1, 2)), (2, .045, (60, 120), (2, 3))):
            m = np.repeat(np.arange(n), r.poisson(rate * yrs * np.exp(.5 * self.z) * self.senior * (self.ncond > 0)))
            add(m, START + (r.random(len(m)) * (self.end - START)).astype(int), self.pick(durs, len(m)).astype(int), disc, self.pick(freqs, len(m)).astype(int), chronic(m) if len(m) else m, np.full(len(m), -1))
        cand = np.flatnonzero((self.ncond > 0) & ~self.child)
        d0 = START + (r.random(len(cand)) * (self.end - START - 60)).astype(int)
        ok = (self.lookup(cand, d0, medicaid=True) >= 0) & self.hit(np.clip(.17 * np.exp(.55 * self.z[cand]) * np.where(self.senior[cand], 1.7, .7), 0, .75))
        m = cand[ok]
        add(m, d0[ok], self.pick([180, 365, 540], len(m), [.4, .4, .2]).astype(int), 3, self.pick([3, 5], len(m), [.5, .5]).astype(int), chronic(m) if len(m) else m, np.full(len(m), -1))
        ep = cat(parts)
        ep = take(ep, (ep["a"] <= self.end) & self.alive(ep["m"], ep["a"]))
        pcs = ep["disc"] == 3
        c = np.where(pcs, self.lookup(ep["m"], ep["a"], medicaid=True), self.lookup(ep["m"], ep["a"]))
        ep = take(ep, c >= 0)
        ep = take(ep, np.lexsort((ep["a"], ep["disc"], ep["m"])))
        while True:                                                          # one episode per discipline at a time
            bad = np.r_[False, (ep["m"][1:] == ep["m"][:-1]) & (ep["disc"][1:] == ep["disc"][:-1]) & (ep["a"][1:] <= ep["z"][:-1])]
            if not bad.any(): break
            ep = take(ep, ~bad)
        ep = take(ep, np.argsort(ep["a"], kind="stable"))
        k = len(ep["m"])
        ep["svc"] = np.array([SI["G0299"], SI["G0151"], SI["G0156"], SI["T1019"]])[ep["disc"]]
        ep["mins"] = np.where(ep["disc"] == 3, self.pick([120, 150, 180, 210], k), np.where(ep["disc"] == 2, self.pick([60, 75], k), self.pick([45, 60], k))).astype(np.int64)
        ep["p"] = self.pcp[ep["m"]]
        self.ep = ep
        self.out["care_episode"] = {"episode_id": self.ids(k), "member_id": self.ref(ep["m"]), "facility_id": np.full(k, self.ref(self.f_home)), "ordering_provider_id": self.ref(ep["p"]), "referral_encounter_id": self.ref(ep["src"]),
            "discipline": np.array(["RN", "PT", "HHA", "PCA"], dtype=object)[ep["disc"]], "service_code": S_CODE[ep["svc"]], "start_date": ep["a"], "end_date": ep["z"], "visits_per_week": ep["freq"], "primary_dx": DX_CODE[ep["dx"]]}
        # authorization periods: 60 days for skilled care, 180 for personal care
        L = np.where(ep["disc"] == 3, 180, 60)
        nper = np.ceil((ep["z"] - ep["a"] + 1) / L).astype(int)
        ep["per0"], ep["L"] = np.r_[0, np.cumsum(nper)[:-1]].astype(np.int64) if k else np.zeros(0, int), L
        e = np.repeat(np.arange(k), nper)
        j = np.arange(len(e)) - ep["per0"][e]
        a = ep["a"][e] + j * L[e]
        z = np.minimum(a + L[e] - 1, ep["z"][e])
        c = np.where(ep["disc"][e] == 3, self.lookup(ep["m"][e], a, medicaid=True), self.lookup(ep["m"][e], a))
        need = (c >= 0) & AUTH_REQ[self.e["payer"][c], ep["svc"][e]]
        late = self.hit(.10, len(e))
        req = np.where(late, a + self.ints(1, 12, len(e)), a - self.ints(6, 18, len(e)))
        fast = (ep["src"][e] >= 0) & (j == 0) & ~late                        # hospital discharges get an expedited answer
        req = np.where(fast, a - 1, req)
        units = np.ceil((z - a + 1) / 7 * ep["freq"][e] * np.where(ep["disc"][e] == 3, ep["mins"][e] / 15, 1)).astype(int)
        short = np.where(self.hit(.20, len(e)), .78, 1.05)
        per = np.arange(len(e))
        P = dict(m=ep["m"][e], pay=self.e["payer"][c], ep=e, svc=ep["svc"][e], req=req, dec=req + np.where(fast, 0, self.turnaround(len(e))), a=np.maximum(a, np.where(late, req, 0)), z=z, units=units, okd=np.ceil(units * short).astype(int), deny=self.hit(.09, len(e)), per=per)
        P = take(P, need)
        # refused requests are appealed and approved later; days before that stay uncovered
        again = take(P, P["deny"])
        again["req"] = again["dec"] + self.ints(2, 8, len(again["m"]))
        again["dec"], again["a"], again["deny"] = again["req"] + self.turnaround(len(again["m"])), np.maximum(again["a"], again["req"]), np.zeros(len(again["m"]), bool)
        again = take(again, again["a"] <= again["z"])
        self.auth_parts = [P, again]
        self.nper = len(e)

    def finish_auths(self, extra):
        """Combine all authorization requests; returns positions of each part in the final table."""
        parts = self.auth_parts + extra
        A = cat(parts)
        part = np.repeat(np.arange(len(parts)), [len(p["m"]) for p in parts])
        seq = np.concatenate([np.arange(len(p["m"])) for p in parts])
        keep = A["req"] <= self.end
        A, part, seq = take(A, keep), part[keep], seq[keep]
        pend = A["dec"] > self.end
        A["status"] = np.where(pend, "PENDING", np.where(A["deny"], "DENIED", "APPROVED")).astype(object)
        self.A = A
        k = len(A["m"])
        why = CAL["auth_denial_reasons"]
        reason = self.pick([w.upper().replace("/", "_").replace(" ", "_") for w in why], k, np.array(list(why.values())) / sum(why.values()))
        rts = A["req"] * DAY + self.ints(8 * 3600, 12 * 3600, k)
        self.out["prior_authorization"] = {"auth_id": self.ids(k), "auth_number": ("PA" + pd.Series(self.ids(k)).astype(str).str.zfill(11)).to_numpy(object), "member_id": self.ref(A["m"]), "payer_id": A["pay"] + 1, "episode_id": self.ref(A["ep"]),
            "service_code": S_CODE[A["svc"]], "requested_ts": rts, "decision_ts": np.where(pend, NONE, A["dec"] * DAY + self.ints(13 * 3600, 17 * 3600, k)), "status": A["status"], "denial_reason": np.where(A["status"] == "DENIED", reason, None),
            "start_date": A["a"], "end_date": np.maximum(A["z"], A["a"]), "requested_units": A["units"], "approved_units": np.where(A["status"] == "APPROVED", A["okd"], 0)}
        pos = [np.full(len(p["m"]), -1) for p in parts]
        for i, p in enumerate(pos): p[seq[part == i]] = np.flatnonzero(part == i)
        return pos

    # ---------------------------------------------------------------- workers, visits, EVV
    def lanes(self, order, start, end):
        """Give each interval the first free lane, so nothing in a lane overlaps."""
        lane, free, busy = np.zeros(len(start), np.int64), [], []
        top = 0
        for i in order:
            while busy and busy[0][0] < start[i]:
                heapq.heappush(free, heapq.heappop(busy)[1])
            if free: ln = heapq.heappop(free)
            else: ln, top = top, top + 1
            lane[i] = ln
            heapq.heappush(busy, (end[i], ln))
        return lane

    def visits(self):
        r, ep = self.rng, self.ep
        k = len(ep["m"])
        # Encounter and equipment authorizations are decided here too, so all share one table
        self.dme_plan()
        enc_auth = self.encounter_auths()
        pos = self.finish_auths([enc_auth, self.dme_auth])
        self.svc["auth"] = np.full(len(self.svc["e"]), -1)
        self.svc["auth"][enc_auth["per"]] = pos[2]
        self.asg["auth"][self.dme_auth["per"]] = pos[3]
        # staff: a lane is one worker's repeating slot (Mon/Wed/Fri or Tue/Thu)
        wk, slot = np.zeros(k, np.int64), np.zeros(k, np.int64)
        base, W = 0, []
        for disc in range(4):
            top = 0
            for tt in ((False, True) if disc < 3 else (False,)):
                q = np.flatnonzero((ep["disc"] == disc) & ((ep["freq"] == 2) == tt)) if disc < 3 else np.flatnonzero(ep["disc"] == 3)
                if not len(q): continue
                ln = self.lanes(np.argsort(ep["a"][q], kind="stable"), ep["a"][q], ep["z"][q])
                per = 4 if disc < 3 else 2
                wk[q], slot[q] = base + ln // per, ln % per
                top = max(top, ln.max() // per + 1)
            W += [disc] * top
            base += top
        W = np.array(W, dtype=int)
        nw = len(W)
        w_sloppy, w_fraud = r.beta(1.2, 10, nw), self.hit(.03, nw)
        # expand episodes to days
        last = np.minimum(np.minimum(ep["z"], self.end + 14), self.death[ep["m"]] - 1)
        nd = np.maximum(last - ep["a"] + 1, 0)
        e = np.repeat(np.arange(k), nd)
        d = ep["a"][e] + np.arange(len(e)) - np.repeat(np.r_[0, np.cumsum(nd)[:-1]] if k else np.zeros(0, int), nd)
        wd, fq = weekday(d), ep["freq"][e]
        on = np.select([fq == 1, fq == 2, fq == 3], [wd == 2, (wd == 1) | (wd == 3), (wd == 0) | (wd == 2) | (wd == 4)], wd < 5) & ~np.isin(d, HOLIDAYS)
        e, d = e[on], d[on]
        o = np.lexsort((e, d))
        e, d = e[o], d[o]
        nv, m, w, disc = len(e), ep["m"][e], wk[e], ep["disc"][e]
        t_slot = np.where(disc == 3, np.array([8, 13, 0, 0])[slot[e]] * 60, np.array([510, 630, 780, 900])[slot[e]])
        room = np.where(disc == 3, 285, 108)
        t0 = d * DAY + (t_slot + 5 * self.ints(0, 2, nv)) * 60
        t1 = t0 + ep["mins"][e] * 60
        away = self.in_hospital(m, d)
        p_miss = sig(-4.1 + .35 * self.unreliable[m] + 3.0 * w_sloppy[w])
        u = r.random(nv)
        status = np.where(d > self.end, "SCHEDULED", np.where(away, "CANCELLED", np.where(u < p_miss, "MISSED", np.where(u > .965, "CANCELLED", "COMPLETED")))).astype(object)
        why = np.where(status == "CANCELLED", np.where(away, "HOSPITALIZED", self.pick(["MEMBER_REQUEST", "MEMBER_NOT_HOME", "WEATHER"], nv, [.6, .3, .1])), np.where(status == "MISSED", "WORKER_NO_SHOW", None))
        # authorization in force that day
        per = ep["per0"][e] + (d - ep["a"][e]) // ep["L"][e]
        auth = np.full(nv, -1)
        for part, p in zip(self.auth_parts, pos[:2]):
            of = np.full(self.nper, -1)
            of[part["per"]] = p
            c = of[per]
            good = (c >= 0) & (self.A["status"][c] == "APPROVED") & (self.A["a"][c] <= d) & (d <= self.A["z"][c])
            auth = np.where(good, c, auth)
        self.v = dict(e=e, d=d, m=m, w=w, auth=auth, status=status, t0=t0)
        self.out["home_visit"] = {"visit_id": self.ids(nv), "episode_id": self.ref(e), "member_id": self.ref(m), "worker_id": self.ref(w), "facility_id": np.full(nv, self.ref(self.f_home)), "service_code": S_CODE[ep["svc"][e]], "auth_id": self.ref(auth),
            "scheduled_start_ts": t0, "scheduled_end_ts": t1, "status": status, "cancel_reason": why}
        # EVV
        q = np.flatnonzero(status == "COMPLETED")
        nq, sl, mins = len(q), w_sloppy[w[q]], ep["mins"][e[q]]
        late = self.hit(.012 + .10 * sl)
        cin = np.clip(r.normal(2, 5, nq), -8, 14) + late * self.ints(16, 32, nq)
        dur = mins * np.clip(r.normal(1, .05, nq), .8, 1.1)
        shortv = self.hit(.008 + .06 * sl)
        dur = np.where(shortv, mins * r.uniform(.35, .65, nq), dur)
        phantom = w_fraud[w[q]] & self.hit(.3, nq)
        cin, dur = np.where(phantom, 0, cin), np.where(phantom, mins, dur)
        lim = t_slot[q] + room[q] - (t0[q] // 60 - d[q] * 1440)               # leave time to reach the next visit
        out = np.minimum(cin + dur, lim)
        c0, c1 = t0[q] + (cin * 60).astype(np.int64), t0[q] + (out * 60).astype(np.int64)
        off = self.hit(.007, nq) & ~phantom
        dist = np.where(phantom, r.uniform(700, 6000, nq), np.where(off, r.uniform(400, 9000, nq), r.gamma(2, 22, nq)))
        ang = r.random(nq) * 2 * np.pi
        lat = self.lat[m[q]] + dist * np.cos(ang) / 111320
        lon = self.lon[m[q]] + dist * np.sin(ang) / (111320 * np.cos(np.radians(self.lat[m[q]])))
        missed = self.hit(.010 + .16 * sl) & ~phantom
        manual = missed | self.hit(.01 + .10 * sl)
        exc = np.where(dist > 300, "LOCATION", np.where(missed, "MISSED_OUT", np.where(shortv & ~phantom, "SHORT_VISIT", np.where(late & ~phantom, "LATE_IN", None))))
        ok = np.where(exc == "LOCATION", self.hit(.55, nq), np.where(exc == "MISSED_OUT", self.hit(.84, nq), True)).astype(bool)
        pcs = disc[q] == 3
        units = np.where(pcs, np.maximum(((c1 - c0) // 60 + 7) // 15, 1), 1)
        self.v.update(q=q, units=units, ok=ok)
        self.out["evv_visit"] = {"evv_id": self.ids(nq), "visit_id": self.ref(q), "worker_id": self.ref(w[q]), "member_id": self.ref(m[q]), "service_code": S_CODE[ep["svc"][e[q]]], "service_date": d[q], "clock_in_ts": c0, "clock_out_ts": c1,
            "clock_in_latitude": lat, "clock_in_longitude": lon, "distance_from_home_m": dist.round(), "capture_method": self.pick(["MOBILE", "TELEPHONY", "FIXED_DEVICE"], nq, [.86, .09, .05]), "is_manual_edit": manual, "exception_code": exc, "is_verified": ok, "billable_units": units}
        self.key["phantom_visit"] = {"evv_id": self.ref(np.flatnonzero(phantom)), "worker_id": self.ref(w[q][phantom])}
        # worker records, consistent with the visits they made
        first, lastd = np.full(nw, START), np.full(nw, self.end)
        if nv:
            np.minimum.at(first := np.full(nw, 10**7), w, d)
            np.maximum.at(lastd := np.zeros(nw, np.int64), w, d)
        gone = (lastd < self.end - 45) & self.hit(.7, nw)
        hire = np.minimum(first - self.ints(7, 1500, nw), START + 400)
        sex = self.hit(.82, nw)
        self.out["worker"] = {"worker_id": self.ids(nw), "facility_id": np.full(nw, self.ref(self.f_home)), "discipline": np.array(["RN", "PT", "HHA", "PCA"], dtype=object)[W], "first_name": np.where(sex, self.pick(FIRST_F, nw), self.pick(FIRST_M, nw)), "last_name": self.pick(LAST, nw),
            "employment_type": self.pick(["FULL_TIME", "PART_TIME", "PER_DIEM"], nw, [.5, .35, .15]), "hourly_rate": (np.array([4200, 4800, 1850, 1600])[W] * r.normal(1, .08, nw)).round(), "hire_date": hire, "termination_date": np.where(gone, lastd + self.ints(1, 40, nw), NONE)}
        names = np.array(["RN_LICENSE", "PT_LICENSE", "HHA_CERTIFICATE", "PCA_CERTIFICATE"], dtype=object)[W]
        i0 = hire - self.ints(0, 300, nw)
        rep = np.maximum((self.end - i0) // 730 + 1, 1)
        q = np.repeat(np.arange(nw), rep)
        j = np.arange(len(q)) - np.repeat(np.r_[0, np.cumsum(rep)[:-1]] if nw else np.zeros(0, int), rep)
        ended = self.out["worker"]["termination_date"][q]
        keep = (ended == NONE) | (i0[q] + j * 730 <= ended)
        q, j = q[keep], j[keep]
        self.out["worker_credential"] = {"credential_id": self.ids(len(q)), "worker_id": self.ref(q), "credential_type": names[q], "issue_date": i0[q] + j * 730, "expiry_date": i0[q] + j * 730 + 729}

    def encounter_auths(self):
        s, x = self.svc, self.x
        m, d = x["m"][s["e"]], x["d"][s["e"]]
        c = self.lookup(m, d)
        need = (c >= 0) & AUTH_REQ[self.e["payer"][c], s["s"]] & self.hit(np.where(S_CAT[s["s"]] == "INPATIENT", .91, .70))
        i = np.flatnonzero(need)
        inp = S_CAT[s["s"][i]] == "INPATIENT"
        ta = np.where(inp, 0, self.turnaround(len(i)))
        req = np.where(inp, d[i] + 1, d[i] - ta - self.ints(1, 10, len(i)))
        return dict(m=m[i], pay=self.e["payer"][c[i]], ep=np.full(len(i), -1), svc=s["s"][i], req=req, dec=req + ta, a=np.where(inp, d[i], req + ta), z=np.where(inp, x["t1"][s["e"][i]] // DAY, d[i] + 45), units=s["units"][i], okd=s["units"][i], deny=self.hit(.012, len(i)), per=i)

    # ---------------------------------------------------------------- devices
    def dme_plan(self):
        r, n, H = self.rng, self.n, self.has
        parts = []
        for svc, who, p in (("E1390", H[:, 4], .30), ("99454", (H[:, 0] | H[:, 3]) & ~self.child, .13), ("K0001", H[:, 13] | H[:, 17] | H[:, 9], .11), ("E0260", self.senior & (self.z > .6), .11)):
            m = np.flatnonzero(who & self.hit(np.clip(p * np.exp(.35 * self.z), 0, .8)))
            a = START + (r.random(len(m)) * (self.end - START - 30)).astype(int)
            ok = (self.lookup(m, a) >= 0) & self.alive(m, a) & ~self.in_hospital(m, a)
            m, a = m[ok], a[ok]
            parts.append(dict(m=m, a=a, z=np.minimum(a + self.ints(60, 420, len(m)), self.death[m] - 1), svc=np.full(len(m), SI[svc])))
        g = cat(parts)
        g = take(g, g["z"] > g["a"])
        g = take(g, np.argsort(g["a"], kind="stable"))
        g["auth"] = np.full(len(g["m"]), -1)
        self.asg = g
        c = self.lookup(g["m"], g["a"])
        i = np.flatnonzero((c >= 0) & AUTH_REQ[self.e["payer"][c], g["svc"]] & self.hit(.80, len(c)))
        ta = self.turnaround(len(i))
        months = (g["z"][i] - g["a"][i]) // 30 + 1
        self.dme_auth = dict(m=g["m"][i], pay=self.e["payer"][c[i]], ep=np.full(len(i), -1), svc=g["svc"][i], req=g["a"][i] - ta - self.ints(0, 5, len(i)), dec=g["a"][i] - 1, a=g["a"][i], z=g["z"][i], units=months, okd=months, deny=np.zeros(len(i), bool), per=i)
        self.dme_auth["dec"] = np.maximum(self.dme_auth["req"], self.dme_auth["dec"])
        # Forgotten authorizations are usually noticed after the first refusals and then start later
        got = np.zeros(len(c), bool)
        got[i] = True
        j = np.flatnonzero((c >= 0) & AUTH_REQ[self.e["payer"][c], g["svc"]] & ~got & self.hit(.8, len(c)))
        a = g["a"][j] + self.ints(45, 120, len(j))
        j, a = j[a < g["z"][j]], a[a < g["z"][j]]
        ta, months = self.turnaround(len(j)), (g["z"][j] - a) // 30 + 1
        fixed = dict(m=g["m"][j], pay=self.e["payer"][c[j]], ep=np.full(len(j), -1), svc=g["svc"][j], req=a - ta, dec=a, a=a, z=g["z"][j], units=months, okd=months, deny=np.zeros(len(j), bool), per=j)
        self.dme_auth = cat([self.dme_auth, fixed])

    def devices(self):
        r, g = self.rng, self.asg
        dev = []                                                             # model, facility, first use
        k = max(8, self.n // 45)
        mod = r.choice(7, k, p=[.24, .14, .26, .12, .12, .08, .04])
        dev.append(dict(model=mod, fac=np.where(mod == 3, r.integers(0, self.f_home, k), 0), buy=START + 200 - (r.random(k) * 2600).astype(int)))
        g["dev"] = np.zeros(len(g["m"]), np.int64)
        base = k
        for i, md in enumerate(MODELS):
            if md[5] is None: continue
            q = np.flatnonzero(g["svc"] == SI[md[5]])
            twin = [j for j, x in enumerate(MODELS) if x[5] == md[5]]
            q = q[np.arange(len(q)) % len(twin) == twin.index(i)]
            if not len(q): continue
            ln = self.lanes(np.arange(len(q)), g["a"][q], g["z"][q] + 7)      # a week for cleaning between members
            g["dev"][q] = base + ln
            nl = ln.max() + 1
            first = np.full(nl, 10**7)
            np.minimum.at(first, ln, g["a"][q])
            dev.append(dict(model=np.full(nl, i), fac=np.full(nl, self.f_home), buy=first - self.ints(10, 1100, nl)))
            base += nl
        D = cat(dev)
        k = len(D["model"])
        M = lambda j: np.array([x[j] for x in MODELS])[D["model"]]
        hospital = D["fac"] != self.f_home
        ret = np.where(hospital & self.hit(.06, k), np.maximum(START, D["buy"]) + 60 + (r.random(k) * 700).astype(int), NONE)
        ret = np.where(ret > self.end, NONE, ret)
        self.out["device"] = {"device_id": self.ids(k), "device_model_id": D["model"] + 1, "facility_id": self.ref(D["fac"]), "serial_number": ("SN" + pd.Series(self.ids(k)).astype(str).str.zfill(11)).to_numpy(object), "purchase_date": D["buy"],
            "status": np.where(ret == NONE, "ACTIVE", "RETIRED").astype(object), "retired_date": ret}
        na = len(g["m"])
        self.out["device_assignment"] = {"assignment_id": self.ids(na), "device_id": self.ref(g["dev"]), "member_id": self.ref(g["m"]), "ordering_provider_id": self.ref(self.pcp[g["m"]]), "start_date": g["a"], "end_date": g["z"]}
        # weekly wear, warning errors and failures
        weeks = np.arange(START, self.end - 5, 7)
        use = np.where(hospital[:, None], 1., 0.) * np.ones((1, len(weeks)))
        a = np.searchsorted(weeks, g["a"], side="left")
        b = np.searchsorted(weeks, g["z"], side="right")
        for dv, s, e in zip(g["dev"], a, b): use[dv, s:e] = 1
        hours = M(6)[:, None] * use * np.clip(r.normal(1, .16, use.shape), .2, 1.45) * np.clip(r.normal(1, .15, (k, 1)), .5, 1.5)
        hours = np.minimum(hours, 168)
        life, pm, lam = M(3) * 365., M(4), M(7)
        since, countdown, health = r.random(k) * pm, np.zeros(k, int), np.clip(100 - (START - D["buy"]) / life * 22, 55, 100)
        due = pm * r.uniform(.9, 1.5, k)
        U, F = [], []
        for t, wk in enumerate(weeks):
            live = (D["buy"] <= wk) & ((ret == NONE) | (ret >= wk + 6))
            age = np.maximum(wk - D["buy"], 0) / life
            start = live & (countdown == 0) & (use[:, t] > 0) & self.hit(np.clip(lam * np.exp(1.5 * (age - .4) + .9 * (since / pm - .6)) * (.4 + .6 * hours[:, t] / M(6)), 0, .3))
            countdown = np.where(start, self.ints(2, 6, k), countdown)       # wear begins weeks before the breakdown
            err = r.poisson(.22 + .25 * age + np.where(countdown > 0, 5.5 / np.maximum(countdown, 1), 0) * (use[:, t] > 0))
            i = np.flatnonzero(live)
            U.append(dict(dev=i, wk=np.full(len(i), wk), hrs=hours[i, t].round(1), err=err[i], bat=(health - 7 * (countdown > 0) + r.normal(0, .8, k)).clip(5, 100).round(1)[i]))
            fail = live & (countdown == 1)
            i = np.flatnonzero(fail)
            F.append(dict(dev=i, d=wk + self.ints(0, 6, len(i)), corr=np.ones(len(i), bool)))
            serv = live & (since > due) & ~fail
            i = np.flatnonzero(serv)
            F.append(dict(dev=i, d=wk + self.ints(0, 4, len(i)), corr=np.zeros(len(i), bool)))
            countdown = np.where(serv & self.hit(.6, k), 0, np.maximum(countdown - 1, 0))   # good servicing often prevents the failure
            since = np.where(serv | fail, 0, since + 7)
            due = np.where(serv, pm * r.uniform(.9, 1.5, k), due)
            health = np.where(fail, np.minimum(health + 15, 100), health - 7 / life * 22)
        U, F = cat(U), cat(F)
        F = take(F, F["d"] <= self.end)
        nu, nf = len(U["dev"]), len(F["dev"])
        self.out["device_usage_weekly"] = {"usage_id": self.ids(nu), "device_id": self.ref(U["dev"]), "week_start": U["wk"], "usage_hours": U["hrs"], "error_count": U["err"], "battery_health_pct": U["bat"]}
        big = np.isin(D["model"][F["dev"]], [5, 6])
        self.out["device_maintenance"] = {"maintenance_id": self.ids(nf), "device_id": self.ref(F["dev"]), "maintenance_date": F["d"], "maintenance_type": np.where(F["corr"], "CORRECTIVE", "PREVENTIVE").astype(object),
            "failure_code": np.where(F["corr"], self.pick(list(FAIL_CODES), nf), None), "cost": (r.lognormal(np.where(F["corr"], 6.0, 4.6) + 1.6 * big, .45) * 100).round(), "downtime_hours": (r.lognormal(np.where(F["corr"], 3.3, 1.1), .5)).round(1)}
        # home blood pressure readings, about four days in five
        q = np.flatnonzero(g["svc"] == SI["99454"])
        nd = np.minimum(g["z"][q], self.end) - g["a"][q]
        i = np.repeat(q, nd)
        d = g["a"][i] + 1 + np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(nd)[:-1]] if len(q) else np.zeros(0, int), nd)
        keep = self.hit(np.clip(.84 - .08 * self.unreliable[g["m"][i]], .3, .97)) & ~self.in_hospital(g["m"][i], d)
        i, d = i[keep], d[keep]
        m, k = g["m"][i], len(i)
        sbp = np.clip(self.sbp[m] + r.normal(0, 8, k), 82, 215).round()
        self.out["remote_reading"] = {"reading_id": self.ids(k), "assignment_id": self.ref(i), "member_id": self.ref(m), "reading_ts": d * DAY + (np.clip(r.normal(8, 1.2, k), 5, 22) * 3600).astype(np.int64), "systolic_bp": sbp,
            "diastolic_bp": np.clip(sbp * .61 + r.normal(4, 4, k), 42, 128).round(), "heart_rate": np.clip(r.normal(75, 8, k), 44, 140).round(), "spo2_pct": np.clip(97.4 - 3 * self.has[m, 4] + r.normal(0, 1, k), 82, 100).round()}

    # ---------------------------------------------------------------- claims, decisions, payments
    def claims(self):
        r, x, s, v, ep, g = self.rng, self.x, self.svc, self.v, self.ep, self.asg
        parts = []
        k = len(s["e"])
        d_end = np.maximum(x["t1"][s["e"]], x["t0"][s["e"]]) // DAY
        parts.append(dict(src=np.zeros(k, int), grp=s["e"], m=x["m"][s["e"]], svc=s["s"], d=x["d"][s["e"]], fin=d_end, units=s["units"], auth=s["auth"], p=x["p"][s["e"]], dx=x["dx"][s["e"]], visit=np.full(k, -1), es=np.arange(k), asg=np.full(k, -1), evv=np.ones(k, bool), hard=np.zeros(k)))
        q, e = v["q"], v["e"][v["q"]]
        d, pcs = v["d"][q], ep["disc"][e] == 3
        eom = (np.asarray(d, "datetime64[D]").astype("datetime64[M]") + 1).astype("datetime64[D]").astype(np.int64) - 1
        fin = np.where(pcs, d + 6 - weekday(d), eom)                          # weekly claims for personal care, monthly for skilled care
        k = len(q)
        parts.append(dict(src=np.ones(k, int), grp=e, m=v["m"][q], svc=ep["svc"][e], d=d, fin=fin, units=v["units"], auth=v["auth"][q], p=ep["p"][e], dx=ep["dx"][e], visit=q, es=np.full(k, -1), asg=np.full(k, -1), evv=v["ok"], hard=np.where(~pcs & (d - ep["a"][e] > 45), .035, 0)))
        nm = np.maximum((np.minimum(g["z"], self.end) - g["a"]) // 30 + 1, 0)
        i = np.repeat(np.arange(len(nm)), nm)
        d = g["a"][i] + 30 * (np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(nm)[:-1]] if len(nm) else np.zeros(0, int), nm))
        k = len(i)
        parts.append(dict(src=np.full(k, 2), grp=i, m=g["m"][i], svc=g["svc"][i], d=d, fin=d, units=np.ones(k, int), auth=np.where((g["auth"][i] >= 0) & (self.A["a"][g["auth"][i]] <= d), g["auth"][i], -1), p=self.pcp[g["m"][i]], dx=np.where(g["svc"][i] == SI["E1390"], DXI["J44.9"], self.c_first(g["m"][i])), visit=np.full(k, -1), es=np.full(k, -1), asg=i, evv=np.ones(k, bool), hard=np.zeros(k)))
        L = cat(parts)
        # when each bill goes out
        gid = pd.factorize(L["src"] * 10**14 + L["grp"] * 10**6 + L["fin"])[0]
        ng = gid.max() + 1
        lag = np.clip(r.lognormal(np.log(4.5 + 1.3 * (self.client % 4)), .75, ng), 1, 90) + np.where(self.hit(.013, ng), r.uniform(80, 330, ng), 0)
        sub = np.zeros(ng, np.int64)
        np.maximum.at(sub, gid, L["fin"])
        sub = (sub + lag.astype(int)) * DAY + self.ints(8 * 3600, 18 * 3600, ng)
        L["sub"] = sub[gid]
        # Billed to the coverage on file; not billed if there is none. The office does not always check again before
        # billing, so the coverage on file can be weeks old. This is the main cause of 'coverage ended' refusals.
        pc = S_CAT[L["svc"]] == "HOME_PERSONAL"
        stale = np.where(self.hit(.55, ng), self.ints(30, 150, ng), 0)[gid] * DAY
        on_file = lambda known: np.where(pc, self.lookup(L["m"], L["d"], known, medicaid=True), self.lookup(L["m"], L["d"], known))
        old, new = on_file(L["sub"] - stale), on_file(L["sub"])
        L["el"] = np.where(old >= 0, old, new)
        self.self_pay = np.unique(L["grp"][(L["src"] == 0) & (L["el"] < 0) & (L["sub"] <= self.now) & (self.lookup(L["m"], L["d"]) < 0)])
        L = take(L, (L["el"] >= 0) & (L["sub"] <= self.now))
        cid = pd.factorize(L["src"] * 10**17 + L["grp"] * 10**9 + (L["fin"] - START) * 10**5 + 0)[0] * 10**8 + L["el"]
        _, first, cid = np.unique(cid, return_index=True, return_inverse=True)
        C = dict(src=L["src"][first], grp=L["grp"][first], m=L["m"][first], el=L["el"][first], p=L["p"][first], dx=L["dx"][first], sub=L["sub"][first])
        nc = len(first)
        C.update(fin=np.zeros(nc, int), orig=np.full(nc, -1), freq=np.ones(nc, int), force=np.full(nc, -1), clean=np.zeros(nc, bool))
        np.maximum.at(C["fin"], cid, L["d"])
        C["miss"] = np.where(self.hit(.015 + .007 * (self.client % 4), nc), self.ints(1, 3, nc), 0)
        C["dx"] = np.where(self.hit(.011, nc), DXI["Z23"], C["dx"])
        L["c"] = cid
        L["bill"] = np.round(S_BASE[L["svc"]] * (1.55 + .22 * (self.client % 4)) / 5).astype(np.int64) * 5 * L["units"]
        # accidental second copies
        du = np.flatnonzero(self.hit(.006, nc))
        L, C = self.copy_claims(L, C, du, C["sub"][du] + self.ints(1, 15, len(du)) * DAY, CI["18"], False, None)
        dec = self.adjudicate(L, C)
        # fixable refusals are corrected and sent again
        bad = np.zeros(len(C["m"]), bool)
        fix = dec["den"] >= 0
        bad[L["c"][fix & np.isin(dec["den"], [CI["16"], CI["11"]])]] = True
        redo = np.flatnonzero(bad & (C["force"] < 0) & self.hit(.68, len(bad)))
        paid_on = np.zeros(len(bad), np.int64)
        np.maximum.at(paid_on, L["c"], dec["pay_day"])
        when = (paid_on[redo] + self.ints(5, 40, len(redo))) * DAY + 36000
        redo, when = redo[when <= self.now], when[when <= self.now]
        n0 = len(L["c"])
        L, C = self.copy_claims(L, C, redo, when, -1, True, fix)
        d2 = self.adjudicate(take(L, np.arange(len(L["c"])) >= n0), C)
        dec = {q: np.concatenate([dec[q], d2[q]]) for q in dec}
        self.write_claims(L, C, dec)

    def c_first(self, m):
        return np.where(self.ncond[m] > 0, self.c_dx[np.minimum(self.c_off[m], len(self.c_dx) - 1)], DXI["Z00.00"])

    def copy_claims(self, L, C, who, when, force, fixed, only):
        """Append copies of claims `who`. `fixed` marks corrected replacements holding only the refused lines."""
        ok = when <= self.now
        who, when = who[ok], when[ok]
        new = np.full(len(C["m"]), -1)
        new[who] = len(C["m"]) + np.arange(len(who))
        c2 = take(C, who)
        c2.update(sub=when, force=np.full(len(who), force), clean=np.full(len(who), fixed))
        if fixed:
            c2.update(orig=who, freq=np.full(len(who), 7), miss=np.zeros(len(who), int))
            c2["dx"] = np.array([L["dx"][0]] * len(who)) if not len(who) else self.true_dx(L, who)
        sel = new[L["c"]] >= 0
        if only is not None: sel &= only
        l2 = take(L, sel)
        l2["c"] = new[l2["c"]]
        return cat([L, l2]), cat([C, c2])

    def true_dx(self, L, who):
        out = np.zeros(max(L["c"].max(), who.max()) + 1, int)
        out[L["c"]] = L["dx"]
        return out[who]

    def adjudicate(self, L, C):
        """Payer decision for each line. Rules run in order; the first that applies wins."""
        r, n, c = self.rng, len(L["c"]), L["c"]
        pay, svc, cat_ = self.e["payer"][L["el"]], L["svc"], S_CAT[L["svc"]]
        got = C["sub"][c] + 6 * 3600
        soft = lambda q: q & ~self.hit(.05, n)                                # payers let about 1 in 20 through
        den = np.full(n, -1)
        rule = lambda code, q: np.where((den < 0) & q, CI[code], den)
        den = np.where(C["force"][c] >= 0, C["force"][c], den)
        gone = L["d"] > self.e["stop"][L["el"]]                               # coverage really ended, even if we did not know
        den = rule("27", gone)
        den = rule("29", got // DAY - C["fin"][c] > P_FILING[pay])
        den = rule("16", soft(C["miss"][c] > 0))
        den = rule("16", soft(P_EVV[pay] & ~L["evv"] & ~C["clean"][c]))
        a = L["auth"]
        good = (a >= 0) & (self.A["pay"][a] == pay) & (self.A["status"][a] == "APPROVED") & (self.A["a"][a] <= L["d"])
        need = AUTH_REQ[pay, svc]
        den = rule("197", soft(need & ~good))
        # units used so far under each authorization
        q = np.flatnonzero(good & need & (C["force"][c] < 0) & ~C["clean"][c])
        q = q[np.lexsort((L["d"][q], a[q]))]
        run = np.cumsum(L["units"][q])
        first = np.searchsorted(a[q], a[q])
        used = run - np.where(first > 0, run[np.maximum(first - 1, 0)], 0)
        over = np.zeros(n, bool)
        over[q] = used > self.A["okd"][a[q]]
        den = rule("198", soft(over))
        den = rule("11", soft((C["dx"][c] == DXI["Z23"]) & np.isin(cat_, ["EM", "IMAGING", "INPATIENT", "PROCEDURE", "HOME_SKILLED", "DME"])))
        strict = np.where(np.isin(P_TYPE[pay], ["COMMERCIAL", "MEDICARE_ADV"]), 1.7, 1.0)
        p50 = strict * (.008 + .045 * (cat_ == "IMAGING") + .03 * (cat_ == "INPATIENT") + .05 * (svc == SI["99215"]) + .02 * (cat_ == "DME") + L["hard"]) * np.where(self.ncond[L["m"]] >= 3, .75, 1.15)
        den = rule("50", self.hit(p50))
        # payment: one decision date per claim, paid on the following Wednesday
        lag = np.clip(r.gamma(9, 1 / 9, len(C["m"])), .4, 2.4) * P_ADJ[self.e["payer"][C["el"]]]
        d = got // DAY + np.maximum(lag[c], 2).astype(int)
        d = d + (2 - weekday(d)) % 7
        return dict(den=den, pay_day=d)

    def write_claims(self, L, C, dec):
        nc, n, c = len(C["m"]), len(L["c"]), L["c"]
        o = np.lexsort((np.arange(n), L["d"], c))
        L, dec, c = take(L, o), take(dec, o), c[o]
        pay = self.e["payer"][C["el"]]
        src, k = C["src"], dec["den"]
        inp = np.zeros(nc, bool)
        inp[c[S_CAT[L["svc"]] == "INPATIENT"]] = True
        fac = np.where(src == 0, self.p_fac[C["p"]], self.f_home)
        lo = np.full(nc, 10**9); np.minimum.at(lo, c, L["d"])
        hi = np.where(inp, 0, C["fin"])
        np.maximum.at(hi, c, np.where(S_CAT[L["svc"]] == "INPATIENT", L["fin"], L["d"]))
        tot = np.bincount(c, L["bill"], nc)
        seen = dec["pay_day"] * DAY + 9 * 3600 <= self.now
        nd, nl = np.bincount(c, seen & (k >= 0), nc), np.bincount(c, minlength=nc)
        dn = np.zeros(nc, bool); dn[c[seen]] = True
        num = ("CLM" + pd.Series(self.ids(nc)).astype(str).str.zfill(11)).to_numpy(object)
        self.out["claim"] = {"claim_id": self.ids(nc), "claim_number": num, "client_id": np.full(nc, self.client + 1), "member_id": self.ref(C["m"]), "payer_id": pay + 1, "eligibility_id": self.ref(C["el"]), "facility_id": self.ref(fac), "provider_id": self.ref(C["p"]),
            "claim_type": np.where(src == 1, "HOME_HEALTH", np.where(src == 2, "DME", np.where(inp, "INSTITUTIONAL", "PROFESSIONAL"))).astype(object), "encounter_id": self.ref(np.where(src == 0, C["grp"], -1)), "episode_id": self.ref(np.where(src == 1, C["grp"], -1)),
            "frequency_code": C["freq"].astype(str).astype(object), "original_claim_id": self.ref(C["orig"]), "service_from": lo, "service_to": hi, "primary_dx": DX_CODE[C["dx"]], "missing_field_count": C["miss"], "billed_amount": tot, "submission_ts": C["sub"], "payer_received_ts": C["sub"] + 6 * 3600,
            "claim_status": np.where(~dn, "PENDING", np.where(nd == 0, "PAID", np.where(nd == nl, "DENIED", "PARTIAL"))).astype(object)}
        self.out["claim_line"] = {"claim_line_id": self.ids(n), "claim_id": self.ref(c), "line_number": np.arange(n) - np.searchsorted(c, c) + 1, "service_code": S_CODE[L["svc"]], "service_date": L["d"], "units": L["units"], "billed_amount": L["bill"], "auth_id": self.ref(L["auth"]),
            "visit_id": self.ref(L["visit"]), "encounter_service_id": self.ref(L["es"]), "assignment_id": self.ref(L["asg"])}
        lp = pay[c]
        allowed = np.minimum(RATE[lp, L["svc"], year_ix(L["d"])] * L["units"], L["bill"])
        coins = PLAN_COINS[self.e["plan"][L["el"]]] * ~np.isin(S_CAT[L["svc"]], ["HOME_SKILLED", "HOME_PERSONAL"])
        ok = k < 0
        allowed = np.where(ok, allowed, 0)
        owed = np.round(allowed * coins).astype(np.int64)
        i = np.flatnonzero(seen)
        bkey, batch = np.unique(lp[i] * 10**6 + dec["pay_day"][i], return_inverse=True)
        paid = allowed - owed
        nb = len(bkey)
        pd_ = bkey % 10**6
        self.out["remittance"] = {"remittance_id": self.ids(nb), "client_id": np.full(nb, self.client + 1), "payer_id": bkey // 10**6 + 1, "payment_date": pd_, "received_ts": pd_ * DAY + 9 * 3600, "trace_number": ("TRN" + pd.Series(self.ids(nb)).astype(str).str.zfill(11)).to_numpy(object), "total_paid": np.bincount(batch, paid[i], nb)}
        self.out["remittance_line"] = {"remittance_line_id": self.ids(len(i)), "remittance_id": self.ref(batch), "claim_id": self.ref(c[i]), "claim_line_id": self.ref(i), "line_status": np.where(ok[i], "PAID", "DENIED").astype(object), "billed_amount": L["bill"][i], "allowed_amount": allowed[i],
            "contractual_adjustment": np.where(ok, L["bill"] - allowed, 0)[i], "patient_responsibility": owed[i], "paid_amount": paid[i], "denied_amount": np.where(ok, 0, L["bill"])[i], "carc_code": np.where(ok[i], None, CARC[np.maximum(k[i], 0)])}
        due = np.bincount(c[i], owed[i], nc)
        due = np.where(self.dual[C["m"]], 0, due)                             # Medicaid covers the patient share for dual members
        day_ = np.zeros(nc, np.int64); np.maximum.at(day_, c[i], dec["pay_day"][i])
        self.due = (due, day_, C["m"])
        self.key["duplicate_claim"] = {"claim_id": self.ref(np.flatnonzero(C["force"] == CI["18"]))}

    def statements(self):
        r, x, s = self.rng, self.x, self.svc
        due, d, m = self.due
        i = np.flatnonzero(due > 0)
        charge = np.bincount(s["e"], S_BASE[s["s"]] * s["units"], len(x["m"]))
        u = self.self_pay.astype(np.int64)
        T = dict(m=np.r_[m[i], x["m"][u]], c=np.r_[i, np.full(len(u), -1)], e=np.r_[np.full(len(i), -1), u], d=np.r_[d[i] + self.ints(4, 18, len(i)), x["d"][u] + self.ints(20, 40, len(u))], amt=np.r_[due[i], np.round(charge[u] * .6)].astype(np.int64))
        T = take(T, (T["d"] <= self.end) & (T["amt"] > 0))
        T = take(T, np.argsort(T["d"], kind="stable"))
        k = len(T["m"])
        self.out["patient_statement"] = {"statement_id": self.ids(k), "member_id": self.ref(T["m"]), "claim_id": self.ref(T["c"]), "encounter_id": self.ref(T["e"]), "statement_date": T["d"], "amount_due": T["amt"]}
        pays = self.hit(sig(1.35 - .45 * self.unreliable[T["m"]] - .33 * np.log(T["amt"] / 3000) - .9 * (T["e"] >= 0)))
        parts = np.where(pays, np.where(T["amt"] > 15000, self.ints(1, 3, k), 1), 0)
        j = np.repeat(np.arange(k), parts)
        q = np.arange(len(j)) - np.searchsorted(j, j)
        amt = T["amt"][j] // parts[j] + (q == 0) * (T["amt"][j] % parts[j])
        pd_ = T["d"][j] + self.ints(3, 32, len(j)) + 30 * q
        ok = pd_ <= self.end
        self.out["patient_payment"] = {"payment_id": self.ids(ok.sum()), "statement_id": self.ref(j[ok]), "payment_date": pd_[ok], "amount": amt[ok], "payment_method": self.pick(["CARD", "ACH", "CHECK", "CASH"], ok.sum(), [.58, .20, .17, .05])}

    # ---------------------------------------------------------------- supplies
    def inventory(self):
        r, x, s, v, ep = self.rng, self.x, self.svc, self.v, self.ep
        U = []
        def use(idx, item, p, mean, fac, d, visit):
            q = idx[self.hit(p, len(idx))]
            U.append(dict(f=fac[q], i=np.full(len(q), item), d=d[q], v=q if visit else np.full(len(q), -1), e=np.full(len(q), -1) if visit else q, n=1 + r.poisson(mean, len(q))))
        kd, fac, idx = x["kind"], self.p_fac[x["p"]], np.arange(len(x["m"]))
        lab = np.zeros(len(idx), bool)
        lab[s["e"][S_CAT[s["s"]] == "LAB"]] = True
        flu = np.isin(DX_CODE[x["dx"]], ["J10.1", "J18.9", "J06.9"])
        for sel, item, p, mean in ((kd != 1, 0, .22, .1), ((kd != 1) & flu, 1, .7, .4), (kd >= 3, 2, .6, 1.5), (lab, 8, 1, 1.4), (kd >= 2, 9, .5, .8), (kd == 4, 10, .95, 1.2), (kd >= 3, 5, .6, 1.5), (kd != 1, 6, .12, 0)):
            use(idx[sel], item, p, mean, fac, x["d"], False)
        q, disc = v["q"], ep["disc"][v["e"][v["q"]]]
        fh = np.full(len(v["d"]), self.f_home)
        wound = np.isin(DX_CODE[ep["dx"][v["e"][q]]], ["L03.115", "S72.001A", "E11.9", "I69.354"])
        for sel, item, p, mean in ((disc >= 0, 0, .10, 0), ((disc == 0) & wound, 3, .85, 1.2), ((disc == 0) & wound, 4, .7, .6), (disc == 0, 5, .35, .6), (disc == 0, 6, .10, 0), (disc >= 2, 7, .16, 0), (disc >= 0, 1, .05, 0)):
            use(q[sel], item, p, mean, fh, v["d"], True)
        U = cat(U)
        U = take(U, np.lexsort((U["i"], U["f"], U["d"])))
        k = len(U["f"])
        self.out["supply_usage"] = {"usage_id": self.ids(k), "facility_id": self.ref(U["f"]), "item_id": U["i"] + 1, "usage_date": U["d"], "visit_id": self.ref(U["v"]), "encounter_id": self.ref(U["e"]), "quantity": U["n"]}
        days = self.end - START + 1
        combo, col = np.unique(U["f"] * 100 + U["i"], return_inverse=True)
        F, I, nk = combo // 100, combo % 100, len(combo)
        dem = np.bincount((U["d"] - START) * nk + col, U["n"], days * nk).reshape(days, nk).astype(np.int64)
        vend = np.array([i[4] for i in ITEMS])[I]
        lead, ontime = np.array([q[2] for q in VENDORS])[vend], np.array([q[3] for q in VENDORS])[vend]
        avg = dem.mean(0) + .02
        stock = np.ceil(avg * 40 + 5).astype(np.int64)
        coming, onorder = np.zeros((days + 200, nk), np.int64), np.zeros(nk, np.int64)
        O, rows = [], []
        shock = (day("2025-06-15") - START, day("2025-09-01") - START)       # Prairie Protective had a supply disruption
        for t in range(days):
            opened, got = stock, coming[t]
            have = opened + got
            issue = np.minimum(have, dem[t])
            stock = have - issue
            onorder = onorder - got
            rows.append((opened, got, issue, stock, dem[t] - issue))
            avg = .97 * avg + .03 * dem[t]
            low = np.flatnonzero(stock + onorder <= np.ceil(avg * (lead + 6) + 2))
            if len(low) and weekday(START + t) < 5:
                qty = (np.ceil((avg[low] * 32 + 5) / 10) * 10).astype(np.int64)
                slow = ~self.hit(ontime[low])
                lt = np.maximum(1, np.round(lead[low] * r.normal(1, .12, len(low)))) + slow * self.ints(3, 16, len(low))
                lt = np.where((vend[low] == 3) & (t >= shock[0]) & (t < shock[1]), lt * 2.6, lt).astype(np.int64)
                recv = np.where(self.hit(.035, len(low)), np.ceil(qty * .7), qty).astype(np.int64)
                coming[t + lt, low] += recv
                onorder[low] += recv
                O.append(dict(k=low, d=np.full(len(low), START + t), exp=START + t + lead[low], got=START + t + lt, q=qty, r=recv))
        O = cat(O)
        k = len(O["k"])
        here = O["got"] <= self.end
        cost = np.array([round(i[3] * 100) for i in ITEMS])[I[O["k"]]]
        self.out["purchase_order"] = {"purchase_order_id": self.ids(k), "facility_id": self.ref(F[O["k"]]), "item_id": I[O["k"]] + 1, "vendor_id": vend[O["k"]] + 1, "order_date": O["d"], "expected_date": O["exp"], "received_date": np.where(here, O["got"], NONE), "ordered_quantity": O["q"],
            "received_quantity": np.where(here, O["r"], 0), "unit_cost": np.round(cost * 1.02 ** ((O["d"] - START) / 365)).astype(np.int64), "status": np.where(~here, "OPEN", np.where(O["r"] < O["q"], "SHORT", "RECEIVED")).astype(object)}
        a = [np.stack([q[j] for q in rows]).ravel() for j in range(5)]
        self.out["inventory_daily"] = {"inventory_id": self.ids(days * nk), "facility_id": self.ref(np.tile(F, days)), "item_id": np.tile(I, days) + 1, "stock_date": np.repeat(np.arange(START, self.end + 1), nk), "opening_quantity": a[0], "received_quantity": a[1], "issued_quantity": a[2], "closing_quantity": a[3], "unmet_quantity": a[4]}

    def finish(self):
        self.out["member"]["death_date"] = np.where(self.death <= self.end, self.death, NONE)
