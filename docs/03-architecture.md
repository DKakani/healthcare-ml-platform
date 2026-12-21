# Target architecture

This follows the medallion pattern and a propose, check, approve pattern for agents. Nothing here has been deployed yet.

**Pictures:** [platform overview](diagrams/platform_overview.png) and [technical detail by client](diagrams/platform_detail.png). Rebuild both with `docs/diagrams/build_diagrams.py` after a design change.

## Platform

Each client has its own bucket, catalog database and Redshift schemas. The code is shared: the same scripts run once per client, using that client's settings and role.

```mermaid
flowchart LR
  subgraph Src["Client systems"]
    F[Batch files]
    E[Live events: EVV clock and home readings]
  end
  R[Client registry: format, bucket, schema, role]
  subgraph CB["One S3 bucket per client, own KMS key"]
    L[landing/]
    B[bronze/ Iceberg tables]
    Q[quarantine/]
  end
  CAT[Glue database per client]
  ATH[Athena workgroup per client]
  subgraph WH["Redshift Serverless: schemas per client"]
    S[client_N_silver]
    A[client_N_gold]
    SH[shared: payers, codes, items]
  end
  F --> L -->|Lambda validates, Glue loads| B
  L -->|fails contract| Q
  E --> KS[Kinesis] -->|Glue streaming, routed by client| B
  R -.->|settings| L
  B --- CAT --> ATH
  B -->|Glue cleans| S --> A
  SH --- S
  A --> ML[ML training]
  A -->|read-only, one client, no PHI| AG[Bedrock AgentCore agents]
  Q -->|event, masked profile only| AG
  AG --> H{Human approves}
  H -->|yes| R
```

An approved fix changes the client's registry entry in Git, and the held file is then loaded again. Files in landing are never edited. See [07-agents.md](07-agents.md) for the agents.

## Client isolation

```mermaid
flowchart LR
  subgraph T1["Client 1"]
    direction LR
    B1[(Bucket client-1)] --> D1[Glue database client_1_bronze] --> S1[client_1_silver and client_1_gold]
  end
  subgraph T2["Client 2"]
    direction LR
    B2[(Bucket client-2)] --> D2[Glue database client_2_bronze] --> S2[client_2_silver and client_2_gold]
  end
  subgraph T3["Clients 3 to 6: same pattern"]
    direction LR
    B3[(Own bucket)] --> D3[Own database] --> S3[Own schemas]
  end
  J[Shared scripts, one Glue job and role per client] -.-> T1
  J -.-> T2
  J -.-> T3
  SH[(shared schema)] --- S1
  SH --- S2
  SH --- S3
  U1[Client 1 users and agent] --> S1
  U2[Client 2 users and agent] --> S2
```

| Part | Per client | Shared |
|---|---|---|
| S3 | Bucket `<project>-client-<id>-<account>` with `landing/`, `bronze/`, `quarantine/` and `athena-results/` | Bucket `<project>-shared-<account>` for reference files and scripts |
| Encryption | One KMS key | One key for the shared bucket |
| Catalog | Glue database `client_<id>_bronze`, queried in Athena | Glue database `shared_reference` |
| Athena | Workgroup `client_<id>`. Results go to the client's own bucket | None |
| Redshift | Schemas `client_<id>_silver` and `client_<id>_gold` | Schema `shared` |
| Access | IAM role, Lake Formation grants, and Redshift roles `client_<id>_read` and `client_<id>_load` | Platform team role |
| Code | None | Same Glue scripts, contracts and CDK stack class |

Table scripts for all six clients are in [synthetic_datasets/redshift](../synthetic_datasets/redshift/).

**Details that matter**

- **Athena has one catalog per account and region**, so the separation is a database per client inside it. Lake Formation decides which databases a role can see.
- **Athena results contain client data too.** Make each workgroup enforce its own result location, or results can land in a shared bucket.
- **Redshift schemas separate access, not computing.** All clients share one workgroup, so a heavy query from one can slow the others. A client that needs full separation can get its own namespace.
- **The live event stream is shared.** Only the platform role can read it, and each event is written to its own client's bucket. The event files have no client field, so the replay script must add it from the folder name. Give a client its own stream if a contract requires it.
- **`client_id` stays in the tables.** It is filled in by default and keeps rows labelled if the platform team combines clients.
- **Payer prices are shared in our data.** Real contract prices are private to each client and would belong in the client's schema.

