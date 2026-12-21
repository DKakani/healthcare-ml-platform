# Roadmap

| Phase | Build | Done when |
|---|---|---|
| 0. Foundation | Budget alert, client registry, and a CDK stack per client: bucket, KMS key, Glue database, Athena workgroup, roles | Stacks deploy and delete cleanly; CI runs `cdk synth` and a security scan of the stacks |
| 1. Batch to bronze | `synthetic_datasets/data/small/landing` to S3, then Glue to Iceberg | Row counts match the files; loading twice adds no rows |
| 2. Silver and gold | Star schema in Redshift, claims reports, denial work list | Silver matches `data/small/clean` except for the faults in the answer key; every denied line has a next step |
| 3. Orchestration | Glue Workflow, contract check, quarantine | A broken file is held and the good ones still load |
| 3b. First agent | Shared agent base, then triage ([design](07-agents.md#build-order)) | Triage meets its test targets; client 1's seven renamed files make one job; CI blocks a prompt or model change that lowers the score |
| 4. Governance | Lake Formation tags and column filters, plus grants per client | Tests prove `analyst` cannot read PHI and one client's role is refused on another's bucket, database and schemas |
| 5. Onboarding | Second agent, mapping, then add clients 5 and 6 to a pipeline built with clients 1 to 4 | Both load with new registry entries, drafted by the agent, and no code changes |
| 6. EVV and streaming | Replay the JSON event files through Kinesis and Glue streaming; EVV review list | Duplicates removed, late events handled, injected faults measured; every unverified visit is listed once |
| 7. ML | Claim denial, then no-show and device failure, on the `medium` dataset; leakage tests and an automated validation report | Results reproducible from a saved snapshot; a deliberately leaky feature fails; CI blocks a model that scores worse than the current one |
| 8. Third agent | Data assistant | Test questions pass; PHI requests are refused |

Phases 0 to 4 use only the `small` dataset, which keeps cost low while the pattern is proven.

## Open questions

1. Decided: Redshift Serverless for silver and gold, with schemas per client. Athena queries the bronze tables.
2. Which comes first: broad data engineering (this roadmap) or the denial model and agents (the project plan)? The generator is built, so either can start after phase 1.
3. Decided: the repo is public. Do not commit raw Kaggle files; link to them and credit the authors. The Synthea and no-show files are non-commercial only; the generated data uses only rates and ranges from them, so check those licences before any commercial use.
