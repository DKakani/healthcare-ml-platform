-- Generated from generator/schema.py by python -m generator.build_docs. Not yet run on Redshift.
-- Codes, payers and items used by every client. Run this first.
-- Redshift does not enforce keys but trusts them when planning queries, so load only data that passed the checks.
CREATE SCHEMA IF NOT EXISTS shared;

CREATE TABLE IF NOT EXISTS shared.payer (
    payer_id BIGINT NOT NULL,
    payer_name VARCHAR(120) NOT NULL,
    payer_type VARCHAR(120) NOT NULL,
    timely_filing_days INTEGER NOT NULL,
    avg_adjudication_days INTEGER NOT NULL,
    requires_evv BOOLEAN NOT NULL,
    PRIMARY KEY (payer_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.plan (
    plan_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    plan_name VARCHAR(120) NOT NULL,
    plan_type VARCHAR(120) NOT NULL,
    coinsurance_pct DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (plan_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.diagnosis_code (
    icd10_code VARCHAR(120) NOT NULL,
    description VARCHAR(120) NOT NULL,
    category VARCHAR(120) NOT NULL,
    is_chronic BOOLEAN NOT NULL,
    PRIMARY KEY (icd10_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.service_code (
    service_code VARCHAR(120) NOT NULL,
    code_system VARCHAR(120) NOT NULL,
    description VARCHAR(120) NOT NULL,
    category VARCHAR(120) NOT NULL,
    unit_minutes INTEGER,
    base_rate DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (service_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.payer_service_rule (
    rule_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    requires_auth BOOLEAN NOT NULL,
    PRIMARY KEY (rule_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.fee_schedule (
    fee_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    service_code VARCHAR(120) NOT NULL,
    effective_date DATE NOT NULL,
    end_date DATE NOT NULL,
    allowed_rate DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (fee_id),
    FOREIGN KEY (payer_id) REFERENCES shared.payer (payer_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.denial_code (
    carc_code VARCHAR(120) NOT NULL,
    description VARCHAR(120) NOT NULL,
    category VARCHAR(120) NOT NULL,
    is_correctable BOOLEAN NOT NULL,
    PRIMARY KEY (carc_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.lab_test (
    loinc_code VARCHAR(120) NOT NULL,
    test_name VARCHAR(120) NOT NULL,
    unit VARCHAR(120) NOT NULL,
    ref_low DOUBLE PRECISION,
    ref_high DOUBLE PRECISION,
    PRIMARY KEY (loinc_code)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.vendor (
    vendor_id BIGINT NOT NULL,
    vendor_name VARCHAR(120) NOT NULL,
    vendor_type VARCHAR(120) NOT NULL,
    avg_lead_time_days INTEGER NOT NULL,
    on_time_rate DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (vendor_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.item (
    item_id BIGINT NOT NULL,
    item_name VARCHAR(120) NOT NULL,
    item_category VARCHAR(120) NOT NULL,
    unit_of_measure VARCHAR(120) NOT NULL,
    unit_cost DECIMAL(12,2) NOT NULL,
    vendor_id BIGINT NOT NULL,
    PRIMARY KEY (item_id),
    FOREIGN KEY (vendor_id) REFERENCES shared.vendor (vendor_id)
)
DISTSTYLE ALL;

CREATE TABLE IF NOT EXISTS shared.device_model (
    device_model_id BIGINT NOT NULL,
    device_type VARCHAR(120) NOT NULL,
    manufacturer VARCHAR(120) NOT NULL,
    model_number VARCHAR(120) NOT NULL,
    expected_life_years INTEGER NOT NULL,
    maintenance_interval_days INTEGER NOT NULL,
    service_code VARCHAR(120),
    PRIMARY KEY (device_model_id),
    FOREIGN KEY (service_code) REFERENCES shared.service_code (service_code)
)
DISTSTYLE ALL;