**What this costs**

| Trade-off | How to handle it |
|---|---|
| Six copies of every bucket, database and schema | Create them in a CDK loop over the client registry, never by hand |
| A table change must reach every client | Release the same script to all clients, and record each client's version |
| Reports and models across clients need every schema | Only the platform role can do this, through a combined gold view, and only if contracts allow it |
| Six KMS keys | About $1 per key each month |

**Tests to pass**

1. The client 1 role is refused on client 2's bucket, Glue database and Redshift schemas.
2. A client 1 agent cannot fetch a client 2 record, even when given its ID.
3. A held file from client 2 does not delay client 1.
4. A file whose `client_id` does not match its bucket is held.
5. Clients 5 and 6 are added with registry entries only, after building with 1 to 4.

## Layers

| Layer | Where | Rule |
|---|---|---|
| Landing | Client's bucket, original files | Never edited. This is the replay point |
| Bronze | Client's bucket, Iceberg | Same columns as the source, plus load metadata. Loaded with MERGE so reruns are safe |
| Quarantine | Client's bucket | Bad files and rows are held with a reason, never dropped |
| Silver | Redshift, `client_<id>_silver` | Clean, typed, linked tables |
| Gold | Redshift, `client_<id>_gold` | Star schema, report views and ML feature tables |

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Client isolation | Bucket, Glue database and Redshift schemas per client | Your decision. A mistake in one permission or query exposes less, and one client can be removed cleanly |
| Orchestration | Glue Workflows and triggers for the pipeline | It is the stated scope. Step Functions is used only where an agent must wait for approval, which Glue Workflows does not do well |
| Table format | Iceberg | MERGE, schema changes and time travel. Matches the reference design |
| Streaming | Kinesis Data Streams | One producer and AWS-only consumers. The reference doc says to pick MSK when there are many consumers or existing Kafka |
| Warehouse | Redshift Serverless at 4 RPU | [Lowest base capacity](https://aws.amazon.com/about-aws/whats-new/2025/06/amazon-redshift-serverless-4-rpu-capacity-option/). Raise it if loads are slow |
| Agents | Bedrock AgentCore, with Lambda tools | [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html) is in maintenance mode and closed to new customers |
| Infrastructure | CDK (Python), one stack per phase | From the project plan. The reference design uses CloudFormation, which CDK generates |

## Permissions

Lake Formation governs the Glue catalog and Iceberg tables. It does not replace Redshift grants on native Redshift tables, so both are needed.

All roles except the platform team exist once per client and reach only that client's bucket, database and schemas.

| Role | Lake (Lake Formation) | Redshift | Other |
|---|---|---|---|
| `ingest` | Write bronze | None | Read landing, write quarantine |
| `transform` | Read bronze | Write silver and gold | |
| `analyst` | Bronze without PHI columns | Read gold | |
| `phi_analyst` | All bronze columns | Read gold and PHI views | |
| `data_scientist` | None | Read gold features | Write ML bucket |
| `platform` | All clients, no PHI columns | Read every gold schema | The only role that crosses clients |
| `agent_<name>` | None directly. Triage and mapping get masked file profiles from a Lambda tool | Read gold, no PHI, only if the agent needs it | Call only its own Lambda tools. The client comes from the session, never from the prompt |

Practise three Lake Formation features: LF-tags (`phi=true/false`, `domain=claims`), column filters on names, SSN and addresses, and row filters by facility within a client. IAM roles should not have direct S3 read on governed table paths, because that bypasses Lake Formation.

## Cost controls

- Redshift Serverless at 4 RPU is about $1.50 per hour of active use in us-east-1 ([$0.375 per RPU-hour](https://aws.amazon.com/redshift/pricing/)). Set a usage limit on day one.
- Glue streaming [needs at least 2 DPUs](https://aws.amazon.com/glue/pricing/) and bills while running. Run it for practice sessions, then stop it.
- Avoid OpenSearch Serverless for the knowledge base at first; the reference doc notes its always-on minimum cost.
- Set an AWS Budget alert before creating anything else.
