# Data dictionary

Generated from `generator/schema.py` by `python -m generator.build_docs`. Do not edit by hand.

43 tables, 353 columns, 100 relationships. Row counts are for the small dataset.

These are the columns in the files. In Redshift each client has its own schema, and every client-owned table also has `client_id`, filled in by default.

## Reference

```mermaid
erDiagram
    payer ||--o{ plan : payer_id
    payer ||--o{ payer_service_rule : payer_id
    service_code ||--o{ payer_service_rule : service_code
    payer ||--o{ fee_schedule : payer_id
    service_code ||--o{ fee_schedule : service_code
    vendor ||--o{ item : vendor_id
    service_code |o--o{ device_model : service_code
```

### payer

Insurers. Commercial and managed-care names are fictional. 8 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **payer_id** (key) | bigint |  |  | Key |
| payer_name | varchar(120) |  |  | Name |
| payer_type | varchar(120) |  |  | MEDICARE_FFS, MEDICARE_ADV, MEDICAID_FFS, MEDICAID_MCO, COMMERCIAL |
| timely_filing_days | integer |  |  | Days after service that a claim may be filed |
| avg_adjudication_days | integer |  |  | Typical days from receipt to payment |
| requires_evv | boolean |  |  | Rejects home visits without verified EVV |

### plan

Products sold by a payer. 11 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **plan_id** (key) | bigint |  |  | Key |
| payer_id | bigint |  | payer.payer_id | Payer |
| plan_name | varchar(120) |  |  | Name |
| plan_type | varchar(120) |  |  | FFS, HMO, PPO, HDHP |
| coinsurance_pct | double precision |  |  | Share of the allowed amount owed by the patient |

### diagnosis_code

ICD-10-CM codes in use. 36 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **icd10_code** (key) | varchar(120) |  |  | Key |
| description | varchar(120) |  |  | Short description |
| category | varchar(120) |  |  | Clinical group |
| is_chronic | boolean |  |  | Long-term condition |

### service_code

Billable services (CPT, HCPCS, revenue codes) with our own short descriptions. 25 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **service_code** (key) | varchar(120) |  |  | Key |
| code_system | varchar(120) |  |  | CPT, HCPCS or REV |
| description | varchar(120) |  |  | Short description |
| category | varchar(120) |  |  | EM, LAB, IMAGING, PROCEDURE, INPATIENT, HOME_SKILLED, HOME_PERSONAL, DME |
| unit_minutes | integer | yes |  | Minutes per unit for timed services |
| base_rate | decimal(12,2) |  |  | Reference price per unit |

### payer_service_rule

Whether a payer needs prior authorization for a service. 200 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **rule_id** (key) | bigint |  |  | Key |
| payer_id | bigint |  | payer.payer_id | Payer |
| service_code | varchar(120) |  | service_code.service_code | Service |
| requires_auth | boolean |  |  | Prior authorization needed |

### fee_schedule

Contracted price per unit, by calendar year. 600 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **fee_id** (key) | bigint |  |  | Key |
| payer_id | bigint |  | payer.payer_id | Payer |
| service_code | varchar(120) |  | service_code.service_code | Service |
| effective_date | date |  |  | First day |
| end_date | date |  |  | Last day |
| allowed_rate | decimal(12,2) |  |  | Allowed amount per unit |

### denial_code

Claim adjustment reason codes in use. 8 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **carc_code** (key) | varchar(120) |  |  | Key |
| description | varchar(120) |  |  | Plain-English meaning |
| category | varchar(120) |  |  | Root-cause group |
| is_correctable | boolean |  |  | Can usually be fixed and resubmitted |

### lab_test

Lab tests. 14 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **loinc_code** (key) | varchar(120) |  |  | Key |
| test_name | varchar(120) |  |  | Name |
| unit | varchar(120) |  |  | Standard unit |
| ref_low | double precision | yes |  | Lower normal limit |
| ref_high | double precision | yes |  | Upper normal limit |

### vendor

