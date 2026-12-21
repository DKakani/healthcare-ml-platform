# Redshift ERD

Generated from the scripts in [redshift/](redshift/) by `python -m generator.build_erd`. Do not edit by hand.

One client's view: 11 tables in the `shared` schema and 32 in the client's own `client_<id>_silver` schema. Every client has the same 32 tables, so this diagram applies to all of them. In total: 43 tables and 127 relationships. Column meanings are in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

**How to read it**

- `||` means exactly one, `|o` none or one, and `o{` none or many. The label on a line is the foreign key column.
- `PK` is a primary key and `FK` a foreign key. `DIST` and `SORT` are the Redshift distribution and sort columns.
- **Clients:** each client's tables are in a separate schema. They also carry `client_id`, so rows stay labelled if the platform team combines clients. Lines to `client` are drawn only for `facility`, `member`, `claim` and `remittance`. Tables under "Reference data", plus `device_model`, `vendor` and `item`, are in `shared`.
- Redshift does not enforce these keys, so run `generator.validate` before loading.

## Overview

The main flow, from member to payment. The diagrams below show every table and column.

```mermaid
erDiagram
    client ||--o{ facility : client_id
    facility ||--o{ provider : facility_id
    facility ||--o{ worker : facility_id
    provider ||--o{ member : primary_provider_id
    member ||--o{ eligibility : member_id
    member ||--o{ appointment : member_id
    appointment |o--o| encounter : appointment_id
    member ||--o{ encounter : member_id
    encounter ||--o{ encounter_service : encounter_id
    encounter ||--o{ lab_result : encounter_id
    member ||--o{ care_episode : member_id
    care_episode |o--o{ prior_authorization : episode_id
    care_episode ||--o{ home_visit : episode_id
    worker ||--o{ home_visit : worker_id
    prior_authorization |o--o{ home_visit : auth_id
    home_visit ||--o| evv_visit : visit_id
    device ||--o{ device_assignment : device_id
    member ||--o{ device_assignment : member_id
    member ||--o{ claim : member_id
    eligibility ||--o{ claim : eligibility_id
    encounter |o--o{ claim : encounter_id
    care_episode |o--o{ claim : episode_id
    claim ||--o{ claim_line : claim_id
    home_visit |o--o{ claim_line : visit_id
    encounter_service |o--o{ claim_line : encounter_service_id
    device_assignment |o--o{ claim_line : assignment_id
    prior_authorization |o--o{ claim_line : auth_id
    claim_line ||--o| remittance_line : claim_line_id
    remittance ||--o{ remittance_line : remittance_id
    claim |o--o{ patient_statement : claim_id
    patient_statement ||--o{ patient_payment : statement_id
```

## Reference data

```mermaid
erDiagram
    payer ||--o{ plan : payer_id
    payer ||--o{ payer_service_rule : payer_id
    service_code ||--o{ payer_service_rule : service_code
    payer ||--o{ fee_schedule : payer_id
    service_code ||--o{ fee_schedule : service_code
    payer {
        bigint payer_id PK
        varchar payer_name
        varchar payer_type
        integer timely_filing_days
        integer avg_adjudication_days
        boolean requires_evv
    }
    plan {
        bigint plan_id PK
        bigint payer_id FK
        varchar plan_name
        varchar plan_type
        double_precision coinsurance_pct
    }
    payer_service_rule {
        bigint rule_id PK
        bigint payer_id FK
        varchar service_code FK
        boolean requires_auth
    }
    fee_schedule {
        bigint fee_id PK
        bigint payer_id FK
        varchar service_code FK
        date effective_date
        date end_date
        decimal allowed_rate
    }
    service_code {
        varchar service_code PK
        varchar code_system
        varchar description
        varchar category
        integer unit_minutes "nullable"
        decimal base_rate
    }
    diagnosis_code {
        varchar icd10_code PK
        varchar description
        varchar category
        boolean is_chronic
    }
    denial_code {
        varchar carc_code PK
        varchar description
        varchar category
        boolean is_correctable
    }
    lab_test {
        varchar loinc_code PK
        varchar test_name
        varchar unit
        double_precision ref_low "nullable"
        double_precision ref_high "nullable"
    }
```

## Organization and staff

