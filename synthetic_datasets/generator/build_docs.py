"""Write the data dictionary, relationship diagrams and Redshift tables from schema.py.  python -m generator.build_docs"""
import json
from pathlib import Path
from .landing import SOURCE
from .schema import TABLES

ROOT = Path(__file__).resolve().parents[1]
SQL = {"id": "BIGINT", "int": "INTEGER", "num": "DOUBLE PRECISION", "money": "DECIMAL(12,2)", "str": "VARCHAR(120)", "bool": "BOOLEAN", "date": "DATE", "ts": "TIMESTAMP"}
FACT_DATE = {"claim": "submission_ts", "claim_line": "service_date", "remittance": "payment_date", "appointment": "appointment_ts", "encounter": "start_ts", "home_visit": "scheduled_start_ts", "evv_visit": "service_date",
             "lab_result": "collected_ts", "vital_sign": "measured_ts", "remote_reading": "reading_ts", "inventory_daily": "stock_date", "device_usage_weekly": "week_start", "supply_usage": "usage_date", "eligibility": "start_date", "prior_authorization": "start_date"}


def main():
    rows = json.loads((ROOT / "data/small/manifest.json").read_text())["rows"]
    domains = list(dict.fromkeys(d["domain"] for d in TABLES.values()))
    out = ["# Data dictionary", "", "Generated from `generator/schema.py` by `python -m generator.build_docs`. Do not edit by hand.", "",
           f"{len(TABLES)} tables, {sum(len(d['cols']) for d in TABLES.values())} columns, {sum(bool(c['fk']) for d in TABLES.values() for c in d['cols'])} relationships. Row counts are for the small dataset.", ""]
    for dom in domains:
        ts = {t: d for t, d in TABLES.items() if d["domain"] == dom}
        out += [f"## {dom.replace('_', ' ').capitalize()}", "", "```mermaid", "erDiagram"]
        seen = set()
        for t, d in ts.items():
            for c in d["cols"]:
                if c["fk"] and (c["fk"][0], t, c["name"]) not in seen:
                    seen.add((c["fk"][0], t, c["name"]))
                    out.append(f"    {c['fk'][0]} {'|o' if c['null'] else '||'}--o{{ {t} : {c['name']}")
        if not seen: out += [f"    {t}" for t in ts]
        out += ["```", ""]
        for t, d in ts.items():
            out += [f"### {t}", "", f"{d['desc'].rstrip('.')}. {rows[t]:,} rows. Source in landing: `{SOURCE.get(t, 'reference')}`.", "", "| Column | Type | Empty allowed | Points to | Meaning |", "|---|---|---|---|---|"]
            out += [f"| {'**' + c['name'] + '** (key)' if c['name'] == d['pk'] else c['name']} | {SQL[c['type']].lower()} | {'yes' if c['null'] else ''} | {'.'.join(c['fk']) if c['fk'] else ''} | {c['desc'] or ''} |" for c in d["cols"]]
            out.append("")
    (ROOT / "DATA_DICTIONARY.md").write_text("\n".join(out), encoding="utf-8")
    ddl = ["-- Generated from generator/schema.py by python -m generator.build_docs", "-- Redshift does not enforce keys but trusts them when planning queries, so load only data that passed the checks.", "CREATE SCHEMA IF NOT EXISTS silver;", ""]
    for t, d in TABLES.items():
        names = [c["name"] for c in d["cols"]]
        small = d["domain"] == "reference" or t in ("client", "facility", "provider")
        dist = "DISTSTYLE ALL" if small else "DISTKEY (claim_id)" if t in ("claim", "claim_line", "remittance_line") else "DISTKEY (member_id)" if "member_id" in names else "DISTSTYLE AUTO"
        sort = f"\nSORTKEY ({FACT_DATE[t]})" if t in FACT_DATE else ""
        lines = [f"    {c['name']} {SQL[c['type']]}{'' if c['null'] else ' NOT NULL'}" for c in d["cols"]] + [f"    PRIMARY KEY ({d['pk']})"]
        lines += [f"    FOREIGN KEY ({c['name']}) REFERENCES silver.{c['fk'][0]} ({c['fk'][1]})" for c in d["cols"] if c["fk"] and c["fk"][0] != t]
        ddl += [f"CREATE TABLE IF NOT EXISTS silver.{t} (", ",\n".join(lines), f")\n{dist}{sort};", ""]
    (ROOT / "redshift_silver.sql").write_text("\n".join(ddl), encoding="utf-8")
    made, order = set(), True
    for t, d in TABLES.items():
        order &= all(c["fk"][0] in made | {t} for c in d["cols"] if c["fk"]); made.add(t)
    print(f"DATA_DICTIONARY.md and redshift_silver.sql written; parents created before children: {order}")


if __name__ == "__main__":
    main()
