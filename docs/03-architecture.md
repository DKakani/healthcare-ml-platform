# Target architecture

This follows the medallion pattern and a propose, check, approve pattern for agents. Nothing here has been deployed yet.

```mermaid
flowchart LR
  subgraph Sources
    K[Kaggle files]
    G[EVV and vitals generator]
  end
  subgraph Lake["S3 lake (Lake Formation)"]
    L[landing: raw files]
    B[bronze: Iceberg]
    Q[quarantine]
  end
  subgraph WH[Redshift Serverless]
    S[silver: star schema]
    A[gold: reports and features]
  end
  K --> L -->|Lambda validates, Glue loads| B
  L -->|fails contract| Q
  G --> KS[Kinesis] -->|Glue streaming| B
  B -->|Glue cleans| S --> A
  A --> ML[ML training]
  A -->|read-only, no PHI| AG[Bedrock AgentCore agents]
  Q -->|event| AG
  AG --> H{Human approves}
  H -->|yes| L
```

## Layers

| Layer | Where | Rule |
|---|---|---|
| Landing | S3, original files | Never edited. This is the replay point |
| Bronze | S3, Iceberg | Same columns as the source, plus load metadata. Loaded with MERGE so reruns are safe |
| Quarantine | S3 | Bad files and rows are held with a reason, never dropped |
| Silver | Redshift | Clean, typed, conformed star schema |
| Gold | Redshift | Report views and ML feature tables |

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Orchestration | Glue Workflows and triggers for the pipeline | It is the stated scope. Step Functions is used only where an agent must wait for approval, which Glue Workflows does not do well |
| Table format | Iceberg | MERGE, schema changes and time travel. Matches the reference design |
| Streaming | Kinesis Data Streams | One producer and AWS-only consumers. The reference doc says to pick MSK when there are many consumers or existing Kafka |
| Warehouse | Redshift Serverless at 4 RPU | [Lowest base capacity](https://aws.amazon.com/about-aws/whats-new/2025/06/amazon-redshift-serverless-4-rpu-capacity-option/). Raise it if loads are slow |
| Agents | Bedrock AgentCore, with Lambda tools | [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html) is in maintenance mode and closed to new customers |
| Infrastructure | CDK (Python), one stack per phase | From the project plan. The reference design uses CloudFormation, which CDK generates |

## Permissions

Lake Formation governs the Glue catalog and Iceberg tables. It does not replace Redshift grants on native Redshift tables, so both are needed.

| Role | Lake (Lake Formation) | Redshift | Other |
|---|---|---|---|
| `ingest` | Write bronze | None | Read landing, write quarantine |
| `transform` | Read bronze | Write silver and gold | |
| `analyst` | Bronze without PHI columns | Read gold | |
| `phi_analyst` | All bronze columns | Read gold and PHI views | |
| `data_scientist` | None | Read gold features | Write ML bucket |
| `agent_<name>` | None | Read gold, no PHI | Call only its own Lambda tools |

Practise three Lake Formation features: LF-tags (`phi=true/false`, `domain=claims`), column filters on names, SSN and addresses, and row filters by facility. IAM roles should not have direct S3 read on governed table paths, because that bypasses Lake Formation.

## Cost controls

- Redshift Serverless at 4 RPU is about $1.50 per hour of active use in us-east-1 ([$0.375 per RPU-hour](https://aws.amazon.com/redshift/pricing/)). Set a usage limit on day one.
- Glue streaming [needs at least 2 DPUs](https://aws.amazon.com/glue/pricing/) and bills while running. Run it for practice sessions, then stop it.
- Avoid OpenSearch Serverless for the knowledge base at first; the reference doc notes its always-on minimum cost.
- Set an AWS Budget alert before creating anything else.
