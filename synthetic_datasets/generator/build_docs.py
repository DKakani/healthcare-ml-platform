"""Write the data dictionary, relationship diagrams and Redshift tables from schema.py.  python -m generator.build_docs"""
import json
from pathlib import Path
from .landing import SOURCE
from .schema import TABLES

ROOT = Path(__file__).resolve().parents[1]
SQL = {"id": "BIGINT", "int": "INTEGER", "num": "DOUBLE PRECISION", "money": "DECIMAL(12,2)", "str": "VARCHAR(120)", "bool": "BOOLEAN", "date": "DATE", "ts": "TIMESTAMP"}
FACT_DATE = {"claim": "submission_ts", "claim_line": "service_date", "remittance": "payment_date", "appointment": "appointment_ts", "encounter": "start_ts", "home_visit": "scheduled_start_ts", "evv_visit": "service_date",
             "lab_result": "collected_ts", "vital_sign": "measured_ts", "remote_reading": "reading_ts", "inventory_daily": "stock_date", "device_usage_weekly": "week_start", "supply_usage": "usage_date", "eligibility": "start_date", "prior_authorization": "start_date"}


def tenant_cols(d):
    """Warehouse columns: every client-owned table also carries client_id, which defaults to the schema's own client."""
    cols = d["cols"]
    if d["domain"] == "reference" or any(c["name"] == "client_id" for c in cols): return cols
    return cols[:1] + [dict(name="client_id", type="id", null=False, fk=("client", "client_id"), desc="")] + cols[1:]


def create(t, shared, client):
    """CREATE TABLE for one table, in the shared schema or in one client's silver schema."""
    d = TABLES[t]
    place = lambda x: f"shared.{x}" if x in shared else f"client_{client}_silver.{x}"
    names = [c["name"] for c in d["cols"]]
    dist = "DISTSTYLE ALL" if t in shared or t in ("client", "facility", "provider") else "DISTKEY (claim_id)" if t in ("claim", "claim_line", "remittance_line") else "DISTKEY (member_id)" if "member_id" in names else "DISTSTYLE AUTO"
    sort = f"\nSORTKEY ({FACT_DATE[t]})" if t in FACT_DATE else ""
    default = lambda c: f" DEFAULT {client}" if c["name"] == "client_id" else ""
    lines = [f"    {c['name']} {SQL[c['type']]}{default(c)}{'' if c['null'] else ' NOT NULL'}" for c in tenant_cols(d)] + [f"    PRIMARY KEY ({d['pk']})"]
    lines += [f"    FOREIGN KEY ({c['name']}) REFERENCES {place(c['fk'][0])} ({c['fk'][1]})" for c in tenant_cols(d) if c["fk"] and c["fk"][0] != t]
    return f"CREATE TABLE IF NOT EXISTS {place(t)} (\n" + ",\n".join(lines) + f"\n)\n{dist}{sort};\n"


def main():
    rows = json.loads((ROOT / "data/small/manifest.json").read_text())["rows"]
    domains = list(dict.fromkeys(d["domain"] for d in TABLES.values()))
    out = ["# Data dictionary", "", "Generated from `generator/schema.py` by `python -m generator.build_docs`. Do not edit by hand.", "",
           f"{len(TABLES)} tables, {sum(len(d['cols']) for d in TABLES.values())} columns, {sum(bool(c['fk']) for d in TABLES.values() for c in d['cols'])} relationships. Row counts are for the small dataset.", "",
           "These are the columns in the files. In Redshift each client has its own schema, and every client-owned table also has `client_id`, filled in by default.", ""]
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
    folder = ROOT / "redshift"
    folder.mkdir(exist_ok=True)
    head = "-- Generated from generator/schema.py by python -m generator.build_docs. Not yet run on Redshift.\n"
    note = "-- Redshift does not enforce keys but trusts them when planning queries, so load only data that passed the checks.\n"
    shared = [t for t, d in TABLES.items() if d["domain"] == "reference"]
    own = [t for t in TABLES if t not in shared]
    ddl = lambda ts, client: "\n".join(create(t, shared, client) for t in ts)
    (folder / "shared.sql").write_text(f"{head}-- Codes, payers and items used by every client. Run this first.\n{note}CREATE SCHEMA IF NOT EXISTS shared;\n\n{ddl(shared, None)}", encoding="utf-8")
    n = rows["client"]
    access = [head + "-- Run once, after the tables exist. Each client role sees only its own schemas and the shared codes."]
    for c in range(1, n + 1):
        s = f"client_{c}"
        (folder / f"{s}.sql").write_text(f"{head}-- Everything owned by client {c}. Run shared.sql first.\n{note}CREATE SCHEMA IF NOT EXISTS {s}_silver;\nCREATE SCHEMA IF NOT EXISTS {s}_gold;\n\n{ddl(own, c)}", encoding="utf-8")
        access += ["", f"CREATE ROLE {s}_read;", f"GRANT USAGE ON SCHEMA shared, {s}_gold TO ROLE {s}_read;", f"GRANT SELECT ON ALL TABLES IN SCHEMA shared, {s}_gold TO ROLE {s}_read;",
                   f"CREATE ROLE {s}_load;", f"GRANT USAGE ON SCHEMA shared TO ROLE {s}_load;", f"GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE {s}_load;",
                   f"GRANT USAGE, CREATE ON SCHEMA {s}_silver, {s}_gold TO ROLE {s}_load;", f"GRANT ALL ON ALL TABLES IN SCHEMA {s}_silver, {s}_gold TO ROLE {s}_load;"]
    access += ["", "-- 'ALL TABLES' covers only tables that exist now. Repeat the gold SELECT grants after adding gold tables.", ""]
    (folder / "access.sql").write_text("\n".join(access), encoding="utf-8")
    made, order = set(), True
    for t, d in TABLES.items():
        order &= all(c["fk"][0] in made | {t} for c in d["cols"] if c["fk"]); made.add(t)
    print(f"DATA_DICTIONARY.md and redshift/ written; parents created before children: {order}")


if __name__ == "__main__":
    main()
