# Synthetic healthcare dataset

One connected dataset for the whole project: 43 tables and 100 relationships covering members, eligibility, providers, workers, facilities, appointments, encounters, labs, authorizations, home visits, EVV, devices, claims, remittances, patient billing and inventory. It contains no real people.

| Size | Members | Rows | Time to build | Status |
|---|---|---|---|---|
| `small` | 3,000 across 6 clients | 829,609 | 6 seconds | Built in `data/small` as CSV; all checks pass |
| `medium` | 50,000 across 8 clients | 12.4 million | 27 seconds | Tested; all checks pass; not kept |
| `large` | 1,000,000 across 8 clients | about 233 million | not run | Estimated from one market; expect several GB |

## Commands

Run from this folder.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m generator.generate --scale small        # small, medium or large
.venv\Scripts\python -m generator.validate --data data/small    # keys, rules, realism, ML signal
.venv\Scripts\python -m generator.check_landing --data data/small
.venv\Scripts\python -m generator.test_checks                   # breaks data on purpose; the checks must notice
.venv\Scripts\python -m generator.build_docs                    # rewrites the dictionary and Redshift tables
.venv\Scripts\python -m generator.build_erd                     # rewrites the ERD; run it after build_docs
```

The same seed always gives the same data. Generating again replaces the target folder. Sizes, dates and seed are in `scales.json`.

## What is in `data/<size>`

| Folder | Use |
|---|---|
| `landing/` | **Start the pipeline here.** Files as source systems would send them, with problems. Upload this to S3 |
| `clean/` | The correct answer. Compare your silver tables with it; do not load it in the pipeline |
| `answer_key/` | Every planted fault, each client's file format, and the planted fraud. Keep it out of features and prompts |

Landing layout:

```
landing/reference/table=payer/
landing/client=2/source=clearinghouse/table=claim/load_date=2026-11-16/   history
landing/client=2/source=clearinghouse/table=claim/load_date=2026-11-17/   that day's new and changed records
landing/client=2/source=evv/stream=evv_clock_events/event_date=2026-11-17/  JSON lines
```

There is one history file per table, then 14 daily loads. A changed record is sent again as it looked that day, so a claim can arrive as PENDING and later as PAID.

**Client differences:** client 2 uses US dates and `|` separators. Client 3 renames columns (`patient_id`, `dob`, `charge_amt`). Client 4 uses other column names, codes sex as 1 and 2, and sends local lab names without the standard code. Client 5 uses tabs, dates like `20240108`, and names such as `caregiver_id`. Client 6 uses `;`, dates like `09-Jan-2024`, and names such as `client_member_no`. `answer_key/client_formats.json` has the full list.

**Planted faults:** repeated rows, a repeated upload, a column renamed without notice, a file cut in half and sent again, a late file, missing values, lab results in the wrong unit, `-999` placeholders, broken encounter links, impossible values, and late, repeated or lost stream events.

## Files

- [DATA_DICTIONARY.md](DATA_DICTIONARY.md): every column, with relationship diagrams
- [ERD.md](ERD.md): diagrams of the Redshift tables
- [redshift/](redshift/): table scripts. Run `shared.sql`, then `client_1.sql` to `client_6.sql`, then `access.sql`. Not yet run on Redshift
- `generator/schema.py`: the single definition that both files are built from

## Why the parts fit together

One simulation creates everything, so each event has a cause:

- A frail member gets more conditions, more hospital stays and more home care.
- A completed visit creates an EVV record, then a claim line, then a payment or a denial.
- Coverage can end and be reported weeks later, so a claim that looked fine when sent is denied.
- Devices wear for one to five weeks before failing, and error counts rise during that time.
- Supplies are used by visits and encounters. Stock, reorders and shortages follow from that.

### Clients

Each client has its own state, facilities, providers, workers, members and claims. No record points to another client's data, and the validator checks this. Payers, codes, items and vendors are shared. Clients also differ in how fast and how accurately they bill, so their denial rates vary.

Clients in the small set are the same size. Real clients would not be.

### Denial rules

The first rule that applies decides. Payers let about 1 in 20 through for the rules marked *.

| Code | Cause in the data |
|---|---|
| 18 | The same claim was sent twice |
| 27 | Coverage had ended by the service date, often because the office used old coverage details |
| 29 | Filed after the payer's deadline |
| 16* | Missing fields, or a home visit without verified EVV where the payer needs it |
| 197* | Authorization required but missing |
| 198* | More units billed than authorized |
| 11* | Diagnosis does not fit the service |
| 50 | Medical necessity: partly random, higher for imaging, long episodes and some payers |

### Predicting without leaking the future

Use only facts with a timestamp before the prediction. For a claim, that means `eligibility.received_ts` and `termination_received_ts` must be before `claim.submission_ts`. Never use `claim_status` or anything from the remittance as a feature.

| Use case | AUC on later data (small) |
|---|---|
| Claim denied | 0.85 |
| Appointment no-show | 0.68 |
| Device fails within 5 weeks | 0.85, from few failures; use `medium` for this |

These come from quick models that show there is something to learn. They are not results to quote.

## How real is it?

**Taken from the Kaggle sources** (`seeds/calibration.json` holds totals only, never individual records):

| Source | What it sets |
|---|---|
| Medical appointment no-shows (real appointments) | No-show rates by waiting time and age |
| Medicare provider fraud | How common chronic conditions are in seniors; share of fraudulent providers |
| Synthea | Normal ranges for most lab tests |
| Prior authorization | Decision times and refusal reasons |
| Messy labs | Lab name variants |

DenialIQ, device failure and the hospital system were reviewed and informed the design, but no numbers from them are used.

**Set by judgment:** denial shares, EVV exception rates, missed visits, prices, staffing and stock levels. The "expected ranges" in the validator are also mostly judgment, so passing means plausible, not proven to match a real organization.

**Simplified:**

- The member group is fixed. People leave through death or lost coverage, but nobody new joins.
- One worker serves a whole home care episode.
- Medicare home health is paid per visit, not per 30-day period.
- Members with Medicare and Medicaid have no secondary claim.
- There are no medications, clinical notes or claim appeals.
- Only 36 diagnosis codes and 25 service codes are used.
- Non-diabetics almost never have a high A1c, which is cleaner than real life.

For a portfolio, describe this as synthetic data with some rates taken from public datasets.
