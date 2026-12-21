# How changes reach main

Every change goes through a pull request, even though one person owns this repo. The checks stand in for the second pair of eyes.

1. Create a branch, commit and push.
2. Open a pull request. The title becomes the commit message on `main`, so write it like `feat: add point-in-time provider features`.
3. Fill in the description. Read the full diff on GitHub, then tick the self-review list.
4. Wait for **All checks** and **PR description** to pass, then squash and merge.

## Run the checks locally

```
pip install -r synthetic_datasets/requirements.txt -r requirements-dev.txt
ruff check .
ruff format .
mypy synthetic_datasets/generator tools/repo_guard.py tools/check_pr.py
pytest --cov --cov-fail-under=90
python tools/repo_guard.py
```

## What is checked

| Guardrail | How | Blocks a merge |
|---|---|---|
| Lint and formatting | `ruff` | Yes |
| Types | `mypy` | Yes |
| Unit tests and coverage | `pytest`, at least 90% | Yes |
| Data tests: schema, keys, empty values, rules, realistic ranges | The generator's own checks, on a freshly built small dataset | Yes |
| The tests themselves work | 13 deliberate mistakes in the data must be noticed | Yes |
| Running twice gives the same result | The dataset is built twice and every file compared | Yes |
| Table scripts, dictionary and ERD match the schema | Rebuilt and compared | Yes |
| Secrets | `gitleaks` | Yes |
| Libraries with known problems | `pip-audit`, also weekly; Dependabot suggests updates monthly | Yes |
| Risky code | `ruff` security rules (the same as `bandit`) and CodeQL | Yes |
| No real data | `tools/repo_guard.py` blocks data files, files over 2 MB and SSNs that could be real | Yes |
| Broken links in docs | `tools/repo_guard.py` | Yes |
| Clear title and description, self-review ticked | `tools/check_pr.py` | Yes |
| Small pull requests | Warning above 400 changed lines | No |
| Up to date with `main`, comments resolved, squash only, no direct or forced pushes | Ruleset on `main` | Yes |

The generator and diagram scripts are not auto-formatted, because they were written in a compact style. New code is.

**What the machine cannot check:** the self-review list covers backward compatibility, rollback and the `cdk diff`. Ticking a box proves only that it was ticked.

## Approvals

The ruleset asks for **0 approvals**. GitHub does not let you approve your own pull request, so requiring one would block every merge. The self-review list replaces it. For risky changes, ask for a second read, for example with `/code-review` in Claude Code. If someone joins the project, set approvals to 1.

## Switch it on in GitHub

The workflows run by themselves once pushed. Nothing blocks a merge until the ruleset is added. Do this once, in this order:

1. Merge the pull request that adds these files, once its checks are green. CodeQL needs a first run on `main` to compare against.
2. **Settings > Rules > Rulesets > New ruleset > Import a ruleset**, and choose `.github/ruleset-main.json`. Check the rules, then create it.
3. **Settings > General > Pull Requests**: allow only squash merging, and set the default commit message to the pull request title.
4. **Settings > Advanced Security**: turn on Dependabot alerts, secret scanning and push protection.
5. Test it: try to push a small commit straight to `main`. It should be refused.

The bypass list is empty, so the rules apply to the owner too. The owner can still edit the ruleset, so this prevents accidents, not a deliberate override.

## Checks to add later

These have nothing to check yet. Add each one to `ci.yml`, and to the `needs` list of `all-checks`, in the pull request that brings the first code of its kind.

| Check | Add with | Roadmap phase |
|---|---|---|
| `cdk synth`, and `checkov` for insecure settings | The first CDK stack | 0 |
| Triage test set: at least 18 of 20 causes correct, none wrong with high confidence | The first agent prompt | 3b |
| Leakage tests, and a model that scores no worse than the current one | The first feature and model | 7 |
