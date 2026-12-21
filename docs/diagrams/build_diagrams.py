"""Draw the architecture pictures.  From the project folder:
synthetic_datasets\\.venv\\Scripts\\python docs\\diagrams\\build_diagrams.py

platform_overview.png  front page picture
platform_detail.png    every tenant, role and decision
Tenant facts come from the generator's settings and data/small, so rebuild after changing them.
"""
import html, re, subprocess, sys, tempfile
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
SYN = HERE.parents[1] / "synthetic_datasets"
sys.path.insert(0, str(SYN))
from generator.landing import FORMATS, NEW_NAME  # noqa: E402
from generator.schema import TABLES  # noqa: E402

BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
CSS = """
*{box-sizing:border-box;margin:0} body{font-family:'Segoe UI',Arial,sans-serif;color:#1c2733;background:#fff;padding:44px 48px}
h1{font-size:36px;font-weight:650} .sub{font-size:20px;color:#4a5866;margin:6px 0 24px} h2{font-size:25px;font-weight:650;margin:40px 0 6px} .say{font-size:17px;color:#4a5866;margin-bottom:12px}
.flow{position:relative} .flow svg{position:absolute;left:0;top:0} .b,.g{position:absolute;border-radius:8px}
.b{background:#fff;border:1.6px solid #7d8b99;padding:11px 13px;font-size:15.5px;line-height:1.35;color:#3b4855} .b b{display:block;font-size:18px;color:#14202b;margin-bottom:3px}
.g{padding:9px 16px;font-size:17px;font-weight:650} .lab{position:absolute;font-size:14.5px;line-height:1.25;color:#33414e;text-align:center}
.s3{border-color:#3f8624} .rs{border-color:#6b4fbb} .ai{border-color:#0b7a75} .ok{border-color:#c2570c;background:#fff6ee} .sh{border-color:#56687a}
table{border-collapse:collapse;width:100%;font-size:16.5px;line-height:1.38} th,td{border:1px solid #c9d1d9;padding:8px 11px;text-align:left;vertical-align:top} th{background:#e9eef3;font-weight:650} td:first-child{font-weight:600}
.even table{table-layout:fixed;font-size:15.5px} .even th:first-child{width:130px} .even td{overflow-wrap:anywhere}
code{font-family:Consolas,monospace;font-size:.94em} .two{display:grid;grid-template-columns:1fr 1fr;gap:0 44px} .y{color:#1d6b2a;font-weight:600} .n{color:#8a3b12;font-weight:600}
"""
esc = html.escape


