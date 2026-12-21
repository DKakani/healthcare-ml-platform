# Roadmap

| Phase | Build | Done when |
|---|---|---|
| 0. Foundation | Budget alert, S3 buckets, KMS key, IAM roles, CDK project | Stacks deploy and delete cleanly |
| 1. Batch to bronze | `synthetic_datasets/data/small/landing` to S3, then Glue to Iceberg | Row counts match the files; loading twice adds no rows |
| 2. Silver and gold | Star schema in Redshift, claims reports | Silver matches `data/small/clean` except for the faults in the answer key |
| 3. Orchestration | Glue Workflow, contract check, quarantine | A broken file is held and the good ones still load |
| 4. Governance | Lake Formation tags, column and row filters | Tests prove `analyst` cannot read PHI, including directly from S3 |
| 5. All clients | The other client formats and, optionally, EHP as an outside source | Every cleaning rule in doc 04 has a passing test |
| 6. EVV and streaming | Replay the JSON event files through Kinesis and Glue streaming | Duplicates removed, late events handled, injected faults measured |
| 7. ML | Claim denial, then no-show and device failure, on the `medium` dataset | Results reproducible from a saved snapshot |
| 8. Agents | Data assistant, then triage | Test questions pass; PHI requests are refused |

Phases 0 to 4 use only the `small` dataset, which keeps cost low while the pattern is proven.

## Open questions

1. Redshift Serverless, or Athena on Iceberg as the project plan says? This affects phase 2 onward.
2. Which comes first: broad data engineering (this roadmap) or the denial model and agents (the project plan)? The generator is built, so either can start after phase 1.
3. Decided: the repo is public. Do not commit raw Kaggle files; link to them and credit the authors. The Synthea and no-show files are non-commercial only; the generated data uses only rates and ranges from them, so check those licences before any commercial use.
