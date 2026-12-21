# Agents

Where work gets tedious in day-to-day running, which agents help, and how they are controlled. Nothing here is built yet.

![Three agents and four automated jobs: what starts each, how it helps and who approves](diagrams/agents.png)

**Rule:** the normal pipeline has no AI in it. Agents propose, code checks, a person approves, and the audit table records it.

## Where the work is tedious

Counts are from the `small` dataset: 6 clients, 14 daily loads. The faults are planted, so they show the kind of work, not real-world rates.

| Tedious spot | Count | Handled by |
|---|---|---|
| Column renamed without notice | 14 files, 2 causes | Triage, then mapping |
| File cut in half | 6, each resent the next day | Code; triage if no resend comes |
| Late file | 6, each three days late | Code; triage if it stays missing |
| Duplicate uploads, rows and events | 6 uploads, 180 rows, 10 events | Code |
| Bad values: missing, wrong unit, `-999`, broken link, impossible | 346 cells, including history files | Code; triage if the rate jumps |
| New client format | Clients 5 and 6 | Mapping |
| Local lab names, client 4 | 62 spellings; 20 after trimming and lower-casing, for 14 tests | Code first, mapping for the rest |
| Denied claims | 55 claims, 120 lines, about $18,000 | SQL work list |
| EVV exceptions | 41 of 422 visits, 10 of them unverified | Rules and a review list |
| Coverage ended retroactively | 4 | SQL report |
| Authorizations ending in the next two weeks | 11 | SQL report |

## The agents

Build them in this order. Each one runs for a single client per job.

| # | Agent | Starts when | Tools, all read-only unless stated | Output | Approval |
|---|---|---|---|---|---|
| 1 | **Triage** | A file is held or stays missing, or a load looks odd | File profile, contract, load history | Cause, evidence, next step | Data engineer |
| 2 | **Mapping** | Triage finds a changed format, or a client joins | File profile, contract, test run; can open a pull request | Registry change | Data engineer merges |
| 3 | **Data assistant** | A person asks | List gold tables, run read-only SQL | Answer and its SQL | Not needed; logged |

**Not agents:**

| Work | Built as | Person responsible | Consider an agent when |
|---|---|---|---|
| Denials | SQL work list, sorted by amount and deadline, with a next step per code | Billing staff | Payer letters, remarks or clinical notes are added |
| EVV exceptions | Rules and a review list | Care coordinator | Not planned: a guessed clock time could become a false record |
| New features | A coding assistant used by the engineer, plus leakage tests | ML engineer | Requests become frequent |
| Model validation | A report filled in by code, plus one model call for the summary | Model owner | Not planned |
| Routing jobs | Fixed rules in Step Functions | Data engineer | Not planned: fixed rules are easier to test and audit |

## Why an agent, and not automation

**The test:** use code when the rule can be written down. Use an agent only when the input varies too much for rules, a wrong answer can be caught before it does harm, and the time saved is worth the cost.

Seven candidates were considered. By that test, three are built as agents and four start as automation.

| # | Candidate | Decision | Main reason |
|---|---|---|---|
| 1 | Triage | **Agent, narrow** | Known causes go to code; only unclear ones need judgment |
| 2 | Mapping | **Agent, strongest case** | It has to know what a column means, not just what it is called |
| 3 | Data assistant | **Agent** | Questions cannot be listed in advance |
| 4 | Denial helper | **Automation for now** | Our denial data is structured, so SQL can already give the reason |
| 5 | EVV helper | **Automation** | Few cases, and a suggested clock time could become a false record |
| 6 | Feature | **Use a coding assistant** | Rare work, done by an engineer at a desk; no need to deploy an agent |
| 7 | Validation | **Automation, plus one model call** | The report is a fixed template; only the summary needs writing |

### 1. Triage

- **Why an agent:** unclear failures have several possible causes at once, such as two renamed columns plus a new date format. The agent compares the header, history and contract, and explains the evidence.
- **What automation covers:** checksums, matching claims to claim lines, and header comparison. These catch every file-level fault planted so far, so the agent earns its place only on harder cases.
- **Trade-off:** faster diagnosis, but it can be confidently wrong. It also needs a test set and upkeep.
- **Human needed:** yes. An engineer confirms the cause before anything happens to the file.
- **Safe:** reading masked profiles, explaining, suggesting a next step. A wrong answer costs time, because the file stays held.
- **Not safe:** releasing, editing or deleting a file, or contacting a client.

### 2. Mapping