def flow(detail):
    b, svg = [], []
    def box(x, y, w, h, cls, title, short, more=""):
        b.append(f'<div class="b {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><b>{title}</b>{more if detail and more else short}</div>')
    def group(x, y, w, h, fill, line, text):
        b.append(f'<div class="g" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};border:1.6px solid {line}">{text}</div>')
    def line(pts, label="", at=None, w=120, dash=False):
        svg.append(f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="#3b4855" stroke-width="2.2" marker-end="url(#a)"{" stroke-dasharray=\"7 5\"" if dash else ""}/>')
        if label: lab.append(f'<div class="lab" style="left:{at[0]}px;top:{at[1]}px;width:{w}px">{label}</div>')
    lab = []
    for o in (16, 8): group(270 + o, 20 + o, 1175, 645, "#f4f7fa", "#b4c0cb", "")
    group(270, 20, 1175, 645, "#f4f7fa", "#8495a5", "Separate for each client (6 clients): own encryption key, IAM role and access grants")
    group(295, 65, 600, 585, "#edf6e8", "#8fbf79", "S3 bucket")
    group(1175, 65, 250, 440, "#f1edfb", "#a797da", "Redshift schemas")
    group(270, 705, 1510, 150, "#eef1f4", "#8495a5", "Shared by all clients")
    box(0, 105, 210, 150, "", "Live events", "Visit clock-ins and home readings", "EVV clock in and out, home blood pressure. JSON lines with late, lost and repeated events")
    box(0, 335, 210, 150, "", "Batch files", "Claims, visits, eligibility, labs and more", "32 tables: one history file each, then 14 daily loads. Each client has its own format")
    box(665, 105, 210, 150, "s3", "Bronze", "Iceberg tables, same columns as the source", "Iceberg, loaded with MERGE. Adds client_id, source file, load ID, load time and row hash")
    box(315, 335, 210, 150, "s3", "Landing", "Original files, never edited", "Original files, never edited. Path: source, table, load_date. Used to replay loads")
    box(315, 545, 210, 90, "s3", "Quarantine", "Bad files, with a reason", "Bad files and rows, held with a reason")
    box(935, 335, 200, 150, "", "Glue catalog", "One database per client, queried in Athena", "<code>client_N_bronze</code>, one Athena workgroup, results kept in the client's bucket")
    box(1195, 105, 210, 150, "rs", "Silver", "Clean, linked tables", "<code>client_N_silver</code><br>32 clean, typed tables. Bad links and units fixed")
    box(1195, 335, 210, 150, "rs", "Gold", "Reports and model features", "<code>client_N_gold</code><br>Star schema, reports, point-in-time features. No PHI")
    box(1560, 105, 220, 150, "ai", "Models", "Claim denial, no-show, device failure", "Claim denial, no-show, device failure. Split by date; only facts known at the time")
    box(1560, 335, 220, 150, "ai", "Agents", "Bedrock AgentCore, read-only, one client at a time", "Bedrock AgentCore with Lambda tools. Read-only, no PHI, one client per session")
    box(1560, 545, 220, 90, "ok", "Human approval", "Nothing changes without it", "Step Functions waits for a yes or no")
    box(295, 748, 270, 90, "sh", "Pipeline code", "Same Glue scripts for every client", "Same Glue scripts, one job per client, run by Glue Workflows")
    box(625, 748, 270, 90, "sh", "Infrastructure", "CDK builds one stack per client", "CDK (Python) loops over the registry: one stack per client")
    box(1155, 748, 290, 90, "sh", "Shared schema", "Payers, codes, prices and items", "11 tables: payers, codes, prices, items")
    box(1560, 748, 200, 90, "sh", "Client registry", "Format, names, status", "Format, bucket, schema, role, version")
    line([(210, 180), (661, 180)], "Kinesis, then Glue streaming", (320, 140), 320)
    line([(210, 410), (311, 410)])
    line([(525, 410), (770, 410), (770, 259)], "Lambda checks,<br>Glue loads", (585, 420), 170)
    line([(420, 485), (420, 541)], "fails check", (430, 503), 100)
    line([(875, 165), (1191, 165)], "Glue cleans", (950, 140), 170)
    line([(875, 225), (1035, 225), (1035, 331)], "read by Athena", (1040, 255), 115, True)
    line([(1300, 255), (1300, 331)], "SQL builds", (1308, 283), 90)
    line([(1405, 380), (1500, 380), (1500, 180), (1556, 180)])
    line([(1405, 410), (1556, 410)])
    line([(525, 590), (1505, 590), (1505, 455), (1556, 455)], "held file starts an agent", (900, 598), 250)
    line([(1670, 485), (1670, 541)], "proposes", (1680, 503), 80)
    line([(1670, 635), (1670, 744)], "approved fix", (1680, 675), 95)
    line([(1300, 748), (1300, 509)], "", None, 0, True)
    return (f'<div class="flow" style="width:1785px;height:862px">{"".join(b)}<svg width="1785" height="862"><defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="#3b4855"/></marker></defs>{"".join(svg)}</svg>{"".join(lab)}</div>')


def table(head, rows):
    return "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


def tenants():
    read = lambda t: pd.read_csv(SYN / f"data/small/clean/{t}.csv")
    cl, fac = read("client"), read("facility").set_index("facility_id").client_id
    size = {"Members": read("member").groupby("client_id").size(), "Claims": read("claim").groupby("client_id").size(), "Home visits": read("home_visit").facility_id.map(fac).value_counts(), "Workers": read("worker").facility_id.map(fac).value_counts()}
    ids = cl.client_id.tolist()
    sep = {",": "Comma", "|": "Pipe <code>|</code>", "\t": "Tab", ";": "Semicolon"}
    f = {i: FORMATS[(i - 1) % len(FORMATS)] for i in ids}
    day = pd.Timestamp("2026-11-16 08:30:00")
    code = lambda s: f"<code>{esc(s)}</code>"
    def quirk(i):
        q = []
        if i % 4 == 1: q.append(f"Renames {code(next(iter(NEW_NAME)))} to {code(next(iter(NEW_NAME.values())))} in the last week, without notice")
        if i % 4 == 0: q.append("Lab files have local test names and no standard code")
        if f[i]["sex"]: q.append("Sex: " + ", ".join(f"{k} sent as {code(v)}" for k, v in f[i]["sex"].items()))
        if f[i]["lower_status"]: q.append("Status values in lower case")
        return ".<br>".join(q) or "None"
    rows = [["State"] + cl.state.tolist()]
    rows += [[k] + [f"{int(v[i]):,}" for i in ids] for k, v in size.items()]
    rows += [["File separator"] + [sep[f[i]["sep"]] for i in ids], ["Date and time"] + [code(day.strftime(f[i]["ts"])) for i in ids],
             ["Renamed columns"] + ["<br>".join(f"{code(a)} → {code(b)}" for a, b in f[i]["rename"].items()) or "None" for i in ids], ["Other differences"] + [quirk(i) for i in ids],
             ["S3 bucket"] + [code(f"<project>-client-{i}-<account>") for i in ids], ["Glue database"] + [code(f"client_{i}_bronze") for i in ids], ["Athena workgroup"] + [code(f"client_{i}") for i in ids],
             ["Redshift schemas"] + [code(f"client_{i}_silver") + "<br>" + code(f"client_{i}_gold") for i in ids], ["Redshift roles"] + [code(f"client_{i}_load") + "<br>" + code(f"client_{i}_read") for i in ids],
             ["Build order"] + ["First build" if i <= 4 else "Onboarding test: registry entry only" for i in ids]]
    return '<div class="even">' + table([""] + [f"Client {i}<br>{esc(n)}" for i, n in zip(ids, cl.client_name)], rows) + "</div>"


def detail():
    dom = {}
    for t, d in TABLES.items(): dom.setdefault(d["domain"].replace("_", " ").capitalize(), []).append(t)
    y, n = '<span class="y">Built</span>', '<span class="n">Designed</span>'
    access = [["<code>ingest</code>", "Read landing, write bronze and quarantine", "None", "No"], ["<code>transform</code>", "Read bronze", "Write silver and gold", "Yes"], ["<code>analyst</code>", "Bronze without PHI columns", "Read gold", "No"],
              ["<code>phi_analyst</code>", "All bronze columns", "Read gold and PHI views", "Yes"], ["<code>data_scientist</code>", "None", "Read gold features", "No"], ["<code>agent_&lt;name&gt;</code>", "None", "Read gold", "No"],
              ["<code>platform</code>", "All clients, without PHI columns", "Read every gold schema", "No"]]
    access[0][3] = "Yes"
    decide = [["Client isolation", "Bucket, Glue database and Redshift schemas per client", "One wrong permission or query exposes less, and a client can be removed cleanly", "More objects to manage; every table change goes to all clients"],
              ["Client ID", "Taken from the bucket, never from the file", "A wrong value in a file cannot move data to another client", "A file whose client_id does not match is held"],
              ["Warehouse", "Redshift Serverless, 4 RPU", "Lowest base capacity; compute is billed only while queries run", "Clients share compute, so one can slow another"],
              ["Lake tables", "Iceberg", "Safe reruns with MERGE, schema changes, time travel", "Needs regular file clean-up"],
              ["Pipeline runs", "Glue Workflows, one run per client", "Matches the scope; one client's bad file does not stop the others", "Weak at waiting for people, so approvals use Step Functions"],
              ["Streaming", "One Kinesis stream, routed to each client's bucket", "Cheaper than a stream and job per client", "Only the platform role may read it; the replay script must add client_id"],
              ["Agents", "Bedrock AgentCore", "Bedrock Agents Classic is closed to new customers", "Agents only propose; code acts after approval"],
              ["Permissions", "Lake Formation and Redshift grants", "Lake Formation does not cover native Redshift tables", "Two sets of rules to test"],
              ["Infrastructure", "CDK in Python", "One stack class, repeated for each client", "Needs care when releasing to all clients"],
              ["Data", "One generated dataset", "Kaggle patients cannot be linked to each other", "Some rates come from public data; others are judgment"]]
    tests = ["Client 1's role is refused on client 2's bucket, database and schemas", "Client 1's agent cannot fetch a client 2 record, even by ID", "A held file from client 2 does not delay client 1", "A file with the wrong client_id is held", "Loading a file twice adds no rows", "Silver matches the clean dataset, except for planted faults", "Clients 5 and 6 are added with registry entries only"]
    status = [["Dataset, checks and answer key", y], ["Redshift table scripts (not yet run on Redshift)", y], ["AWS accounts, buckets, roles", n], ["Glue, Athena and streaming", n], ["Gold layer and models", n], ["Agents and approvals", n]]
    cost = [["Redshift Serverless", "Usage limit from day one. About $1.50 per active hour at 4 RPU"], ["Glue streaming", "Needs at least 2 DPUs; run for practice, then stop"], ["Encryption keys", "About $1 per key each month"], ["Everything", "AWS Budget alert before building anything"]]
    faults = "repeated rows and uploads, a cut file, a late file, missing values, wrong lab units, -999 placeholders, broken links, impossible values, and late, lost or repeated events"
    return f"""<h1>Healthcare ML platform: technical detail by client</h1><div class="sub">Designed for AWS and not deployed yet. The dataset is built. All data is synthetic.</div>
{flow(True)}
<h2>Clients</h2><div class="say">Every client has the same 32 tables but sends different files. Counts are from the small dataset.</div>{tenants()}
<h2>Decisions</h2>{table(["Topic", "Choice", "Why", "Trade-off or rule"], decide)}
<div class="two"><div><h2>Who can see what</h2><div class="say">Each role exists once per client and reaches only that client. Only <code>platform</code> crosses clients.</div>{table(["Role", "Lake", "Redshift", "PHI"], access)}
<h2>Cost controls</h2>{table(["Item", "Control"], cost)}</div>
<div><h2>Tables</h2><div class="say">{len(TABLES)} in total. Reference tables are in <code>shared</code>; the rest are in each client's schema.</div>{table(["Area", "Tables"], [[k, ", ".join(v)] for k, v in dom.items()])}</div></div>
<div class="two"><div><h2>Tests that prove isolation and quality</h2>{table(["", "Must be true"], [[i, t] for i, t in enumerate(tests, 1)])}</div>
<div><h2>Status</h2>{table(["Part", "State"], status)}<h2>Planted faults</h2><div class="say">Every client's files include {faults}. Clients 1 and 5 also rename a column without notice. The answer key lists each fault.</div></div></div>"""


def overview():
    return f"""<h1>Healthcare ML platform</h1><div class="sub">Each client's data stays in its own bucket, catalog and schemas. The code is shared. Designed for AWS; the dataset is built.</div>{flow(False)}"""


def render(name, body, scale):
    exe = next(b for b in BROWSERS if Path(b).exists())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>x</title><style>{CSS}body{{width:1882px}}</style></head><body>{body}<script>document.title='H'+document.body.scrollHeight</script></body></html>", encoding="utf-8")
        run = lambda *a: subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/profile", *a, page.as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=60)
        h = int(re.search(r"<title>H(\d+)", run("--window-size=1882,800", "--dump-dom").stdout)[1])
        out = HERE / f"{name}.png"
        run(f"--window-size=1882,{h}", f"--force-device-scale-factor={scale}", f"--screenshot={out}")
        print(out.name, f"1882x{h} at {scale}x,", out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    render("platform_overview", overview(), 1.5)
    render("platform_detail", detail(), 1.5)
