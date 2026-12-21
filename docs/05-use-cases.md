# Use cases

## Analytics

| Use case | Data |
|---|---|
| Visits delivered but not billable (no eligibility, no authorization, bad EVV) | EVV generator + Synthea |
| Claim ageing and outstanding balance | Synthea `claims_transactions` |
| Denials by payer, reason and recoverable amount | DenialIQ |
| Authorization turnaround time | Prior authorization |
| Stock-outs, expiry and vendor performance | EHP `INVN`, `SPLY`, `VNDR` |
| Staff and room use | EHP `VIST`, `MEDT`, `ROMS` |

## Machine learning

In recommended order. Test results are in [02-datasets.md](02-datasets.md#ml-signal).

| # | Model | Data | Watch out for |
|---|---|---|---|
| 1 | Provider fraud | rohitrox | Only 9.4% of providers are positive; use precision and recall, not accuracy |
| 2 | Appointment no-show | joniarroba | Real data with a modest ceiling; a very high score means leakage |
| 3 | EVV anomaly detection | EVV generator | We wrote the faults, so results show pipeline skill, not real-world accuracy |
| 4 | Claim denial, the main model in the project plan | Generator; DenialIQ for reason codes and payer rules | Ranked last only because its generator must be built first. If using DenialIQ, drop `documentation_completeness`, or explain why it is known before submission. `denial_*` columns are the answer, not features |

Do not build an inventory forecast on EHP: testing found no demand pattern to learn.

Rules for every model: use only what was known at prediction time, split by date where there are dates, use one code path for training and scoring, and save each training set as a fixed snapshot.

## Agents

The normal pipeline has no AI in it. Agents handle exceptions and questions, and a person approves any change.

| # | Agent | Trigger | Lambda tools | Approval |
|---|---|---|---|---|
| 1 | Data assistant: answers questions in SQL | A person asks | List gold tables, run read-only SQL | Not needed; queries are logged |
| 2 | Triage: explains why a file was held | File quarantined | Read sample, compare schema, read load history | Needed to release a file |
| 3 | Denial helper: explains a denial and drafts next steps | Claim denied | Get claim, get payer rule | Needed before any action |
| 4 | EVV exception helper: suggests a fix for a bad visit | EVV rule fails | Get schedule, visit and authorization | Needed |

Start with the data assistant: it is read-only and tests the permission model. Each agent gets its own IAM role, a limit on steps and cost, and a row per run in an audit table. Text inside data files is treated as data, never as instructions.
