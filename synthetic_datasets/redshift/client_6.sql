-- Generated from generator/schema.py by python -m generator.build_docs. Not yet run on Redshift.
-- Everything owned by client 6. Run shared.sql first.
-- Redshift does not enforce keys but trusts them when planning queries, so load only data that passed the checks.
CREATE SCHEMA IF NOT EXISTS client_6_silver;
CREATE SCHEMA IF NOT EXISTS client_6_gold;

CREATE TABLE IF NOT EXISTS client_6_silver.client (
    client_id BIGINT DEFAULT 6 NOT NULL,
    client_name VARCHAR(120) NOT NULL,
    state VARCHAR(120) NOT NULL,
    PRIMARY KEY (client_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS client_6_silver.facility (
    facility_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    facility_name VARCHAR(120) NOT NULL,
    facility_type VARCHAR(120) NOT NULL,
    address_line VARCHAR(120) NOT NULL,
    city VARCHAR(120) NOT NULL,
    state VARCHAR(120) NOT NULL,
    zip_code VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    bed_count INTEGER NOT NULL,
    PRIMARY KEY (facility_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS client_6_silver.provider (
    provider_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    npi VARCHAR(120) NOT NULL,
    first_name VARCHAR(120) NOT NULL,
    last_name VARCHAR(120) NOT NULL,
    credential VARCHAR(120) NOT NULL,
    specialty VARCHAR(120) NOT NULL,
    facility_id BIGINT NOT NULL,
    hire_date DATE NOT NULL,
    PRIMARY KEY (provider_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS client_6_silver.worker (
    worker_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    facility_id BIGINT NOT NULL,
    discipline VARCHAR(120) NOT NULL,
    first_name VARCHAR(120) NOT NULL,
    last_name VARCHAR(120) NOT NULL,
    employment_type VARCHAR(120) NOT NULL,
    hourly_rate DECIMAL(12,2) NOT NULL,
    hire_date DATE NOT NULL,
    termination_date DATE,
    PRIMARY KEY (worker_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.worker_credential (
    credential_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    worker_id BIGINT NOT NULL,
    credential_type VARCHAR(120) NOT NULL,
    issue_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    PRIMARY KEY (credential_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (worker_id) REFERENCES client_6_silver.worker (worker_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.member (
    member_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    mrn VARCHAR(120) NOT NULL,
    first_name VARCHAR(120) NOT NULL,
    last_name VARCHAR(120) NOT NULL,
    birth_date DATE NOT NULL,
    sex VARCHAR(120) NOT NULL,
    race VARCHAR(120) NOT NULL,
    ethnicity VARCHAR(120) NOT NULL,
    address_line VARCHAR(120) NOT NULL,
    city VARCHAR(120) NOT NULL,
    state VARCHAR(120) NOT NULL,
    zip_code VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    phone VARCHAR(120) NOT NULL,
    email VARCHAR(120) NOT NULL,
    ssn VARCHAR(120) NOT NULL,
    primary_facility_id BIGINT NOT NULL,
    primary_provider_id BIGINT NOT NULL,
    death_date DATE,
    created_ts TIMESTAMP NOT NULL,
    PRIMARY KEY (member_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (primary_facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (primary_provider_id) REFERENCES client_6_silver.provider (provider_id)
)
DISTKEY (member_id);

CREATE TABLE IF NOT EXISTS client_6_silver.eligibility (
    eligibility_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    plan_id BIGINT NOT NULL,
    policy_number VARCHAR(120) NOT NULL,
    coverage_order VARCHAR(120) NOT NULL,
    start_date DATE NOT NULL,
    original_end_date DATE NOT NULL,
    end_date DATE NOT NULL,
    termination_reason VARCHAR(120),
    received_ts TIMESTAMP NOT NULL,
    termination_received_ts TIMESTAMP,
    PRIMARY KEY (eligibility_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id),
    FOREIGN KEY (plan_id) REFERENCES shared.plan (plan_id)
)
DISTKEY (member_id)
SORTKEY (start_date);

CREATE TABLE IF NOT EXISTS client_6_silver.member_condition (
    condition_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    icd10_code VARCHAR(120) NOT NULL,
    onset_date DATE NOT NULL,
    PRIMARY KEY (condition_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (icd10_code) REFERENCES shared.diagnosis_code (icd10_code)
)
DISTKEY (member_id);

CREATE TABLE IF NOT EXISTS client_6_silver.appointment (
    appointment_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    provider_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    booked_ts TIMESTAMP NOT NULL,
    appointment_ts TIMESTAMP NOT NULL,
    visit_type VARCHAR(120) NOT NULL,
    reminder_sent BOOLEAN NOT NULL,
    status VARCHAR(120) NOT NULL,
    PRIMARY KEY (appointment_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (provider_id) REFERENCES client_6_silver.provider (provider_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id)
)
DISTKEY (member_id)
SORTKEY (appointment_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.encounter (
    encounter_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    provider_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    appointment_id BIGINT,
    encounter_type VARCHAR(120) NOT NULL,
    start_ts TIMESTAMP NOT NULL,
    end_ts TIMESTAMP,
    primary_dx VARCHAR(120) NOT NULL,
    discharge_disposition VARCHAR(120),
    PRIMARY KEY (encounter_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (provider_id) REFERENCES client_6_silver.provider (provider_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (appointment_id) REFERENCES client_6_silver.appointment (appointment_id),
    FOREIGN KEY (primary_dx) REFERENCES shared.diagnosis_code (icd10_code)
)
DISTKEY (member_id)
SORTKEY (start_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.encounter_diagnosis (
    encounter_diagnosis_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    encounter_id BIGINT NOT NULL,
    sequence_no INTEGER NOT NULL,
    icd10_code VARCHAR(120) NOT NULL,
    PRIMARY KEY (encounter_diagnosis_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (icd10_code) REFERENCES shared.diagnosis_code (icd10_code)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.encounter_service (
    encounter_service_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    encounter_id BIGINT NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    units INTEGER NOT NULL,
    PRIMARY KEY (encounter_service_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.vital_sign (
    vital_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    encounter_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    measured_ts TIMESTAMP NOT NULL,
    systolic_bp INTEGER NOT NULL,
    diastolic_bp INTEGER NOT NULL,
    heart_rate INTEGER NOT NULL,
    spo2_pct INTEGER NOT NULL,
    temperature_f DOUBLE PRECISION NOT NULL,
    bmi DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (vital_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id)
)
DISTKEY (member_id)
SORTKEY (measured_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.lab_result (
    lab_result_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    encounter_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    loinc_code VARCHAR(120) NOT NULL,
    collected_ts TIMESTAMP NOT NULL,
    resulted_ts TIMESTAMP NOT NULL,
    result_value DOUBLE PRECISION NOT NULL,
    unit VARCHAR(120) NOT NULL,
    abnormal_flag VARCHAR(120) NOT NULL,
    PRIMARY KEY (lab_result_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (loinc_code) REFERENCES shared.lab_test (loinc_code)
)
DISTKEY (member_id)
SORTKEY (collected_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.care_episode (
    episode_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    ordering_provider_id BIGINT NOT NULL,
    referral_encounter_id BIGINT,
    discipline VARCHAR(120) NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    visits_per_week INTEGER NOT NULL,
    primary_dx VARCHAR(120) NOT NULL,
    PRIMARY KEY (episode_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (ordering_provider_id) REFERENCES client_6_silver.provider (provider_id),
    FOREIGN KEY (referral_encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code),
    FOREIGN KEY (primary_dx) REFERENCES shared.diagnosis_code (icd10_code)
)
DISTKEY (member_id);

CREATE TABLE IF NOT EXISTS client_6_silver.prior_authorization (
    auth_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    auth_number VARCHAR(120) NOT NULL,
    member_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    episode_id BIGINT,
    service_code VARCHAR(120) NOT NULL,
    requested_ts TIMESTAMP NOT NULL,
    decision_ts TIMESTAMP,
    status VARCHAR(120) NOT NULL,
    denial_reason VARCHAR(120),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    requested_units INTEGER NOT NULL,
    approved_units INTEGER NOT NULL,
    PRIMARY KEY (auth_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id),
    FOREIGN KEY (episode_id) REFERENCES client_6_silver.care_episode (episode_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTKEY (member_id)
SORTKEY (start_date);

CREATE TABLE IF NOT EXISTS client_6_silver.home_visit (
    visit_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    episode_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    worker_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    auth_id BIGINT,
    scheduled_start_ts TIMESTAMP NOT NULL,
    scheduled_end_ts TIMESTAMP NOT NULL,
    status VARCHAR(120) NOT NULL,
    cancel_reason VARCHAR(120),
    PRIMARY KEY (visit_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (episode_id) REFERENCES client_6_silver.care_episode (episode_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (worker_id) REFERENCES client_6_silver.worker (worker_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code),
    FOREIGN KEY (auth_id) REFERENCES client_6_silver.prior_authorization (auth_id)
)
DISTKEY (member_id)
SORTKEY (scheduled_start_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.evv_visit (
    evv_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    visit_id BIGINT NOT NULL,
    worker_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    service_date DATE NOT NULL,
    clock_in_ts TIMESTAMP NOT NULL,
    clock_out_ts TIMESTAMP NOT NULL,
    clock_in_latitude DOUBLE PRECISION NOT NULL,
    clock_in_longitude DOUBLE PRECISION NOT NULL,
    distance_from_home_m INTEGER NOT NULL,
    capture_method VARCHAR(120) NOT NULL,
    is_manual_edit BOOLEAN NOT NULL,
    exception_code VARCHAR(120),
    is_verified BOOLEAN NOT NULL,
    billable_units INTEGER NOT NULL,
    PRIMARY KEY (evv_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (visit_id) REFERENCES client_6_silver.home_visit (visit_id),
    FOREIGN KEY (worker_id) REFERENCES client_6_silver.worker (worker_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTKEY (member_id)
SORTKEY (service_date);

CREATE TABLE IF NOT EXISTS client_6_silver.device (
    device_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    device_model_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    serial_number VARCHAR(120) NOT NULL,
    purchase_date DATE NOT NULL,
    status VARCHAR(120) NOT NULL,
    retired_date DATE,
    PRIMARY KEY (device_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (device_model_id) REFERENCES shared.device_model (device_model_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.device_assignment (
    assignment_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    device_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    ordering_provider_id BIGINT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    PRIMARY KEY (assignment_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (device_id) REFERENCES client_6_silver.device (device_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (ordering_provider_id) REFERENCES client_6_silver.provider (provider_id)
)
DISTKEY (member_id);

CREATE TABLE IF NOT EXISTS client_6_silver.device_usage_weekly (
    usage_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    device_id BIGINT NOT NULL,
    week_start DATE NOT NULL,
    usage_hours DOUBLE PRECISION NOT NULL,
    error_count INTEGER NOT NULL,
    battery_health_pct DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (usage_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (device_id) REFERENCES client_6_silver.device (device_id)
)
DISTSTYLE AUTO
SORTKEY (week_start);

CREATE TABLE IF NOT EXISTS client_6_silver.device_maintenance (
    maintenance_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    device_id BIGINT NOT NULL,
    maintenance_date DATE NOT NULL,
    maintenance_type VARCHAR(120) NOT NULL,
    failure_code VARCHAR(120),
    cost DECIMAL(12,2) NOT NULL,
    downtime_hours DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (maintenance_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (device_id) REFERENCES client_6_silver.device (device_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.remote_reading (
    reading_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    assignment_id BIGINT NOT NULL,
    member_id BIGINT NOT NULL,
    reading_ts TIMESTAMP NOT NULL,
    systolic_bp INTEGER NOT NULL,
    diastolic_bp INTEGER NOT NULL,
    heart_rate INTEGER NOT NULL,
    spo2_pct INTEGER NOT NULL,
    PRIMARY KEY (reading_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (assignment_id) REFERENCES client_6_silver.device_assignment (assignment_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id)
)
DISTKEY (member_id)
SORTKEY (reading_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.claim (
    claim_id BIGINT NOT NULL,
    claim_number VARCHAR(120) NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    eligibility_id BIGINT NOT NULL,
    facility_id BIGINT NOT NULL,
    provider_id BIGINT NOT NULL,
    claim_type VARCHAR(120) NOT NULL,
    encounter_id BIGINT,
    episode_id BIGINT,
    frequency_code VARCHAR(120) NOT NULL,
    original_claim_id BIGINT,
    service_from DATE NOT NULL,
    service_to DATE NOT NULL,
    primary_dx VARCHAR(120) NOT NULL,
    missing_field_count INTEGER NOT NULL,
    billed_amount DECIMAL(12,2) NOT NULL,
    submission_ts TIMESTAMP NOT NULL,
    payer_received_ts TIMESTAMP NOT NULL,
    claim_status VARCHAR(120) NOT NULL,
    PRIMARY KEY (claim_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id),
    FOREIGN KEY (eligibility_id) REFERENCES client_6_silver.eligibility (eligibility_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (provider_id) REFERENCES client_6_silver.provider (provider_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id),
    FOREIGN KEY (episode_id) REFERENCES client_6_silver.care_episode (episode_id),
    FOREIGN KEY (primary_dx) REFERENCES shared.diagnosis_code (icd10_code)
)
DISTKEY (claim_id)
SORTKEY (submission_ts);

CREATE TABLE IF NOT EXISTS client_6_silver.claim_line (
    claim_line_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    claim_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    service_date DATE NOT NULL,
    units INTEGER NOT NULL,
    billed_amount DECIMAL(12,2) NOT NULL,
    auth_id BIGINT,
    visit_id BIGINT,
    encounter_service_id BIGINT,
    assignment_id BIGINT,
    PRIMARY KEY (claim_line_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (claim_id) REFERENCES client_6_silver.claim (claim_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code),
    FOREIGN KEY (auth_id) REFERENCES client_6_silver.prior_authorization (auth_id),
    FOREIGN KEY (visit_id) REFERENCES client_6_silver.home_visit (visit_id),
    FOREIGN KEY (encounter_service_id) REFERENCES client_6_silver.encounter_service (encounter_service_id),
    FOREIGN KEY (assignment_id) REFERENCES client_6_silver.device_assignment (assignment_id)
)
DISTKEY (claim_id)
SORTKEY (service_date);

CREATE TABLE IF NOT EXISTS client_6_silver.remittance (
    remittance_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    payer_id BIGINT NOT NULL,
    payment_date DATE NOT NULL,
    received_ts TIMESTAMP NOT NULL,
    trace_number VARCHAR(120) NOT NULL,
    total_paid DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (remittance_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id)
)
DISTSTYLE AUTO
SORTKEY (payment_date);

CREATE TABLE IF NOT EXISTS client_6_silver.remittance_line (
    remittance_line_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    remittance_id BIGINT NOT NULL,
    claim_id BIGINT NOT NULL,
    claim_line_id BIGINT NOT NULL,
    line_status VARCHAR(120) NOT NULL,
    billed_amount DECIMAL(12,2) NOT NULL,
    allowed_amount DECIMAL(12,2) NOT NULL,
    contractual_adjustment DECIMAL(12,2) NOT NULL,
    patient_responsibility DECIMAL(12,2) NOT NULL,
    paid_amount DECIMAL(12,2) NOT NULL,
    denied_amount DECIMAL(12,2) NOT NULL,
    carc_code VARCHAR(120),
    PRIMARY KEY (remittance_line_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (remittance_id) REFERENCES client_6_silver.remittance (remittance_id),
    FOREIGN KEY (claim_id) REFERENCES client_6_silver.claim (claim_id),
    FOREIGN KEY (claim_line_id) REFERENCES client_6_silver.claim_line (claim_line_id),
    FOREIGN KEY (carc_code) REFERENCES shared.denial_code (carc_code)
)
DISTKEY (claim_id);

CREATE TABLE IF NOT EXISTS client_6_silver.patient_statement (
    statement_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    member_id BIGINT NOT NULL,
    claim_id BIGINT,
    encounter_id BIGINT,
    statement_date DATE NOT NULL,
    amount_due DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (statement_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (member_id) REFERENCES client_6_silver.member (member_id),
    FOREIGN KEY (claim_id) REFERENCES client_6_silver.claim (claim_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id)
)
DISTKEY (member_id);

CREATE TABLE IF NOT EXISTS client_6_silver.patient_payment (
    payment_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    statement_id BIGINT NOT NULL,
    payment_date DATE NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    payment_method VARCHAR(120) NOT NULL,
    PRIMARY KEY (payment_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (statement_id) REFERENCES client_6_silver.patient_statement (statement_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.supply_usage (
    usage_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    facility_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    usage_date DATE NOT NULL,
    visit_id BIGINT,
    encounter_id BIGINT,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (usage_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (item_id) REFERENCES shared.item (item_id),
    FOREIGN KEY (visit_id) REFERENCES client_6_silver.home_visit (visit_id),
    FOREIGN KEY (encounter_id) REFERENCES client_6_silver.encounter (encounter_id)
)
DISTSTYLE AUTO
SORTKEY (usage_date);

CREATE TABLE IF NOT EXISTS client_6_silver.purchase_order (
    purchase_order_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    facility_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    vendor_id BIGINT NOT NULL,
    order_date DATE NOT NULL,
    expected_date DATE NOT NULL,
    received_date DATE,
    ordered_quantity INTEGER NOT NULL,
    received_quantity INTEGER NOT NULL,
    unit_cost DECIMAL(12,2) NOT NULL,
    status VARCHAR(120) NOT NULL,
    PRIMARY KEY (purchase_order_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (item_id) REFERENCES shared.item (item_id),
    FOREIGN KEY (vendor_id) REFERENCES shared.vendor (vendor_id)
)
DISTSTYLE AUTO;

CREATE TABLE IF NOT EXISTS client_6_silver.inventory_daily (
    inventory_id BIGINT NOT NULL,
    client_id BIGINT DEFAULT 6 NOT NULL,
    facility_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    stock_date DATE NOT NULL,
    opening_quantity INTEGER NOT NULL,
    received_quantity INTEGER NOT NULL,
    issued_quantity INTEGER NOT NULL,
    closing_quantity INTEGER NOT NULL,
    unmet_quantity INTEGER NOT NULL,
    PRIMARY KEY (inventory_id),
    FOREIGN KEY (client_id) REFERENCES client_6_silver.client (client_id),
    FOREIGN KEY (facility_id) REFERENCES client_6_silver.facility (facility_id),
    FOREIGN KEY (item_id) REFERENCES shared.item (item_id)
)
DISTSTYLE AUTO
SORTKEY (stock_date);
