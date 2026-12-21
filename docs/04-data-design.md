# Data design

## S3 layout

```
s3://<project>-client-<id>-<account>/
  landing/source=<system>/table=<name>/load_date=YYYY-MM-DD/
  landing/source=<system>/stream=<name>/event_date=YYYY-MM-DD/
  bronze/<source>/<table>/
  quarantine/source=<system>/table=<name>/load_date=YYYY-MM-DD/
  athena-results/
s3://<project>-shared-<account>/
  reference/table=<name>/
  scripts/
```

The generated files are already split by client. Upload each folder to its own bucket: `data/small/landing/client=1/` goes to `landing/` in client 1's bucket, and `data/small/landing/reference/` goes to the shared bucket. Leave out `reference/table=client`: it lists every client, so it belongs in the client registry. Each client's `client` table gets only its own row.

Bronze tables are in the client's Glue database, `client_<id>_bronze`. Every bronze row also gets `client_id` from the bucket it came from, plus `_source_file`, `_load_id`, `_loaded_at` and `_row_hash`.

## Keep the sources separate

> This applies only if you also load Kaggle files such as EHP. Inside the generated dataset all systems describe the same people, so members, visits and claims join safely.

The datasets describe different made-up people. Treat each as its own source system, like separate clients, and put `source_system` in every key. Joining a Synthea patient to an EHP patient would create false facts.

They can share calendar dates, payer type, place of service, and procedure or diagnosis codes where the code systems match. Synthea mostly uses SNOMED codes while DenialIQ uses ICD-10 and CPT, so those need a mapping table.

## Redshift model

Two layers are designed so far. The `silver` tables are in the [ERD](../synthetic_datasets/ERD.md) and [table scripts](../synthetic_datasets/redshift/), with one schema per client. The star schema below is the `gold` layer on top and has no script yet. It is also built per client.

| Type | Tables |
|---|---|
| Dimensions | `dim_date`, `dim_patient`, `dim_provider`, `dim_worker`, `dim_facility`, `dim_payer`, `dim_item`, `dim_vendor`, `dim_device` |
| History kept (SCD2) | `dim_coverage`, `dim_authorization` |
| Facts | `fact_appointment`, `fact_visit`, `fact_evv_visit`, `fact_claim`, `fact_claim_transaction`, `fact_bill`, `fact_payment`, `fact_lab_result`, `fact_inventory_daily`, `fact_supply_receipt` |

Load dimensions before facts, and use an "unknown" member (-1) so missing keys are visible.

## Cleaning rules from real faults

| Rule | Found in | Action |
|---|---|---|
| Duplicate visit references | EHP `VIST` | Keep the latest exit time; log the rest |
| Duplicate staff IDs | EHP `STFF` | Keep the latest ingestion timestamp |
| Visit with no appointment | EHP `VIST` | Expected for most visits. Load, and set `visit_source` from the ID prefix; do not quarantine |
| Payment does not match bill status | EHP `PMNT` + `BILL` | Load and flag for reconciliation |
| Mixed date formats | EHP | Parse each column with an explicit format; quarantine failures |
| Insurance paid, but no policy | EHP `BILL` + `INSR` | Load and flag `coverage_conflict` |
| Lab units differ, `-999` values | Messy labs | Convert units; turn `-999` into null plus a flag |
| `pending` claims | DenialIQ | Exclude from ML training |

## Batch simulation

Split files by business date and drop one day at a time into landing. Then break things on purpose: resend a file, rename a column, send a day late, cut a file short.

## Streaming simulation

| Stream | Source | Practises |
|---|---|---|
| EVV clock-in and clock-out | Generator | Joining two events, late and missing events |
| Home blood pressure and oxygen readings | Generator (`remote_readings`) | Windows, thresholds, alerts |
| Inventory movements | `inventory_daily`, replayed | Running balance, low-stock alerts |

Each event has `event_id`, `event_time` and `sent_time`. De-duplicate on `event_id`, and use `event_time` with a watermark for late data.

## EVV generator

> **Built.** See [synthetic_datasets](../synthetic_datasets/README.md). It generates members, coverage and claims itself instead of starting from Synthea. Where this section differs, the dataset README and [data dictionary](../synthetic_datasets/DATA_DICTIONARY.md) are correct.

Kaggle has no usable EVV data, so we create it. The 21st Century Cures Act requires six data elements for Medicaid personal care and home health visits ([Washington HCA summary](https://www.hca.wa.gov/billers-providers-partners/program-information-providers/home-health-care-services-electronic-visit-verification), [CMS EVV page](https://www.medicaid.gov/medicaid/home-community-based-services/home-community-based-services-guidance-additional-resources/electronic-visit-verification)).

| Required element | Field(s) |
|---|---|
| Type of service | `service_code` |
| Person receiving it | `patient_id` (Synthea patient) |
| Date of service | `service_date` |
| Location | `latitude`, `longitude`, from the patient's address plus noise |
| Person providing it | `caregiver_id` (generated) |
| Start and end time | `clock_in`, `clock_out` |

Also generate the records around it, all keyed to the same Synthea patients: `caregivers`, `authorizations` (units and dates), `schedules` and `evv_claims`. This gives one linked chain from eligibility to authorization, schedule, visit and claim, which no Kaggle dataset provides.

### Claim denials

The same generator should also build the denial data for the project plan. It starts from Synthea members, coverage and claims, then adds authorizations, submission dates, remittances and a `received_ts` on every record. See the [source mapping](02-datasets.md#fit-with-the-project-plan). Plant known denial rules, such as no authorization on file, service outside eligibility, and late filing. This is better than DenialIQ for that model, because DenialIQ has no patients or providers to build history features from, and one column nearly gives away the answer.

### Faults to inject

Suggested faults, with rates set in a config file: missed clock-out, clock-in far from the home, overlapping visits for one caregiver, visit longer than scheduled, units over the authorization, visit while not eligible, duplicate events, late events. Write the injected fault to a separate answer file, so tests can measure how many the pipeline catches.