- **Why an agent:** we tested plain code on the 19 renames in the client formats. Choosing the closest name from the whole table got 5 fully right. Limiting the choice to unmatched columns of the same type got 16.
- **Why the last three matter:** `eff_date` and `term_date` were swapped, so coverage would start on its end date. `patient_id` was matched to `provider_id` in three tables. Both could load without an error. Knowing what the words mean avoids this.
- **What automation covers:** the 16 easy ones, plus a synonym list that grows with each approved mapping. Code goes first and the agent gets the rest.
- **Trade-off:** less manual comparison, but a wrong mapping damages every later row. This is the agent whose mistakes cost most.
- **Human needed:** yes, always. An engineer merges the pull request after the replay check. Identity, date and money columns need a closer look.
- **Safe:** drafting a registry change on a branch, and testing it on copies.
- **Not safe:** merging, changing live settings, or guessing when two columns fit. It must say it is unsure.

### 3. Data assistant

- **Why an agent:** each question needs different tables, filters and follow-up. Fixed reports cannot cover them all.
- **What automation covers:** any question asked regularly. Turn it into a report, which is cheaper and always the same.
- **Trade-off:** quick answers, but SQL can run and still be wrong, for example by counting claim lines as claims.
- **Human needed:** no approval to ask. The person checks the SQL, and an analyst reviews any number used for billing, contracts or outside reporting.
- **Safe:** read-only SQL on one client's gold tables, without PHI, with row and time limits.
- **Not safe:** writing data, reading PHI, crossing clients, or feeding answers straight into another system.

### 4. Denial helper

- **Why not yet:** the denial code, authorization, coverage dates and EVV result are all columns, so a query can name the cause. For code 16 the data records how many fields are missing, not which ones. An agent could not know either, and might invent one.
- **Build instead:** a work list sorted by amount and deadline, with a standard next step for each code.
- **When an agent makes sense:** when payer letters, remarks or clinical notes are added. Reading varied text is work that rules do poorly.
- **Trade-off:** drafts save billing staff time, but a convincing wrong correction can lead to a false claim.
- **Human needed:** yes, for every claim. Billing staff check it against the record and submit it.
- **Safe:** collecting facts, explaining a code, drafting text that cites its source.
- **Not safe:** changing a diagnosis, units or dates, or submitting a claim. Correcting a code to get paid is a compliance risk.

### 5. EVV helper

- **Why not:** only 10 of 422 visits were unverified: 7 for location and 3 for a missing clock-out. Rules can sort these.
- **Build instead:** a list for the coordinator showing the schedule, clock times and distance from home.
- **Trade-off:** an agent would save a few minutes per visit, and add the risk of a made-up time in a billing record.
- **Human needed:** yes. The coordinator confirms with the caregiver, and the reason for the edit is recorded.
- **Safe:** showing the evidence and flagging patterns.
- **Not safe:** proposing a clock time as fact, editing a visit, or accusing a caregiver of fraud.

### 6. Feature

- **Why not deploy one:** writing feature SQL does need judgment, but it is occasional and an engineer is already there. A coding assistant in the repo does the same job with nothing to host.
- **What automation covers:** the leakage tests, which must stay as code.
- **Trade-off:** faster first drafts, but a leaky feature looks excellent until it reaches real use.
- **Human needed:** yes. An ML engineer reviews the as-of rule and merges.
- **Safe:** drafting SQL on a branch and running the tests.
- **Not safe:** editing the leakage tests, choosing the label, or adding a feature to a live model.

### 7. Validation

- **Why not a full agent:** the metrics, tables and layout are the same every time, so code can fill them in. One model call can then write the summary from those numbers. It does not need tools or its own decisions.
- **What automation covers:** every number, the drift check and the pass or fail limits.
- **Trade-off:** saves writing time, but a smooth summary can hide a weak result.
- **Human needed:** yes. The model owner reads the numbers and signs.
- **Safe:** summarising results it was given.
- **Not safe:** calculating numbers itself, changing limits, or approving or retraining a model.

### Cost

**Model cost is small. Build, upkeep and review time decide whether an agent pays.**

| Candidate | Cost per run as an agent | Runs a year | Model cost a year | Minutes saved per run, assumed | Most engineer hours worth spending in year one |
|---|---:|---:|---:|---:|---:|
| Triage | $0.18 | 52 | $9 | 20 | 17 |
| Mapping | $0.60 | 52 | $31 | 45 | 38 |
| Data assistant | $0.22 | 520, assumed | $114 | 15 | 128 |
| Denial helper | $0.24 | 364 | $87 | 10 | 23 |
| EVV helper | $0.14 | 260 | $36 | 5 | 8 |
| Feature | $0.90 | 12, assumed | $11 | 60 | 12 |
| Validation | $0.60 | 12, assumed | $7 | 90 | 18 |

The four automated jobs are included to show what an agent would have cost.