```mermaid
erDiagram
    client ||--o{ facility : client_id
    facility ||--o{ provider : facility_id
    facility ||--o{ worker : facility_id
    worker ||--o{ worker_credential : worker_id
    client {
        bigint client_id PK
        varchar client_name
        varchar state
    }
    facility {
        bigint facility_id PK
        bigint client_id FK
        varchar facility_name
        varchar facility_type
        varchar address_line
        varchar city
        varchar state
        varchar zip_code
        double_precision latitude
        double_precision longitude
        integer bed_count
    }
    provider {
        bigint provider_id PK
        bigint client_id FK
        varchar npi
        varchar first_name
        varchar last_name
        varchar credential
        varchar specialty
        bigint facility_id FK
        date hire_date
    }
    worker {
        bigint worker_id PK
        bigint client_id FK
        bigint facility_id FK
        varchar discipline
        varchar first_name
        varchar last_name
        varchar employment_type
        decimal hourly_rate
        date hire_date
        date termination_date "nullable"
    }
    worker_credential {
        bigint credential_id PK
        bigint client_id FK
        bigint worker_id FK
        varchar credential_type
        date issue_date
        date expiry_date
    }
```

## Members and eligibility

```mermaid
erDiagram
    client ||--o{ member : client_id
    facility ||--o{ member : primary_facility_id
    provider ||--o{ member : primary_provider_id
    member ||--o{ eligibility : member_id
    payer ||--o{ eligibility : payer_id
    plan ||--o{ eligibility : plan_id
    member ||--o{ member_condition : member_id
    diagnosis_code ||--o{ member_condition : icd10_code
    member {
        bigint member_id PK "DIST"
        bigint client_id FK
        varchar mrn
        varchar first_name
        varchar last_name
        date birth_date
        varchar sex
        varchar race
        varchar ethnicity
        varchar address_line
        varchar city
        varchar state
        varchar zip_code
        double_precision latitude
        double_precision longitude
        varchar phone
        varchar email
        varchar ssn
        bigint primary_facility_id FK
        bigint primary_provider_id FK
        date death_date "nullable"
        timestamp created_ts
    }
    eligibility {
        bigint eligibility_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        bigint payer_id FK
        bigint plan_id FK
        varchar policy_number
        varchar coverage_order
        date start_date "SORT"
        date original_end_date
        date end_date
        varchar termination_reason "nullable"
        timestamp received_ts
        timestamp termination_received_ts "nullable"
    }
    member_condition {
        bigint condition_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        varchar icd10_code FK
        date onset_date
    }
```

Boxes without columns are detailed in other diagrams: `client`, `diagnosis_code`, `facility`, `payer`, `plan`, `provider`.

## Appointments, encounters and labs

```mermaid
erDiagram
    member ||--o{ appointment : member_id
    provider ||--o{ appointment : provider_id
    facility ||--o{ appointment : facility_id
    member ||--o{ encounter : member_id
    provider ||--o{ encounter : provider_id
    facility ||--o{ encounter : facility_id
    appointment |o--o| encounter : appointment_id
    diagnosis_code ||--o{ encounter : primary_dx
    encounter ||--o{ encounter_diagnosis : encounter_id
    diagnosis_code ||--o{ encounter_diagnosis : icd10_code
    encounter ||--o{ encounter_service : encounter_id
    service_code ||--o{ encounter_service : service_code
    encounter ||--o{ vital_sign : encounter_id
    member ||--o{ vital_sign : member_id
    encounter ||--o{ lab_result : encounter_id
    member ||--o{ lab_result : member_id
    lab_test ||--o{ lab_result : loinc_code
    appointment {
        bigint appointment_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        bigint provider_id FK
        bigint facility_id FK
        timestamp booked_ts
        timestamp appointment_ts "SORT"
        varchar visit_type
        boolean reminder_sent
        varchar status
    }
    encounter {
        bigint encounter_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        bigint provider_id FK
        bigint facility_id FK
        bigint appointment_id FK "nullable"
        varchar encounter_type
        timestamp start_ts "SORT"
        timestamp end_ts "nullable"
        varchar primary_dx FK
        varchar discharge_disposition "nullable"
    }
    encounter_diagnosis {
        bigint encounter_diagnosis_id PK
        bigint client_id FK
        bigint encounter_id FK
        integer sequence_no
        varchar icd10_code FK
    }
    encounter_service {
        bigint encounter_service_id PK
        bigint client_id FK
        bigint encounter_id FK
        varchar service_code FK
        integer units
    }
    vital_sign {
        bigint vital_id PK
        bigint client_id FK
        bigint encounter_id FK
        bigint member_id FK "DIST"
        timestamp measured_ts "SORT"
        integer systolic_bp
        integer diastolic_bp
        integer heart_rate
        integer spo2_pct
        double_precision temperature_f
        double_precision bmi
    }
    lab_result {
        bigint lab_result_id PK
        bigint client_id FK
        bigint encounter_id FK
        bigint member_id FK "DIST"
        varchar loinc_code FK
        timestamp collected_ts "SORT"
        timestamp resulted_ts
        double_precision result_value
        varchar unit
        varchar abnormal_flag
    }
```