Suppliers (fictional). 4 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **vendor_id** (key) | bigint |  |  | Key |
| vendor_name | varchar(120) |  |  | Name |
| vendor_type | varchar(120) |  |  | Supply type |
| avg_lead_time_days | integer |  |  | Usual delivery time |
| on_time_rate | double precision |  |  | Share of orders delivered on time |

### item

Stocked supplies. 11 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **item_id** (key) | bigint |  |  | Key |
| item_name | varchar(120) |  |  | Name |
| item_category | varchar(120) |  |  | Group |
| unit_of_measure | varchar(120) |  |  | Unit |
| unit_cost | decimal(12,2) |  |  | Cost per unit |
| vendor_id | bigint |  | vendor.vendor_id | Usual supplier |

### device_model

Medical device models (manufacturers are fictional). 12 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **device_model_id** (key) | bigint |  |  | Key |
| device_type | varchar(120) |  |  | Type |
| manufacturer | varchar(120) |  |  | Maker |
| model_number | varchar(120) |  |  | Model |
| expected_life_years | integer |  |  | Design life |
| maintenance_interval_days | integer |  |  | Planned service interval |
| service_code | varchar(120) | yes | service_code.service_code | Rental code for home equipment |

## Organization

```mermaid
erDiagram
    client ||--o{ facility : client_id
    facility ||--o{ provider : facility_id
    facility ||--o{ worker : facility_id
    worker ||--o{ worker_credential : worker_id
```

### client

Tenant: a provider organization using the platform. 6 rows. Source in landing: `reference`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **client_id** (key) | bigint |  |  | Key |
| client_name | varchar(120) |  |  | Name (fictional) |
| state | varchar(120) |  |  | State |

### facility

Hospitals, clinics and home health branches. 24 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **facility_id** (key) | bigint |  |  | Key |
| client_id | bigint |  | client.client_id | Owner |
| facility_name | varchar(120) |  |  | Name |
| facility_type | varchar(120) |  |  | HOSPITAL, CLINIC, HOME_HEALTH |
| address_line | varchar(120) |  |  | Street (fictional) |
| city | varchar(120) |  |  | City |
| state | varchar(120) |  |  | State |
| zip_code | varchar(120) |  |  | ZIP |
| latitude | double precision |  |  | Latitude |
| longitude | double precision |  |  | Longitude |
| bed_count | integer |  |  | Licensed beds |

### provider

Physicians and advanced practitioners. 72 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **provider_id** (key) | bigint |  |  | Key |
| npi | varchar(120) |  |  | Ten digits starting with 9, so never a real NPI |
| first_name | varchar(120) |  |  | First name |
| last_name | varchar(120) |  |  | Last name |
| credential | varchar(120) |  |  | MD, DO, NP, PA |
| specialty | varchar(120) |  |  | Specialty |
| facility_id | bigint |  | facility.facility_id | Home facility |
| hire_date | date |  |  | Start date |

### worker

Home health field staff. 62 rows. Source in landing: `evv`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **worker_id** (key) | bigint |  |  | Key |
| facility_id | bigint |  | facility.facility_id | Home health branch |
| discipline | varchar(120) |  |  | RN, PT, HHA, PCA |
| first_name | varchar(120) |  |  | First name |
| last_name | varchar(120) |  |  | Last name |
| employment_type | varchar(120) |  |  | FULL_TIME, PART_TIME, PER_DIEM |
| hourly_rate | decimal(12,2) |  |  | Pay rate |
| hire_date | date |  |  | Start date |
| termination_date | date | yes |  | Leaving date |

### worker_credential

Licences and certificates, one row per renewal. 181 rows. Source in landing: `evv`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **credential_id** (key) | bigint |  |  | Key |
| worker_id | bigint |  | worker.worker_id | Worker |
| credential_type | varchar(120) |  |  | Licence type |
| issue_date | date |  |  | Issued |
| expiry_date | date |  |  | Expires |

