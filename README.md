# Healthcare ML platform

A personal AWS project that takes healthcare data from raw files to clean tables, machine learning and AI agents. All data is synthetic; it contains no real people.

![Agents only propose; plain code moves the data](docs/requirements/architecture.png)

## Status

| Part | State |
|---|---|
| Synthetic dataset: 43 linked tables, messy source files, streams, automatic checks | Built |
| AWS pipeline: S3, Glue, Redshift, Lake Formation | Designed, not built |
| Models: claim denial, no-show, device failure | Signal tested, not built |
| Bedrock agents | Designed, not built |

## Start here

- [synthetic_datasets](synthetic_datasets/README.md): create and check the data. The small set takes a few seconds and is not stored in this repo
- [docs](docs/README.md): scope, architecture, data design, use cases and roadmap