Boxes without columns are detailed in other diagrams: `diagnosis_code`, `facility`, `lab_test`, `member`, `provider`, `service_code`.

## Home care, authorizations and EVV

```mermaid
erDiagram
    member ||--o{ care_episode : member_id
    facility ||--o{ care_episode : facility_id
    provider ||--o{ care_episode : ordering_provider_id
    encounter |o--o{ care_episode : referral_encounter_id
    service_code ||--o{ care_episode : service_code
    diagnosis_code ||--o{ care_episode : primary_dx
    member ||--o{ prior_authorization : member_id
    payer ||--o{ prior_authorization : payer_id
    care_episode |o--o{ prior_authorization : episode_id
    service_code ||--o{ prior_authorization : service_code
    care_episode ||--o{ home_visit : episode_id
    member ||--o{ home_visit : member_id
    worker ||--o{ home_visit : worker_id
    facility ||--o{ home_visit : facility_id
    service_code ||--o{ home_visit : service_code
    prior_authorization |o--o{ home_visit : auth_id
    home_visit ||--o| evv_visit : visit_id
    worker ||--o{ evv_visit : worker_id
    member ||--o{ evv_visit : member_id
    service_code ||--o{ evv_visit : service_code
    care_episode {
        bigint episode_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        bigint facility_id FK
        bigint ordering_provider_id FK
        bigint referral_encounter_id FK "nullable"
        varchar discipline
        varchar service_code FK
        date start_date
        date end_date
        integer visits_per_week
        varchar primary_dx FK
    }
    prior_authorization {
        bigint auth_id PK
        bigint client_id FK
        varchar auth_number
        bigint member_id FK "DIST"
        bigint payer_id FK
        bigint episode_id FK "nullable"
        varchar service_code FK
        timestamp requested_ts
        timestamp decision_ts "nullable"
        varchar status
        varchar denial_reason "nullable"
        date start_date "SORT"
        date end_date
        integer requested_units
        integer approved_units
    }
    home_visit {
        bigint visit_id PK
        bigint client_id FK
        bigint episode_id FK
        bigint member_id FK "DIST"
        bigint worker_id FK
        bigint facility_id FK
        varchar service_code FK
        bigint auth_id FK "nullable"
        timestamp scheduled_start_ts "SORT"
        timestamp scheduled_end_ts
        varchar status
        varchar cancel_reason "nullable"
    }
    evv_visit {
        bigint evv_id PK
        bigint client_id FK
        bigint visit_id FK
        bigint worker_id FK
        bigint member_id FK "DIST"
        varchar service_code FK
        date service_date "SORT"
        timestamp clock_in_ts
        timestamp clock_out_ts
        double_precision clock_in_latitude
        double_precision clock_in_longitude
        integer distance_from_home_m
        varchar capture_method
        boolean is_manual_edit
        varchar exception_code "nullable"
        boolean is_verified
        integer billable_units
    }
```

Boxes without columns are detailed in other diagrams: `diagnosis_code`, `encounter`, `facility`, `member`, `payer`, `provider`, `service_code`, `worker`.

## Claims and payments