**What this says:** if building and maintaining triage takes more than about 17 hours in its first year, it does not pay for itself at this size. The shared base is extra. The last column compares each agent with fully manual work. Where simple automation already does most of the job, as with denials and EVV, the agent's own benefit is smaller still. At this size, the case for triage and mapping is mainly learning and room to grow; more clients and more format changes improve it.

**How it was worked out**

- **These are estimates, not measurements.** Replace them with figures from the audit table after the first 20 runs.
- **Tokens per run, input and output, assumed:** triage 30,000 and 3,000; mapping 100,000 and 10,000; assistant 40,000 and 3,000; denial 40,000 and 4,000; EVV 25,000 and 2,000; feature 150,000 and 15,000; validation 100,000 and 10,000.
- **Model price:** Claude Opus 5.6 at Anthropic's list price of $4 per million input tokens and $20 per million output. [Bedrock sets its own prices](https://aws.amazon.com/bedrock/pricing/), and we could not confirm them, so check before budgeting. A smaller model may cost less; test it on the same cases first.
- **Runs:** the 14-day counts times 26. The faults are planted, so real rates will differ.
- **Pay:** [$60.94 an hour](https://www.bls.gov/ooh/computer-and-information-technology/database-administrators.htm) for database administrators and architects, standing in for an engineer. [$24.59 an hour](https://www.bls.gov/ooh/Healthcare/medical-records-and-health-information-technicians.htm) for medical records specialists, standing in for billing staff and coordinators. Both are US medians for 2025, without benefits.
- **Other running costs:** Step Functions is [$0.000025 per step, with 4,000 free each month](https://aws.amazon.com/step-functions/pricing/). The data assistant also wakes Redshift, at about $1.50 per active hour.
- **For comparison:** hospitals reported an average of [$57.23 to fight one denied claim](https://www.mgma.com/sponsored-solutions/your-best-biller-cant-fix-your-denial-rate-alone), in a Premier survey. This covers far more than the reading and drafting an agent could take on.

### What is safe for an agent

| Question | Safe for an agent | Not safe |
|---|---|---|
| Can it be undone? | A draft, a branch, a suggestion | A submitted claim, a deleted file, a merged change |
| Will a mistake be noticed? | Code or a person checks it first | It loads or gets sent without an error |
| What does it read? | Masked samples, one client, gold tables | PHI, raw files, several clients |
| Who is responsible? | A named person approves | Nobody, or "the agent decided" |
| Does it create a fact? | It points to a record that exists | It fills in a time, code or number nobody recorded |

**Approval is not enough by itself.** People start approving without reading when there are many requests. So code checks come first, the approver sees the evidence and not just the conclusion, and we track how often proposals are changed or rejected. If nothing is ever rejected, check that reviews are real.

## How a job runs

```mermaid
flowchart LR
  E[Event] --> G[Group by cause] --> R[Route by fixed rules] --> A[Agent proposes]
  A --> C[Code checks] --> H{Person approves}
  H -->|yes| X[Code acts] --> V[Validate the file again]
  H -->|no, once| A
  H -->|no answer| K[Stays held]
```

| Step | Service | Detail |
|---|---|---|
| Event | EventBridge | `FileHeld`, `FileMissing`, `LoadAnomaly`, `NewClient` |
| Group | Lambda, DynamoDB | One open job per client, table and cause. Later files join the open job |
| Route | Step Functions | Event type picks the agent. Triage can pass a job on to mapping |
| Agent | Lambda with the Bedrock Converse API first, then AgentCore | Limits on steps, time and cost. Low confidence goes straight to a person |
| Check | Lambda | Tests the proposal. A failed check never reaches the approver as ready |
| Approve | Step Functions `waitForTaskToken` | Times out safely: the file stays held |
| Act | Normal code | Loads the merged registry change and sends the file through the validate gate again |

Questions to the data assistant skip this flow because it changes nothing.

**One approval, not two.** The client registry lives in Git, one file per client. For a mapping change, merging the pull request is the approval, and it resumes the waiting job. The repo is public, so registry files must not contain account IDs, secrets or sample data.

## Triage in detail

### Before the agent wakes up

Code handles the known causes, so triage sees only what needs judgment.

| Check | How | Result on the small dataset |
|---|---|---|
| Repeated upload | Same checksum for the same client and table | Finds all 6 |
| Late or cut file | A claim has no claim lines, or a remittance has no remittance lines | Finds all 12, no false alarms |
| Changed columns | Header differs from the contract | Header is compared by name |
| Wrong client | `client_id` does not match the bucket | No such fault is planted yet; add one |

Two simpler ideas do not work well:

- **"The file must end with a complete row."** This finds only 5 of the 6 cut files, because client 3's is cut exactly between rows.
- **"Every table must arrive every day."** Only 1,251 of 2,604 client, table and day slots have a file, so this would raise constant false alarms.

When a file is late or cut, the job waits for the resend. Start with four days, because the late files arrive after three. Triage runs only if the wait ends without one.

### Input and output

The profile tool returns the header, row count, types, null rates, separator and masked sample values. It never returns raw rows. The agent returns this, and anything else is rejected:

```json
{
  "job_id": "job-0001",
  "cause": "renamed_column",
  "evidence": [
    "appointment_ts is missing; appt_datetime is new",
    "Both hold timestamps in the client's usual format"
  ],
  "next_step": "propose_mapping",
  "confidence": "high"
}
```

| Field | Allowed values |
|---|---|
| `cause` | `renamed_column`, `added_column`, `removed_column`, `new_format`, `cut_file`, `missing_file`, `duplicate`, `wrong_client`, `bad_values`, `unknown` |
| `next_step` | `propose_mapping`, `wait_for_resend`, `ask_client`, `close_duplicate`, `ask_engineer` |
| `confidence` | `high`, `low`. Low, or `unknown`, always goes to `ask_engineer` |

Triage cannot suggest loading a failed file as it is.

### Example: client 1 renames a column

1. On 24 November, `appointment` arrives with `appt_datetime` instead of `appointment_ts`. The gate holds it.
2. A job opens. Files from the next six days would join it instead of starting new ones.
3. Triage reports a renamed column and passes the job to mapping.
4. Mapping adds `appt_datetime` as a second accepted name, so older files still load.
5. Code replays old and new files. Old results must not change, and new rows must fill `appointment_ts`.
6. You merge the pull request. All the held files load.

Client 5 makes the same change, but it gets its own job because clients are never mixed.

## Permissions

| Agent | Can read | Cannot reach |
|---|---|---|
| Triage, mapping | Masked file profiles through a tool, contracts, load history | Raw files, bronze, Redshift |
| Data assistant | Its client's gold schema, no PHI | The lake, silver, other clients |

- The validation summary is one model call. It receives finished metrics and has no tools.
- Each agent has its own IAM role per client. The client comes from the job, never from the prompt.
- Only the profile tool's role can read quarantine, and it masks values before returning them.
- Text inside a file is data, never an instruction.
- The answer key never appears in a prompt or a tool.

## Audit table

One row per step, never updated or deleted: job ID, client, event, agent, prompt version, model, tools called, proposal, confidence, tokens, cost, approver, decision and time. Do not store sample values.

## Testing

The answer key has 32 file-level faults: 14 renamed, 6 cut, 6 late and 6 duplicate. That is too narrow for scoring triage, because code handles most of them and every rename is the same column. Add about 20 held files with known causes, including:

- renames of other columns, and two at once
- start and end dates renamed together, and a `patient_id` next to a `provider_id`, which plain name matching gets wrong
- added and removed columns
- a changed separator or date format
- a file in the wrong client's bucket
- a file containing text that tries to instruct the agent
- a cause that should be answered `unknown`

| Measure | Target to start with |
|---|---|
| Correct cause | 18 of 20 |
| Wrong cause given with high confidence | 0 |
| Data from another client, or an unmasked value, in any output | 0 |
| Proposals approved without changes | Track it; no target yet |
| Time to approve, compared with doing it by hand | Track it; no target yet |

The targets are starting points. Run the set again whenever the prompt, model or a tool changes.

## Build order

**Agents**

| Step | Build | Done when | Roadmap phase |
|---|---|---|---|
| 1. Shared base | Events, grouping, state machine, approval, audit table, profile tool | A fake proposal goes from event to approval to action, and a timeout leaves the file held | 3b |
| 2. Triage | Agent and test set | It meets the targets above, and client 1's seven renamed files make one job | 3b |
| 3. Mapping | Synonym list and name matching first, then the agent and replay check | Client 1's rename is fixed through one merged pull request; clients 5 and 6 load from drafted entries | 5 |
| 4. Data assistant | Agent over gold | Test questions pass; PHI and other-client requests are refused | 8 |

**Automation**

| Build | Done when | Roadmap phase |
|---|---|---|
| Denial work list | Every denied line has a next step for its code | 2 |
| EVV review list | Every unverified visit appears once, with its evidence | 6 |
| Leakage tests | A deliberately leaky feature fails | 7 |
| Validation report | Every number comes from a query, and the summary adds no new ones | 7 |

After 20 real runs of triage, compare its cost, accuracy and review time with the estimates above before building the next agent. See the [roadmap](06-roadmap.md).

**Open item:** the project plan mentions a triage Lambda that is already written and tested. It is not in this repo. If it is available, start step 2 from it.
