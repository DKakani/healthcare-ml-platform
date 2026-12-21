"""Single source of truth for every table: columns, types, keys and meaning.

Line format:  name type [null] [->table.column] | description
The first column of each table is its primary key.
Types: id int money num str date ts bool
"""
RAW = {}
RAW["payer"] = ("reference", "Insurers. Commercial and managed-care names are fictional.", """
payer_id id | Key
payer_name str | Name
payer_type str | MEDICARE_FFS, MEDICARE_ADV, MEDICAID_FFS, MEDICAID_MCO, COMMERCIAL
timely_filing_days int | Days after service that a claim may be filed
avg_adjudication_days int | Typical days from receipt to payment
requires_evv bool | Rejects home visits without verified EVV""")
RAW["plan"] = ("reference", "Products sold by a payer", """
plan_id id | Key
payer_id id ->payer.payer_id | Payer
plan_name str | Name
plan_type str | FFS, HMO, PPO, HDHP
coinsurance_pct num | Share of the allowed amount owed by the patient""")
RAW["diagnosis_code"] = ("reference", "ICD-10-CM codes in use", """
icd10_code str | Key
description str | Short description
category str | Clinical group
is_chronic bool | Long-term condition""")
RAW["service_code"] = ("reference", "Billable services (CPT, HCPCS, revenue codes) with our own short descriptions", """
service_code str | Key
code_system str | CPT, HCPCS or REV
description str | Short description
category str | EM, LAB, IMAGING, PROCEDURE, INPATIENT, HOME_SKILLED, HOME_PERSONAL, DME
unit_minutes int null | Minutes per unit for timed services
base_rate money | Reference price per unit""")
RAW["payer_service_rule"] = ("reference", "Whether a payer needs prior authorization for a service", """
rule_id id | Key
payer_id id ->payer.payer_id | Payer
service_code str ->service_code.service_code | Service
requires_auth bool | Prior authorization needed""")
RAW["fee_schedule"] = ("reference", "Contracted price per unit, by calendar year", """
fee_id id | Key
payer_id id ->payer.payer_id | Payer
service_code str ->service_code.service_code | Service
effective_date date | First day
end_date date | Last day
allowed_rate money | Allowed amount per unit""")
RAW["denial_code"] = ("reference", "Claim adjustment reason codes in use", """
carc_code str | Key
description str | Plain-English meaning
category str | Root-cause group
is_correctable bool | Can usually be fixed and resubmitted""")
RAW["lab_test"] = ("reference", "Lab tests", """
loinc_code str | Key
test_name str | Name
unit str | Standard unit
ref_low num null | Lower normal limit
ref_high num null | Upper normal limit""")
RAW["vendor"] = ("reference", "Suppliers (fictional)", """
vendor_id id | Key
vendor_name str | Name
vendor_type str | Supply type
avg_lead_time_days int | Usual delivery time
on_time_rate num | Share of orders delivered on time""")
RAW["item"] = ("reference", "Stocked supplies", """
item_id id | Key
item_name str | Name
item_category str | Group
unit_of_measure str | Unit
unit_cost money | Cost per unit
vendor_id id ->vendor.vendor_id | Usual supplier""")
RAW["device_model"] = ("reference", "Medical device models (manufacturers are fictional)", """
device_model_id id | Key
device_type str | Type
manufacturer str | Maker
model_number str | Model
expected_life_years int | Design life
maintenance_interval_days int | Planned service interval
service_code str null ->service_code.service_code | Rental code for home equipment""")
RAW["client"] = ("organization", "Tenant: a provider organization using the platform", """
client_id id | Key
client_name str | Name (fictional)
state str | State""")
RAW["facility"] = ("organization", "Hospitals, clinics and home health branches", """
facility_id id | Key
client_id id ->client.client_id | Owner
facility_name str | Name
facility_type str | HOSPITAL, CLINIC, HOME_HEALTH
address_line str | Street (fictional)
city str | City
state str | State
zip_code str | ZIP
latitude num | Latitude
longitude num | Longitude
bed_count int | Licensed beds""")
RAW["provider"] = ("organization", "Physicians and advanced practitioners", """
provider_id id | Key
npi str | Ten digits starting with 9, so never a real NPI
first_name str | First name
last_name str | Last name
credential str | MD, DO, NP, PA
specialty str | Specialty
facility_id id ->facility.facility_id | Home facility
hire_date date | Start date""")
RAW["worker"] = ("organization", "Home health field staff", """
worker_id id | Key
facility_id id ->facility.facility_id | Home health branch
discipline str | RN, PT, HHA, PCA
first_name str | First name
last_name str | Last name
employment_type str | FULL_TIME, PART_TIME, PER_DIEM
hourly_rate money | Pay rate
hire_date date | Start date
termination_date date null | Leaving date""")
RAW["worker_credential"] = ("organization", "Licences and certificates, one row per renewal", """
credential_id id | Key
worker_id id ->worker.worker_id | Worker
credential_type str | Licence type
issue_date date | Issued
expiry_date date | Expires""")
RAW["member"] = ("member", "Patients. Identity fields are invented and use reserved ranges.", """
member_id id | Key
client_id id ->client.client_id | Tenant
mrn str | Medical record number
first_name str | First name
last_name str | Last name
birth_date date | Date of birth
sex str | F or M
race str | Race
ethnicity str | Ethnicity
address_line str | Street (fictional)
city str | City
state str | State
zip_code str | ZIP
latitude num | Home latitude
longitude num | Home longitude
phone str | 555-01xx number
email str | example.com address
ssn str | Starts with 9, so never a real SSN
primary_facility_id id ->facility.facility_id | Usual clinic
primary_provider_id id ->provider.provider_id | Usual provider
death_date date null | Date of death
created_ts ts | Registered""")
RAW["eligibility"] = ("member", "Coverage periods with what was known and when", """
eligibility_id id | Key
member_id id ->member.member_id | Member
payer_id id ->payer.payer_id | Payer
plan_id id ->plan.plan_id | Plan
policy_number str | Member's policy number
coverage_order str | PRIMARY or SECONDARY
start_date date | First covered day
original_end_date date | End date as first reported
end_date date | Final end date, after any termination
termination_reason str null | Why coverage ended early
received_ts ts | When the period was first known
termination_received_ts ts null | When the early end was known. Later than end_date means retroactive""")
RAW["member_condition"] = ("member", "Long-term conditions", """
condition_id id | Key
member_id id ->member.member_id | Member
icd10_code str ->diagnosis_code.icd10_code | Condition
onset_date date | First recorded""")
RAW["appointment"] = ("clinical", "Clinic bookings, including future ones", """
appointment_id id | Key
member_id id ->member.member_id | Member
provider_id id ->provider.provider_id | Provider
facility_id id ->facility.facility_id | Clinic
booked_ts ts | When booked
appointment_ts ts | Scheduled time
visit_type str | OFFICE or TELEHEALTH
reminder_sent bool | Reminder sent
status str | COMPLETED, NO_SHOW, CANCELLED, SCHEDULED""")
RAW["encounter"] = ("clinical", "Care that took place", """
encounter_id id | Key
member_id id ->member.member_id | Member
provider_id id ->provider.provider_id | Provider
facility_id id ->facility.facility_id | Facility
appointment_id id null ->appointment.appointment_id | Booking, if any
encounter_type str | OFFICE, TELEHEALTH, URGENT, EMERGENCY, INPATIENT
start_ts ts | Start
end_ts ts null | End. Empty while still admitted
primary_dx str ->diagnosis_code.icd10_code | Main diagnosis
discharge_disposition str null | Inpatient outcome""")
RAW["encounter_diagnosis"] = ("clinical", "All diagnoses for an encounter", """
encounter_diagnosis_id id | Key
encounter_id id ->encounter.encounter_id | Encounter
sequence_no int | 1 is primary
icd10_code str ->diagnosis_code.icd10_code | Diagnosis""")
RAW["encounter_service"] = ("clinical", "Services performed. Each becomes a claim line if billable", """
encounter_service_id id | Key
encounter_id id ->encounter.encounter_id | Encounter
service_code str ->service_code.service_code | Service
units int | Units""")
RAW["vital_sign"] = ("clinical", "Vitals taken at an encounter", """
vital_id id | Key
encounter_id id ->encounter.encounter_id | Encounter
member_id id ->member.member_id | Member
measured_ts ts | Time
systolic_bp int | mmHg
diastolic_bp int | mmHg
heart_rate int | Beats per minute
spo2_pct int | Oxygen saturation
temperature_f num | Fahrenheit
bmi num | Body mass index""")
RAW["lab_result"] = ("clinical", "Lab results in standard units", """
lab_result_id id | Key
encounter_id id ->encounter.encounter_id | Encounter
member_id id ->member.member_id | Member
loinc_code str ->lab_test.loinc_code | Test
collected_ts ts | Collected
resulted_ts ts | Result available
result_value num | Value
unit str | Unit
abnormal_flag str | L, N or H""")
RAW["care_episode"] = ("home_health", "A course of home care", """
episode_id id | Key
member_id id ->member.member_id | Member
facility_id id ->facility.facility_id | Branch
ordering_provider_id id ->provider.provider_id | Ordering provider
referral_encounter_id id null ->encounter.encounter_id | Hospital stay that led to it
discipline str | RN, PT, HHA, PCA
service_code str ->service_code.service_code | Service
start_date date | Start
end_date date | Planned end
visits_per_week int | Planned frequency
primary_dx str ->diagnosis_code.icd10_code | Reason for care""")
RAW["prior_authorization"] = ("home_health", "Authorization requests and decisions", """
auth_id id | Key
auth_number str | Payer's reference
member_id id ->member.member_id | Member
payer_id id ->payer.payer_id | Payer
episode_id id null ->care_episode.episode_id | Home care episode
service_code str ->service_code.service_code | Service
requested_ts ts | Requested
decision_ts ts null | Decided
status str | APPROVED, DENIED, PENDING
denial_reason str null | Why refused
start_date date | First authorized day
end_date date | Last authorized day
requested_units int | Units asked for
approved_units int | Units approved""")
RAW["home_visit"] = ("home_health", "Scheduled home visits", """
visit_id id | Key
episode_id id ->care_episode.episode_id | Episode
member_id id ->member.member_id | Member
worker_id id ->worker.worker_id | Assigned worker
facility_id id ->facility.facility_id | Branch
service_code str ->service_code.service_code | Service
auth_id id null ->prior_authorization.auth_id | Authorization covering the day
scheduled_start_ts ts | Planned start
scheduled_end_ts ts | Planned end
status str | COMPLETED, MISSED, CANCELLED, SCHEDULED
cancel_reason str null | Reason""")
RAW["evv_visit"] = ("home_health", "Electronic visit verification: the six Cures Act elements plus audit fields", """
evv_id id | Key
visit_id id ->home_visit.visit_id | Visit (one EVV record per completed visit)
worker_id id ->worker.worker_id | Who gave care
member_id id ->member.member_id | Who received it
service_code str ->service_code.service_code | Type of service
service_date date | Date
clock_in_ts ts | Start
clock_out_ts ts | End
clock_in_latitude num | Location
clock_in_longitude num | Location
distance_from_home_m int | Metres from the member's home
capture_method str | MOBILE, TELEPHONY, FIXED_DEVICE
is_manual_edit bool | Times were corrected by hand
exception_code str null | LATE_IN, SHORT_VISIT, LOCATION, MISSED_OUT
is_verified bool | Accepted as compliant
billable_units int | 15-minute units (8-minute rule) or 1 per skilled visit""")
RAW["device"] = ("device", "Individual devices", """
device_id id | Key
device_model_id id ->device_model.device_model_id | Model
facility_id id ->facility.facility_id | Owner
serial_number str | Serial number
purchase_date date | Bought
status str | ACTIVE or RETIRED
retired_date date null | Retired""")
RAW["device_assignment"] = ("device", "Home equipment lent to a member", """
assignment_id id | Key
device_id id ->device.device_id | Device
member_id id ->member.member_id | Member
ordering_provider_id id ->provider.provider_id | Ordered by
start_date date | Delivered
end_date date | Planned return""")
RAW["device_usage_weekly"] = ("device", "Weekly device telemetry summary", """
usage_id id | Key
device_id id ->device.device_id | Device
week_start date | Monday
usage_hours num | Hours used
error_count int | Errors logged
battery_health_pct num | Battery health""")
RAW["device_maintenance"] = ("device", "Planned service and repairs", """
maintenance_id id | Key
device_id id ->device.device_id | Device
maintenance_date date | Date
maintenance_type str | PREVENTIVE or CORRECTIVE
failure_code str null | Fault found
cost money | Cost
downtime_hours num | Time out of use""")
RAW["remote_reading"] = ("device", "Home blood pressure and oxygen readings", """
reading_id id | Key
assignment_id id ->device_assignment.assignment_id | Device loan
member_id id ->member.member_id | Member
reading_ts ts | Time
systolic_bp int | mmHg
diastolic_bp int | mmHg
heart_rate int | Beats per minute
spo2_pct int | Oxygen saturation""")
RAW["claim"] = ("revenue", "Claims sent to payers", """
claim_id id | Key
claim_number str | External number
client_id id ->client.client_id | Tenant
member_id id ->member.member_id | Member
payer_id id ->payer.payer_id | Payer billed
eligibility_id id ->eligibility.eligibility_id | Coverage billed
facility_id id ->facility.facility_id | Billing facility
provider_id id ->provider.provider_id | Rendering or ordering provider
claim_type str | PROFESSIONAL, INSTITUTIONAL, HOME_HEALTH, DME
encounter_id id null ->encounter.encounter_id | Source encounter
episode_id id null ->care_episode.episode_id | Source home care episode
frequency_code str | 1 original, 7 replacement
original_claim_id id null ->claim.claim_id | Claim being replaced
service_from date | First service day
service_to date | Last service day
primary_dx str ->diagnosis_code.icd10_code | Diagnosis billed
missing_field_count int | Required fields left blank
billed_amount money | Total charge
submission_ts ts | Sent. This is the prediction time for denial models
payer_received_ts ts | Received by payer
claim_status str | PENDING, PAID, PARTIAL, DENIED""")
RAW["claim_line"] = ("revenue", "Services on a claim", """
claim_line_id id | Key
claim_id id ->claim.claim_id | Claim
line_number int | Line
service_code str ->service_code.service_code | Service
service_date date | Service day
units int | Units
billed_amount money | Charge
auth_id id null ->prior_authorization.auth_id | Authorization billed
visit_id id null ->home_visit.visit_id | Source home visit
encounter_service_id id null ->encounter_service.encounter_service_id | Source service
assignment_id id null ->device_assignment.assignment_id | Source device loan""")
RAW["remittance"] = ("revenue", "Payment batches from payers (835 style)", """
remittance_id id | Key
client_id id ->client.client_id | Paid to
payer_id id ->payer.payer_id | Paid by
payment_date date | Payment date
received_ts ts | When we received it
trace_number str | Payment reference
total_paid money | Sum of its lines""")
RAW["remittance_line"] = ("revenue", "Payer decision for each claim line", """
remittance_line_id id | Key
remittance_id id ->remittance.remittance_id | Batch
claim_id id ->claim.claim_id | Claim
claim_line_id id ->claim_line.claim_line_id | Claim line (decided once)
line_status str | PAID or DENIED
billed_amount money | Charge
allowed_amount money | Contract amount
contractual_adjustment money | Written off under contract
patient_responsibility money | Owed by patient
paid_amount money | Paid by payer
denied_amount money | Refused
carc_code str null ->denial_code.carc_code | Denial reason""")
RAW["patient_statement"] = ("revenue", "Bills sent to patients", """
statement_id id | Key
member_id id ->member.member_id | Member
claim_id id null ->claim.claim_id | Insured: source claim
encounter_id id null ->encounter.encounter_id | Uninsured: source encounter
statement_date date | Date
amount_due money | Amount""")
RAW["patient_payment"] = ("revenue", "Payments from patients", """
payment_id id | Key
statement_id id ->patient_statement.statement_id | Bill
payment_date date | Date
amount money | Amount
payment_method str | CARD, ACH, CHECK, CASH""")
RAW["supply_usage"] = ("inventory", "Supplies used at a visit or encounter", """
usage_id id | Key
facility_id id ->facility.facility_id | Stock location
item_id id ->item.item_id | Item
usage_date date | Date
visit_id id null ->home_visit.visit_id | Home visit
encounter_id id null ->encounter.encounter_id | Encounter
quantity int | Units used""")
RAW["purchase_order"] = ("inventory", "Orders to suppliers", """
purchase_order_id id | Key
facility_id id ->facility.facility_id | Ordered for
item_id id ->item.item_id | Item
vendor_id id ->vendor.vendor_id | Supplier
order_date date | Ordered
expected_date date | Promised
received_date date null | Delivered
ordered_quantity int | Ordered
received_quantity int | Delivered
unit_cost money | Price
status str | OPEN, RECEIVED, SHORT""")
RAW["inventory_daily"] = ("inventory", "Daily stock balance per facility and item", """
inventory_id id | Key
facility_id id ->facility.facility_id | Facility
item_id id ->item.item_id | Item
stock_date date | Day
opening_quantity int | Start of day
received_quantity int | Delivered
issued_quantity int | Used from stock
closing_quantity int | End of day
unmet_quantity int | Needed but out of stock (bought locally)""")

TABLES = {}
for _t, (_d, _desc, _cols) in RAW.items():
    cols = []
    for line in _cols.strip().splitlines():
        left, desc = line.split("|", 1)
        p = left.split()
        fk = next((x[2:] for x in p if x.startswith("->")), None)
        cols.append(dict(name=p[0], type=p[1], null="null" in p[2:], fk=tuple(fk.split(".")) if fk else None, desc=desc.strip()))
    TABLES[_t] = dict(domain=_d, desc=_desc, cols=cols, pk=cols[0]["name"])
REFERENCE = [t for t, d in TABLES.items() if d["domain"] == "reference"] + ["client"]
