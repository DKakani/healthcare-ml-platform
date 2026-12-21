# Healthcare ML platform

A personal AWS project that takes healthcare data from raw files to clean tables, machine learning and AI agents. It is multi-tenant: six healthcare clients send different files, and each client's data stays separate. All data is synthetic; it contains no real people.

![Platform overview: each client has its own bucket, catalog and Redshift schemas; code and reference data are shared](docs/diagrams/platform_overview.png)

**[See the full technical detail by client](docs/diagrams/platform_detail.png)**: file formats, resource names, roles, decisions, tests and costs.

## How clients are kept apart

| Part | Each client has its own | Shared by all |
|---|---|---|
| Storage | S3 bucket and encryption key | Bucket for reference files and scripts |
| Catalog | Glue database and Athena workgroup | Database for reference tables |
| Warehouse | Redshift silver and gold schemas | Schema for payers, codes, prices and items |
| Access | IAM role and grants | Platform role, without personal health data |
| Code | None | The same scripts, run once per client |

## Status

| Part | State |
|---|---|
| Synthetic dataset: 43 linked tables, 6 clients, messy source files, event streams, automatic checks | Built |
| Redshift table scripts for each client | Written, not yet run on Redshift |
| AWS pipeline: S3, Glue, Athena, Redshift, Lake Formation | Designed, not built |
| Models: claim denial, no-show, device failure | Signal tested, not built |
| Three Bedrock agents with human approval: triage, mapping, data assistant | Designed, not built |

## Start here

- [synthetic_datasets](synthetic_datasets/README.md): create and check the data. The small set takes a few seconds and is not stored in this repo
- [Architecture](docs/03-architecture.md): client isolation, roles, decisions and trade-offs
- [Redshift ERD](synthetic_datasets/ERD.md) and [table scripts](synthetic_datasets/redshift/)
- [Agents](docs/07-agents.md): what each one does, why it is not plain automation, and what it cannot do ([picture](docs/diagrams/agents.png))
- [Contributing](CONTRIBUTING.md): the checks every change must pass before it reaches `main`
- [All docs](docs/README.md): scope, data design, use cases and roadmap
