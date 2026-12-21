# Healthcare Data Integration: project docs

A practice platform that takes raw synthetic healthcare data through S3, Glue and Redshift, governed by Lake Formation and IAM, with Bedrock agents on top.

| Doc | What it answers |
|---|---|
| [01-scope.md](01-scope.md) | What are we building, and what is out of scope? |
| [02-datasets.md](02-datasets.md) | Which Kaggle datasets do we use, and what did testing show? |
| [03-architecture.md](03-architecture.md) | How do the AWS pieces fit together, and why? |
| [diagrams/platform_detail.png](diagrams/platform_detail.png) | Everything on one page: clients, resources, roles, decisions, tests |
| [04-data-design.md](04-data-design.md) | S3 layout, cleaning rules, Redshift model, streaming and EVV design |
| [05-use-cases.md](05-use-cases.md) | Which reports, ML models and agents can the data support? |
| [06-roadmap.md](06-roadmap.md) | What do we build first, and when is each phase done? |
| [07-agents.md](07-agents.md) | Where is the work tedious, what needs an agent and what does not, and what does it cost? |
| [diagrams/agents.png](diagrams/agents.png) | The three agents and the automated work on one page |
| [../synthetic_datasets/README.md](../synthetic_datasets/README.md) | **The dataset we build on**: how to generate, check and use it |

## Decisions so far

| # | Decision | Status |
|---|---|---|
| 1 | One generated dataset is the backbone for every domain; it replaces the Synthea export | **Built** |
| 2 | EHP hospital system: optional second source for practice, not joined to the main data | Optional |
| 3 | Kaggle datasets supply rates and ranges, not records, because their patients cannot be linked to each other | **Built** |
| 4 | Datasets stay separate source systems; no invented patient matches between them | Proposed |
| 5 | Kinesis rather than MSK for streaming | Proposed |
| 6 | Bedrock AgentCore, not Bedrock Agents Classic | Proposed; Classic closed to new customers on 30 July 2026 |
| 7 | Each client has its own S3 bucket, Glue database and Redshift schemas; code and reference data are shared | **Decided** ([design](03-architecture.md#client-isolation)) |
| 8 | Triage is the first agent, straight after the quarantine step works | **Decided** ([design](07-agents.md)) |
| 9 | The client registry is kept in Git, so a merged pull request is the approval for a mapping change | Proposed |
| 10 | Three agents: triage, mapping and data assistant. Denials, EVV and validation start as automation | **Decided** ([reasons](07-agents.md#why-an-agent-and-not-automation)) |

## Where the plan and the current scope differ

The original project plan and the scope request of 21 December 2026 disagree in places. These docs follow the scope request, except where noted.

| Topic | Project plan | Scope request | These docs |
|---|---|---|---|
| Warehouse | Skip Redshift; use Athena on Iceberg | Load clean data to Redshift | **Decided:** Redshift Serverless for silver and gold, Athena for bronze |
| Transform | Mostly Athena SQL, one Glue job | Glue | Glue |
| Data | Write your own generator | Find Kaggle datasets | Our own generator, with rates taken from Kaggle datasets ([mapping](02-datasets.md#fit-with-the-project-plan)) |
| Governance | IAM per agent | Lake Formation and IAM | Both |
| Agents | Triage, mapping, feature, validation | Bedrock agents, not named | Triage, mapping, data assistant |
| Streaming | Not included | Batch and streaming | Included, late in the roadmap |
| Infrastructure | CDK (Python) | Not stated | CDK, from the plan |

The plan rejects Redshift as costly even when idle. That applies to provisioned clusters. Redshift Serverless bills compute only while queries run, plus storage, so the risk is smaller but still needs a usage limit.

Dataset facts were checked on 21 December 2026. Kaggle uploads can change or disappear, so keep a copy in S3.