```mermaid
erDiagram
    client ||--o{ claim : client_id
    member ||--o{ claim : member_id
    payer ||--o{ claim : payer_id
    eligibility ||--o{ claim : eligibility_id
    facility ||--o{ claim : facility_id
    provider ||--o{ claim : provider_id
    encounter |o--o{ claim : encounter_id
    care_episode |o--o{ claim : episode_id
    diagnosis_code ||--o{ claim : primary_dx
    claim |o--o{ claim : original_claim_id
    claim ||--o{ claim_line : claim_id
    service_code ||--o{ claim_line : service_code
    prior_authorization |o--o{ claim_line : auth_id
    home_visit |o--o{ claim_line : visit_id
    encounter_service |o--o{ claim_line : encounter_service_id
    device_assignment |o--o{ claim_line : assignment_id
    client ||--o{ remittance : client_id
    payer ||--o{ remittance : payer_id
    remittance ||--o{ remittance_line : remittance_id
    claim ||--o{ remittance_line : claim_id
    claim_line ||--o| remittance_line : claim_line_id
    denial_code |o--o{ remittance_line : carc_code
    member ||--o{ patient_statement : member_id
    claim |o--o{ patient_statement : claim_id
    encounter |o--o{ patient_statement : encounter_id
    patient_statement ||--o{ patient_payment : statement_id
    claim {
        bigint claim_id PK "DIST"
        varchar claim_number
        bigint client_id FK
        bigint member_id FK
        bigint payer_id FK
        bigint eligibility_id FK
        bigint facility_id FK
        bigint provider_id FK
        varchar claim_type
        bigint encounter_id FK "nullable"
        bigint episode_id FK "nullable"
        varchar frequency_code
        bigint original_claim_id FK "nullable"
        date service_from
        date service_to
        varchar primary_dx FK
        integer missing_field_count
        decimal billed_amount
        timestamp submission_ts "SORT"
        timestamp payer_received_ts
        varchar claim_status
    }
    claim_line {
        bigint claim_line_id PK
        bigint client_id FK
        bigint claim_id FK "DIST"
        integer line_number
        varchar service_code FK
        date service_date "SORT"
        integer units
        decimal billed_amount
        bigint auth_id FK "nullable"
        bigint visit_id FK "nullable"
        bigint encounter_service_id FK "nullable"
        bigint assignment_id FK "nullable"
    }
    remittance {
        bigint remittance_id PK
        bigint client_id FK
        bigint payer_id FK
        date payment_date "SORT"
        timestamp received_ts
        varchar trace_number
        decimal total_paid
    }
    remittance_line {
        bigint remittance_line_id PK
        bigint client_id FK
        bigint remittance_id FK
        bigint claim_id FK "DIST"
        bigint claim_line_id FK
        varchar line_status
        decimal billed_amount
        decimal allowed_amount
        decimal contractual_adjustment
        decimal patient_responsibility
        decimal paid_amount
        decimal denied_amount
        varchar carc_code FK "nullable"
    }
    patient_statement {
        bigint statement_id PK
        bigint client_id FK
        bigint member_id FK "DIST"
        bigint claim_id FK "nullable"
        bigint encounter_id FK "nullable"
        date statement_date
        decimal amount_due
    }
    patient_payment {
        bigint payment_id PK
        bigint client_id FK
        bigint statement_id FK
        date payment_date
        decimal amount
        varchar payment_method
    }
```

Boxes without columns are detailed in other diagrams: `care_episode`, `client`, `denial_code`, `device_assignment`, `diagnosis_code`, `eligibility`, `encounter`, `encounter_service`, `facility`, `home_visit`, `member`, `payer`, `prior_authorization`, `provider`, `service_code`.

## Devices

```mermaid
erDiagram
    service_code |o--o{ device_model : service_code
    device_model ||--o{ device : device_model_id
    facility ||--o{ device : facility_id
    device ||--o{ device_assignment : device_id
    member ||--o{ device_assignment : member_id
    provider ||--o{ device_assignment : ordering_provider_id
    device ||--o{ device_usage_weekly : device_id
    device ||--o{ device_maintenance : device_id
    device_assignment ||--o{ remote_reading : assignment_id
    member ||--o{ remote_reading : member_id
    device_model {
        bigint device_model_id PK
        varchar device_type
        varchar manufacturer
        varchar model_number
        integer expected_life_years
        integer maintenance_interval_days
        varchar service_code FK "nullable"
    }
    device {
        bigint device_id PK
        bigint client_id FK
        bigint device_model_id FK
        bigint facility_id FK
        varchar serial_number
        date purchase_date
        varchar status
        date retired_date "nullable"
    }
    device_assignment {
        bigint assignment_id PK
        bigint client_id FK
        bigint device_id FK
        bigint member_id FK "DIST"
        bigint ordering_provider_id FK
        date start_date
        date end_date
    }
    device_usage_weekly {
        bigint usage_id PK
        bigint client_id FK
        bigint device_id FK
        date week_start "SORT"
        double_precision usage_hours
        integer error_count
        double_precision battery_health_pct
    }
    device_maintenance {
        bigint maintenance_id PK
        bigint client_id FK
        bigint device_id FK
        date maintenance_date
        varchar maintenance_type
        varchar failure_code "nullable"
        decimal cost
        double_precision downtime_hours
    }
    remote_reading {
        bigint reading_id PK
        bigint client_id FK
        bigint assignment_id FK
        bigint member_id FK "DIST"
        timestamp reading_ts "SORT"
        integer systolic_bp
        integer diastolic_bp
        integer heart_rate
        integer spo2_pct
    }
```

