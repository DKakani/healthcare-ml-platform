"""Write ERD.md from the scripts in redshift/, so the diagram always matches the real tables.  python -m generator.build_erd"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Children that appear at most once per parent. The validator checks the last two; the first follows from how appointments work.
ONE_TO_ONE = {("encounter", "appointment_id"), ("evv_visit", "visit_id"), ("remittance_line", "claim_line_id")}
_SUBJECTS = {  # diagram title -> tables shown with every column
    "Reference data": "payer plan payer_service_rule fee_schedule service_code diagnosis_code denial_code lab_test",
    "Organization and staff": "client facility provider worker worker_credential",
    "Members and eligibility": "member eligibility member_condition",
    "Appointments, encounters and labs": "appointment encounter encounter_diagnosis encounter_service vital_sign lab_result",
    "Home care, authorizations and EVV": "care_episode prior_authorization home_visit evv_visit",
    "Claims and payments": "claim claim_line remittance remittance_line patient_statement patient_payment",
    "Devices": "device_model device device_assignment device_usage_weekly device_maintenance remote_reading",
    "Inventory": "vendor item supply_usage purchase_order inventory_daily"}
SUBJECTS = {k: v.split() for k, v in _SUBJECTS.items()}
# The overview shows the main flow only: (child, foreign key)
OVERVIEW = [("facility", "client_id"), ("provider", "facility_id"), ("worker", "facility_id"), ("member", "primary_provider_id"), ("eligibility", "member_id"),
            ("appointment", "member_id"), ("encounter", "appointment_id"), ("encounter", "member_id"), ("encounter_service", "encounter_id"), ("lab_result", "encounter_id"),
            ("care_episode", "member_id"), ("prior_authorization", "episode_id"), ("home_visit", "episode_id"), ("home_visit", "worker_id"), ("home_visit", "auth_id"), ("evv_visit", "visit_id"),
            ("device_assignment", "device_id"), ("device_assignment", "member_id"), ("claim", "member_id"), ("claim", "eligibility_id"), ("claim", "encounter_id"), ("claim", "episode_id"),
            ("claim_line", "claim_id"), ("claim_line", "visit_id"), ("claim_line", "encounter_service_id"), ("claim_line", "assignment_id"), ("claim_line", "auth_id"),
            ("remittance_line", "claim_line_id"), ("remittance_line", "remittance_id"), ("patient_statement", "claim_id"), ("patient_payment", "statement_id")]

# Every client-owned table has client_id; drawing all those lines would hide the rest
CLIENT_LINES = ("facility", "member", "claim", "remittance")


def read_sql(text):
    tables = {}
    for name, body, tail in re.findall(r"CREATE TABLE IF NOT EXISTS \w+\.(\w+) \(\n(.*?)\n\)\n(.*?);", text, re.S):
        t = tables[name] = {"cols": [], "fk": {}, "pk": None}
        for line in body.splitlines():
            line = line.strip().rstrip(",")
            if m := re.match(r"PRIMARY KEY \((\w+)\)", line): t["pk"] = m[1]
            elif m := re.match(r"FOREIGN KEY \((\w+)\) REFERENCES \w+\.(\w+)", line): t["fk"][m[1]] = m[2]
            else:
                col, kind = re.sub(r" DEFAULT \d+| NOT NULL", "", line).split(" ", 1)
                t["cols"].append((col, kind, not line.endswith("NOT NULL")))
        m = re.search(r"DISTKEY \((\w+)\)", tail)
        t["dist"] = m[1] if m else re.search(r"DISTSTYLE (\w+)", tail)[1]
        m = re.search(r"SORTKEY \((\w+)\)", tail)
        t["sort"] = m[1] if m else ""
    # the SQL leaves out the one key that points to its own table
    tables["claim"]["fk"]["original_claim_id"] = "claim"
    return tables


def main():
    T = read_sql("\n".join((ROOT / "redshift" / f).read_text(encoding="utf-8") for f in ("shared.sql", "client_1.sql")))
    assert sorted(t for ts in SUBJECTS.values() for t in ts) == sorted(T), "every table must be in exactly one diagram"
    def link(t, c):
        empty = next(n for col, _, n in T[t]["cols"] if col == c)
        return f"    {T[t]['fk'][c]} {'|o' if empty else '||'}--o{'|' if (t, c) in ONE_TO_ONE else '{'} {t} : {c}"
    out = ["# Redshift ERD", "", "Generated from the scripts in [redshift/](redshift/) by `python -m generator.build_erd`. Do not edit by hand.", "",
           f"One client's view: 11 tables in the `shared` schema and {len(T) - 11} in the client's own `client_<id>_silver` schema. Every client has the same {len(T) - 11} tables, so this diagram applies to all of them. In total: {len(T)} tables and {sum(len(t['fk']) for t in T.values())} relationships. Column meanings are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).", "",
           "**How to read it**", "", "- `||` means exactly one, `|o` none or one, and `o{` none or many. The label on a line is the foreign key column.",
           "- `PK` is a primary key and `FK` a foreign key. `DIST` and `SORT` are the Redshift distribution and sort columns.",
           "- **Clients:** each client's tables are in a separate schema. They also carry `client_id`, so rows stay labelled if the platform team combines clients. Lines to `client` are drawn only for `facility`, `member`, `claim` and `remittance`. Tables under \"Reference data\", plus `device_model`, `vendor` and `item`, are in `shared`.",
           "- Redshift does not enforce these keys, so run `generator.validate` before loading.", "",
           "## Overview", "", "The main flow, from member to payment. The diagrams below show every table and column.", "", "```mermaid", "erDiagram", *(link(*x) for x in OVERVIEW), "```", ""]
    for title, ts in SUBJECTS.items():
        out += [f"## {title}", "", "```mermaid", "erDiagram", *(link(t, c) for t in ts for c in T[t]["fk"] if c != "client_id" or t in CLIENT_LINES)]
        for t in ts:
            out.append(f"    {t} {{")
            for col, kind, empty in T[t]["cols"]:
                key = " PK" if col == T[t]["pk"] else " FK" if col in T[t]["fk"] else ""
                note = " ".join(x for x, y in (("DIST", T[t]["dist"] == col), ("SORT", T[t]["sort"] == col), ("nullable", empty)) if y)
                out.append(f"        {kind.split('(')[0].replace(' ', '_').lower()} {col}{key}" + (f' "{note}"' if note else ""))
            out.append("    }")
        out += ["```", ""]
        other = sorted({p for t in ts for c, p in T[t]["fk"].items() if c != "client_id" or t in CLIENT_LINES} - set(ts))
        if other: out += ["Boxes without columns are detailed in other diagrams: " + ", ".join(f"`{x}`" for x in other) + ".", ""]
    out += ["## Distribution and sort keys", "", "| Table | Distribution | Sort key |", "|---|---|---|"]
    out += [f"| {n} | {t['dist'] if t['dist'] in ('ALL', 'AUTO') else 'KEY (' + t['dist'] + ')'} | {t['sort'] or 'none'} |" for n, t in T.items()]
    out += ["", "- **ALL:** small tables are copied to every node, so joining to them moves no data.",
            "- **KEY (claim_id):** claims, claim lines and payment lines sit together, because they are usually joined.",
            "- **KEY (member_id):** other member-level tables sit together. Joining them to claims moves data between nodes.",
            "- **AUTO:** Redshift chooses.", ""]
    (ROOT / "ERD.md").write_text("\n".join(out), encoding="utf-8")
    print(f"ERD.md written: {len(T)} tables, {sum(len(t['cols']) for t in T.values())} columns, {sum(len(t['fk']) for t in T.values())} relationships")


if __name__ == "__main__":
    main()
