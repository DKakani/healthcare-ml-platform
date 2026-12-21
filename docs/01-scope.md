# Scope

## Goal

Practise building a realistic healthcare data platform end to end: raw files and events in, governed analytics, ML features and agents out.

## Requirements

| # | Requirement | AWS services |
|---|---|---|
| 1 | Identify raw data and load it to the lake | S3 |
| 2 | Clean and transform it, then load clean data to the warehouse | Glue (PySpark), Redshift Serverless |
| 3 | Orchestrate the pipeline | Glue Workflows and triggers |
| 4 | Control access | Lake Formation, IAM |
| 5 | Agents and serverless functions | Bedrock (AgentCore), Lambda |

The data must support batch and streaming practice, ML training, and real-world simulation.

## Data domains wanted

Eligibility, providers, medical devices, workers, visits, EVV, billing, claims, labs, inventory, facilities, appointments, authorizations.

## Out of scope

- Real patient data. Synthetic or public data only, even in development.
- Production-grade multi-account setup, disaster recovery and formal HIPAA compliance. We practise the controls, not the certification.