Boxes without columns are detailed in other diagrams: `facility`, `member`, `provider`, `service_code`.

## Inventory

```mermaid
erDiagram
    vendor ||--o{ item : vendor_id
    facility ||--o{ supply_usage : facility_id
    item ||--o{ supply_usage : item_id
    home_visit |o--o{ supply_usage : visit_id
    encounter |o--o{ supply_usage : encounter_id
    facility ||--o{ purchase_order : facility_id
    item ||--o{ purchase_order : item_id
    vendor ||--o{ purchase_order : vendor_id
    facility ||--o{ inventory_daily : facility_id
    item ||--o{ inventory_daily : item_id
    vendor {
        bigint vendor_id PK
        varchar vendor_name
        varchar vendor_type
        integer avg_lead_time_days
        double_precision on_time_rate
    }
    item {
        bigint item_id PK
        varchar item_name
        varchar item_category
        varchar unit_of_measure
        decimal unit_cost
        bigint vendor_id FK
    }
    supply_usage {
        bigint usage_id PK
        bigint client_id FK
        bigint facility_id FK
        bigint item_id FK
        date usage_date "SORT"
        bigint visit_id FK "nullable"
        bigint encounter_id FK "nullable"
        integer quantity
    }
    purchase_order {
        bigint purchase_order_id PK
        bigint client_id FK
        bigint facility_id FK
        bigint item_id FK
        bigint vendor_id FK
        date order_date
        date expected_date
        date received_date "nullable"
        integer ordered_quantity
        integer received_quantity
        decimal unit_cost
        varchar status
    }
    inventory_daily {
        bigint inventory_id PK
        bigint client_id FK
        bigint facility_id FK
        bigint item_id FK
        date stock_date "SORT"
        integer opening_quantity
        integer received_quantity
        integer issued_quantity
        integer closing_quantity
        integer unmet_quantity
    }
```

Boxes without columns are detailed in other diagrams: `encounter`, `facility`, `home_visit`.

## Distribution and sort keys

| Table | Distribution | Sort key |
|---|---|---|
| payer | ALL | none |
| plan | ALL | none |
| diagnosis_code | ALL | none |
| service_code | ALL | none |
| payer_service_rule | ALL | none |
| fee_schedule | ALL | none |
| denial_code | ALL | none |
| lab_test | ALL | none |
| vendor | ALL | none |
| item | ALL | none |
| device_model | ALL | none |
| client | ALL | none |
| facility | ALL | none |
| provider | ALL | none |
| worker | AUTO | none |
| worker_credential | AUTO | none |
| member | KEY (member_id) | none |
| eligibility | KEY (member_id) | start_date |
| member_condition | KEY (member_id) | none |
| appointment | KEY (member_id) | appointment_ts |
| encounter | KEY (member_id) | start_ts |
| encounter_diagnosis | AUTO | none |
| encounter_service | AUTO | none |
| vital_sign | KEY (member_id) | measured_ts |
| lab_result | KEY (member_id) | collected_ts |
| care_episode | KEY (member_id) | none |
| prior_authorization | KEY (member_id) | start_date |
| home_visit | KEY (member_id) | scheduled_start_ts |
| evv_visit | KEY (member_id) | service_date |
| device | AUTO | none |
| device_assignment | KEY (member_id) | none |
| device_usage_weekly | AUTO | week_start |
| device_maintenance | AUTO | none |
| remote_reading | KEY (member_id) | reading_ts |
| claim | KEY (claim_id) | submission_ts |
| claim_line | KEY (claim_id) | service_date |
| remittance | AUTO | payment_date |
| remittance_line | KEY (claim_id) | none |
| patient_statement | KEY (member_id) | none |
| patient_payment | AUTO | none |
| supply_usage | AUTO | usage_date |
| purchase_order | AUTO | none |
| inventory_daily | AUTO | stock_date |

- **ALL:** small tables are copied to every node, so joining to them moves no data.
- **KEY (claim_id):** claims, claim lines and payment lines sit together, because they are usually joined.
- **KEY (member_id):** other member-level tables sit together. Joining them to claims moves data between nodes.
- **AUTO:** Redshift chooses.