## Member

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
```

### member

Patients. Identity fields are invented and use reserved ranges. 3,000 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **member_id** (key) | bigint |  |  | Key |
| client_id | bigint |  | client.client_id | Tenant |
| mrn | varchar(120) |  |  | Medical record number |
| first_name | varchar(120) |  |  | First name |
| last_name | varchar(120) |  |  | Last name |
| birth_date | date |  |  | Date of birth |
| sex | varchar(120) |  |  | F or M |
| race | varchar(120) |  |  | Race |
| ethnicity | varchar(120) |  |  | Ethnicity |
| address_line | varchar(120) |  |  | Street (fictional) |
| city | varchar(120) |  |  | City |
| state | varchar(120) |  |  | State |
| zip_code | varchar(120) |  |  | ZIP |
| latitude | double precision |  |  | Home latitude |
| longitude | double precision |  |  | Home longitude |
| phone | varchar(120) |  |  | 555-01xx number |
| email | varchar(120) |  |  | example.com address |
| ssn | varchar(120) |  |  | Starts with 9, so never a real SSN |
| primary_facility_id | bigint |  | facility.facility_id | Usual clinic |
| primary_provider_id | bigint |  | provider.provider_id | Usual provider |
| death_date | date | yes |  | Date of death |
| created_ts | timestamp |  |  | Registered |

### eligibility

Coverage periods with what was known and when. 9,209 rows. Source in landing: `payer`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **eligibility_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| payer_id | bigint |  | payer.payer_id | Payer |
| plan_id | bigint |  | plan.plan_id | Plan |
| policy_number | varchar(120) |  |  | Member's policy number |
| coverage_order | varchar(120) |  |  | PRIMARY or SECONDARY |
| start_date | date |  |  | First covered day |
| original_end_date | date |  |  | End date as first reported |
| end_date | date |  |  | Final end date, after any termination |
| termination_reason | varchar(120) | yes |  | Why coverage ended early |
| received_ts | timestamp |  |  | When the period was first known |
| termination_received_ts | timestamp | yes |  | When the early end was known. Later than end_date means retroactive |

### member_condition

Long-term conditions. 5,330 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **condition_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| icd10_code | varchar(120) |  | diagnosis_code.icd10_code | Condition |
| onset_date | date |  |  | First recorded |

## Clinical

```mermaid
erDiagram
    member ||--o{ appointment : member_id
    provider ||--o{ appointment : provider_id
    facility ||--o{ appointment : facility_id
    member ||--o{ encounter : member_id
    provider ||--o{ encounter : provider_id
    facility ||--o{ encounter : facility_id
    appointment |o--o{ encounter : appointment_id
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
```

### appointment

Clinic bookings, including future ones. 23,722 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **appointment_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| provider_id | bigint |  | provider.provider_id | Provider |
| facility_id | bigint |  | facility.facility_id | Clinic |
| booked_ts | timestamp |  |  | When booked |
| appointment_ts | timestamp |  |  | Scheduled time |
| visit_type | varchar(120) |  |  | OFFICE or TELEHEALTH |
| reminder_sent | boolean |  |  | Reminder sent |
| status | varchar(120) |  |  | COMPLETED, NO_SHOW, CANCELLED, SCHEDULED |

### encounter

Care that took place. 23,496 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **encounter_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| provider_id | bigint |  | provider.provider_id | Provider |
| facility_id | bigint |  | facility.facility_id | Facility |
| appointment_id | bigint | yes | appointment.appointment_id | Booking, if any |
| encounter_type | varchar(120) |  |  | OFFICE, TELEHEALTH, URGENT, EMERGENCY, INPATIENT |
| start_ts | timestamp |  |  | Start |
| end_ts | timestamp | yes |  | End. Empty while still admitted |
| primary_dx | varchar(120) |  | diagnosis_code.icd10_code | Main diagnosis |
| discharge_disposition | varchar(120) | yes |  | Inpatient outcome |

### encounter_diagnosis

All diagnoses for an encounter. 48,138 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **encounter_diagnosis_id** (key) | bigint |  |  | Key |
| encounter_id | bigint |  | encounter.encounter_id | Encounter |
| sequence_no | integer |  |  | 1 is primary |
| icd10_code | varchar(120) |  | diagnosis_code.icd10_code | Diagnosis |

### encounter_service

Services performed. Each becomes a claim line if billable. 48,654 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **encounter_service_id** (key) | bigint |  |  | Key |
| encounter_id | bigint |  | encounter.encounter_id | Encounter |
| service_code | varchar(120) |  | service_code.service_code | Service |
| units | integer |  |  | Units |

### vital_sign

Vitals taken at an encounter. 20,636 rows. Source in landing: `emr`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **vital_id** (key) | bigint |  |  | Key |
| encounter_id | bigint |  | encounter.encounter_id | Encounter |
| member_id | bigint |  | member.member_id | Member |
| measured_ts | timestamp |  |  | Time |
| systolic_bp | integer |  |  | mmHg |
| diastolic_bp | integer |  |  | mmHg |
| heart_rate | integer |  |  | Beats per minute |
| spo2_pct | integer |  |  | Oxygen saturation |
| temperature_f | double precision |  |  | Fahrenheit |
| bmi | double precision |  |  | Body mass index |

### lab_result

Lab results in standard units. 76,723 rows. Source in landing: `lab`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **lab_result_id** (key) | bigint |  |  | Key |
| encounter_id | bigint |  | encounter.encounter_id | Encounter |
| member_id | bigint |  | member.member_id | Member |
| loinc_code | varchar(120) |  | lab_test.loinc_code | Test |
| collected_ts | timestamp |  |  | Collected |
| resulted_ts | timestamp |  |  | Result available |
| result_value | double precision |  |  | Value |
| unit | varchar(120) |  |  | Unit |
| abnormal_flag | varchar(120) |  |  | L, N or H |

## Home health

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
    home_visit ||--o{ evv_visit : visit_id
    worker ||--o{ evv_visit : worker_id
    member ||--o{ evv_visit : member_id
    service_code ||--o{ evv_visit : service_code
```

### care_episode

A course of home care. 1,029 rows. Source in landing: `evv`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **episode_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| facility_id | bigint |  | facility.facility_id | Branch |
| ordering_provider_id | bigint |  | provider.provider_id | Ordering provider |
| referral_encounter_id | bigint | yes | encounter.encounter_id | Hospital stay that led to it |
| discipline | varchar(120) |  |  | RN, PT, HHA, PCA |
| service_code | varchar(120) |  | service_code.service_code | Service |
| start_date | date |  |  | Start |
| end_date | date |  |  | Planned end |
| visits_per_week | integer |  |  | Planned frequency |
| primary_dx | varchar(120) |  | diagnosis_code.icd10_code | Reason for care |

### prior_authorization

Authorization requests and decisions. 1,701 rows. Source in landing: `payer`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **auth_id** (key) | bigint |  |  | Key |
| auth_number | varchar(120) |  |  | Payer's reference |
| member_id | bigint |  | member.member_id | Member |
| payer_id | bigint |  | payer.payer_id | Payer |
| episode_id | bigint | yes | care_episode.episode_id | Home care episode |
| service_code | varchar(120) |  | service_code.service_code | Service |
| requested_ts | timestamp |  |  | Requested |
| decision_ts | timestamp | yes |  | Decided |
| status | varchar(120) |  |  | APPROVED, DENIED, PENDING |
| denial_reason | varchar(120) | yes |  | Why refused |
| start_date | date |  |  | First authorized day |
| end_date | date |  |  | Last authorized day |
| requested_units | integer |  |  | Units asked for |
| approved_units | integer |  |  | Units approved |

### home_visit

Scheduled home visits. 38,257 rows. Source in landing: `evv`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **visit_id** (key) | bigint |  |  | Key |
| episode_id | bigint |  | care_episode.episode_id | Episode |
| member_id | bigint |  | member.member_id | Member |
| worker_id | bigint |  | worker.worker_id | Assigned worker |
| facility_id | bigint |  | facility.facility_id | Branch |
| service_code | varchar(120) |  | service_code.service_code | Service |
| auth_id | bigint | yes | prior_authorization.auth_id | Authorization covering the day |
| scheduled_start_ts | timestamp |  |  | Planned start |
| scheduled_end_ts | timestamp |  |  | Planned end |
| status | varchar(120) |  |  | COMPLETED, MISSED, CANCELLED, SCHEDULED |
| cancel_reason | varchar(120) | yes |  | Reason |

### evv_visit

Electronic visit verification: the six Cures Act elements plus audit fields. 35,306 rows. Source in landing: `evv`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **evv_id** (key) | bigint |  |  | Key |
| visit_id | bigint |  | home_visit.visit_id | Visit (one EVV record per completed visit) |
| worker_id | bigint |  | worker.worker_id | Who gave care |
| member_id | bigint |  | member.member_id | Who received it |
| service_code | varchar(120) |  | service_code.service_code | Type of service |
| service_date | date |  |  | Date |
| clock_in_ts | timestamp |  |  | Start |
| clock_out_ts | timestamp |  |  | End |
| clock_in_latitude | double precision |  |  | Location |
| clock_in_longitude | double precision |  |  | Location |
| distance_from_home_m | integer |  |  | Metres from the member's home |
| capture_method | varchar(120) |  |  | MOBILE, TELEPHONY, FIXED_DEVICE |
| is_manual_edit | boolean |  |  | Times were corrected by hand |
| exception_code | varchar(120) | yes |  | LATE_IN, SHORT_VISIT, LOCATION, MISSED_OUT |
| is_verified | boolean |  |  | Accepted as compliant |
| billable_units | integer |  |  | 15-minute units (8-minute rule) or 1 per skilled visit |

## Device

```mermaid
erDiagram
    device_model ||--o{ device : device_model_id
    facility ||--o{ device : facility_id
    device ||--o{ device_assignment : device_id
    member ||--o{ device_assignment : member_id
    provider ||--o{ device_assignment : ordering_provider_id
    device ||--o{ device_usage_weekly : device_id
    device ||--o{ device_maintenance : device_id
    device_assignment ||--o{ remote_reading : assignment_id
    member ||--o{ remote_reading : member_id
```

### device

Individual devices. 202 rows. Source in landing: `assets`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **device_id** (key) | bigint |  |  | Key |
| device_model_id | bigint |  | device_model.device_model_id | Model |
| facility_id | bigint |  | facility.facility_id | Owner |
| serial_number | varchar(120) |  |  | Serial number |
| purchase_date | date |  |  | Bought |
| status | varchar(120) |  |  | ACTIVE or RETIRED |
| retired_date | date | yes |  | Retired |

### device_assignment

Home equipment lent to a member. 316 rows. Source in landing: `assets`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **assignment_id** (key) | bigint |  |  | Key |
| device_id | bigint |  | device.device_id | Device |
| member_id | bigint |  | member.member_id | Member |
| ordering_provider_id | bigint |  | provider.provider_id | Ordered by |
| start_date | date |  |  | Delivered |
| end_date | date |  |  | Planned return |

### device_usage_weekly

Weekly device telemetry summary. 28,493 rows. Source in landing: `assets`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **usage_id** (key) | bigint |  |  | Key |
| device_id | bigint |  | device.device_id | Device |
| week_start | date |  |  | Monday |
| usage_hours | double precision |  |  | Hours used |
| error_count | integer |  |  | Errors logged |
| battery_health_pct | double precision |  |  | Battery health |

### device_maintenance

Planned service and repairs. 688 rows. Source in landing: `assets`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **maintenance_id** (key) | bigint |  |  | Key |
| device_id | bigint |  | device.device_id | Device |
| maintenance_date | date |  |  | Date |
| maintenance_type | varchar(120) |  |  | PREVENTIVE or CORRECTIVE |
| failure_code | varchar(120) | yes |  | Fault found |
| cost | decimal(12,2) |  |  | Cost |
| downtime_hours | double precision |  |  | Time out of use |

### remote_reading

Home blood pressure and oxygen readings. 24,692 rows. Source in landing: `iot`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **reading_id** (key) | bigint |  |  | Key |
| assignment_id | bigint |  | device_assignment.assignment_id | Device loan |
| member_id | bigint |  | member.member_id | Member |
| reading_ts | timestamp |  |  | Time |
| systolic_bp | integer |  |  | mmHg |
| diastolic_bp | integer |  |  | mmHg |
| heart_rate | integer |  |  | Beats per minute |
| spo2_pct | integer |  |  | Oxygen saturation |

## Revenue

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
    claim |o--o{ claim : original_claim_id
    diagnosis_code ||--o{ claim : primary_dx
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
    claim_line ||--o{ remittance_line : claim_line_id
    denial_code |o--o{ remittance_line : carc_code
    member ||--o{ patient_statement : member_id
    claim |o--o{ patient_statement : claim_id
    encounter |o--o{ patient_statement : encounter_id
    patient_statement ||--o{ patient_payment : statement_id
```

### claim

Claims sent to payers. 33,048 rows. Source in landing: `clearinghouse`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **claim_id** (key) | bigint |  |  | Key |
| claim_number | varchar(120) |  |  | External number |
| client_id | bigint |  | client.client_id | Tenant |
| member_id | bigint |  | member.member_id | Member |
| payer_id | bigint |  | payer.payer_id | Payer billed |
| eligibility_id | bigint |  | eligibility.eligibility_id | Coverage billed |
| facility_id | bigint |  | facility.facility_id | Billing facility |
| provider_id | bigint |  | provider.provider_id | Rendering or ordering provider |
| claim_type | varchar(120) |  |  | PROFESSIONAL, INSTITUTIONAL, HOME_HEALTH, DME |
| encounter_id | bigint | yes | encounter.encounter_id | Source encounter |
| episode_id | bigint | yes | care_episode.episode_id | Source home care episode |
| frequency_code | varchar(120) |  |  | 1 original, 7 replacement |
| original_claim_id | bigint | yes | claim.claim_id | Claim being replaced |
| service_from | date |  |  | First service day |
| service_to | date |  |  | Last service day |
| primary_dx | varchar(120) |  | diagnosis_code.icd10_code | Diagnosis billed |
| missing_field_count | integer |  |  | Required fields left blank |
| billed_amount | decimal(12,2) |  |  | Total charge |
| submission_ts | timestamp |  |  | Sent. This is the prediction time for denial models |
| payer_received_ts | timestamp |  |  | Received by payer |
| claim_status | varchar(120) |  |  | PENDING, PAID, PARTIAL, DENIED |

### claim_line

Services on a claim. 84,003 rows. Source in landing: `clearinghouse`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **claim_line_id** (key) | bigint |  |  | Key |
| claim_id | bigint |  | claim.claim_id | Claim |
| line_number | integer |  |  | Line |
| service_code | varchar(120) |  | service_code.service_code | Service |
| service_date | date |  |  | Service day |
| units | integer |  |  | Units |
| billed_amount | decimal(12,2) |  |  | Charge |
| auth_id | bigint | yes | prior_authorization.auth_id | Authorization billed |
| visit_id | bigint | yes | home_visit.visit_id | Source home visit |
| encounter_service_id | bigint | yes | encounter_service.encounter_service_id | Source service |
| assignment_id | bigint | yes | device_assignment.assignment_id | Source device loan |

### remittance

Payment batches from payers (835 style). 6,703 rows. Source in landing: `payer`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **remittance_id** (key) | bigint |  |  | Key |
| client_id | bigint |  | client.client_id | Paid to |
| payer_id | bigint |  | payer.payer_id | Paid by |
| payment_date | date |  |  | Payment date |
| received_ts | timestamp |  |  | When we received it |
| trace_number | varchar(120) |  |  | Payment reference |
| total_paid | decimal(12,2) |  |  | Sum of its lines |

### remittance_line

Payer decision for each claim line. 81,987 rows. Source in landing: `payer`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **remittance_line_id** (key) | bigint |  |  | Key |
| remittance_id | bigint |  | remittance.remittance_id | Batch |
| claim_id | bigint |  | claim.claim_id | Claim |
| claim_line_id | bigint |  | claim_line.claim_line_id | Claim line (decided once) |
| line_status | varchar(120) |  |  | PAID or DENIED |
| billed_amount | decimal(12,2) |  |  | Charge |
| allowed_amount | decimal(12,2) |  |  | Contract amount |
| contractual_adjustment | decimal(12,2) |  |  | Written off under contract |
| patient_responsibility | decimal(12,2) |  |  | Owed by patient |
| paid_amount | decimal(12,2) |  |  | Paid by payer |
| denied_amount | decimal(12,2) |  |  | Refused |
| carc_code | varchar(120) | yes | denial_code.carc_code | Denial reason |

### patient_statement

Bills sent to patients. 17,203 rows. Source in landing: `billing`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **statement_id** (key) | bigint |  |  | Key |
| member_id | bigint |  | member.member_id | Member |
| claim_id | bigint | yes | claim.claim_id | Insured: source claim |
| encounter_id | bigint | yes | encounter.encounter_id | Uninsured: source encounter |
| statement_date | date |  |  | Date |
| amount_due | decimal(12,2) |  |  | Amount |

### patient_payment

Payments from patients. 13,575 rows. Source in landing: `billing`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **payment_id** (key) | bigint |  |  | Key |
| statement_id | bigint |  | patient_statement.statement_id | Bill |
| payment_date | date |  |  | Date |
| amount | decimal(12,2) |  |  | Amount |
| payment_method | varchar(120) |  |  | CARD, ACH, CHECK, CASH |

## Inventory

```mermaid
erDiagram
    facility ||--o{ supply_usage : facility_id
    item ||--o{ supply_usage : item_id
    home_visit |o--o{ supply_usage : visit_id
    encounter |o--o{ supply_usage : encounter_id
    facility ||--o{ purchase_order : facility_id
    item ||--o{ purchase_order : item_id
    vendor ||--o{ purchase_order : vendor_id
    facility ||--o{ inventory_daily : facility_id
    item ||--o{ inventory_daily : item_id
```

### supply_usage

Supplies used at a visit or encounter. 46,567 rows. Source in landing: `erp`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **usage_id** (key) | bigint |  |  | Key |
| facility_id | bigint |  | facility.facility_id | Stock location |
| item_id | bigint |  | item.item_id | Item |
| usage_date | date |  |  | Date |
| visit_id | bigint | yes | home_visit.visit_id | Home visit |
| encounter_id | bigint | yes | encounter.encounter_id | Encounter |
| quantity | integer |  |  | Units used |

### purchase_order

Orders to suppliers. 2,297 rows. Source in landing: `erp`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **purchase_order_id** (key) | bigint |  |  | Key |
| facility_id | bigint |  | facility.facility_id | Ordered for |
| item_id | bigint |  | item.item_id | Item |
| vendor_id | bigint |  | vendor.vendor_id | Supplier |
| order_date | date |  |  | Ordered |
| expected_date | date |  |  | Promised |
| received_date | date | yes |  | Delivered |
| ordered_quantity | integer |  |  | Ordered |
| received_quantity | integer |  |  | Delivered |
| unit_cost | decimal(12,2) |  |  | Price |
| status | varchar(120) |  |  | OPEN, RECEIVED, SHORT |

### inventory_daily

Daily stock balance per facility and item. 153,360 rows. Source in landing: `erp`.

| Column | Type | Empty allowed | Points to | Meaning |
|---|---|---|---|---|
| **inventory_id** (key) | bigint |  |  | Key |
| facility_id | bigint |  | facility.facility_id | Facility |
| item_id | bigint |  | item.item_id | Item |
| stock_date | date |  |  | Day |
| opening_quantity | integer |  |  | Start of day |
| received_quantity | integer |  |  | Delivered |
| issued_quantity | integer |  |  | Used from stock |
| closing_quantity | integer |  |  | End of day |
| unmet_quantity | integer |  |  | Needed but out of stock (bought locally) |
