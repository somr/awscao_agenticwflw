# Source review workflow (`source_review`)

Source review reviews an existing GitHub pull request and produces actionable feedback for a development agent
and a human reviewer. It is independent of Planning and Delivery: no Jira ticket, approved plan, CI result or
delivery manifest is needed.

It reads source. It does not fix code, run tests, assess requirements compliance or deployment readiness,
approve a pull request or merge it. It writes local artifacts, including an editable publication draft. A
person reviews and edits the draft, then runs a separate command that posts it as one non-blocking `COMMENT`
review, with a comment beside the code for each finding it can place.

## At a glance

| | |
|---|---|
| Registered name | `source_review` |
| Agents | Context Mapper, Correctness Reviewer, Security Reviewer, Standards Reviewer (with [core or project rules](#project-rules)), Finding Validator, Feedback Author (six profiles) |
| Done by Python | Pinning the PR, exporting the source, the routing gate, placing findings in the diff, rendering the artifacts, publication |
| Requires | A GitHub PR URL, or a local committed repository in fixture mode |
| Human gate | A person edits `review-draft.md` and runs the publish command; a person decides the `HUMAN_REQUIRED` findings. Nothing approves, requests changes on or merges the PR. |
| Results | `agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/`; working files in `.agentic-sdlc/runtime/source-review/<run-id>/` |
| Write boundary | Each agent may write only the answer area of the run's isolated workspace, through a hook generated for that workspace |

## How it works

Shapes and colours show who does each step: see [Reading the diagrams](../architecture.md#reading-the-diagrams).

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    GH{{"GitHub PR<br/>or local fixture"}} --> A["Pin PR base and head,<br/>export the source"]
    A --> B(["Context Mapper"])
    B --> C(["Correctness Reviewer"])
    B --> D(["Security Reviewer"])
    B --> S(["Standards Reviewers<br/>(core and project rules, one per batch)"])
    C --> E(["Finding Validator"])
    D --> E
    S --> E
    S --> SG["Suggestions outside<br/>the changed lines"]
    E --> F{"Routing gate"}
    F --> G(["Feedback Author"])
    SG --> G
    G --> P["Placement in the diff"]
    P --> H[("code-review.json, comments.md<br/>and review-draft.md")]
    H --> I[("AUTO_FIX queue")]
    H --> J[("HUMAN_REQUIRED queue")]
    H --> SQ[("SUGGESTION queue<br/>(with rules only)")]
    H -.-> K[/"Person edits the draft<br/>and publishes it"\]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class A,SG,F,P py
    class B,C,D,S,E,G agent
    class H,I,J,SQ rec
    class K human
    class GH ext
```

1. **Context Mapper.** Accounts for every changed file, separates source and test files from out-of-scope material,
   and identifies callers and sensitive boundaries.
2. **Correctness Reviewer.** Traces changed behavior, edge cases, compatibility and test-source defects. A finding
   needs a concrete, reachable failure scenario.
3. **Security Reviewer.** Independently examines authorization, sensitive data, transactions, concurrency and
   resource lifetime.
4. **Standards Reviewers.** Only when the project has [rules](#project-rules): check the lines the PR adds or
   changes against the project's own coding standards, one call per batch of rules and files, and give every rule a
   verdict per file. A rule finding outside the lines the PR changes skips the validator and becomes a suggestion.
5. **Finding Validator.** Re-reads the source, checks guards and base and head behavior, rejects speculation,
   merges findings that share a root cause and reassesses fix eligibility. Every candidate gets an explicit
   acceptance, rejection or duplicate decision. It also merges coverage gaps that other agents reported in different
   words.
6. **Routing gate.** Python routes each validated finding, ignoring any route an agent supplied.
7. **Feedback Author.** Explains the accepted findings for the PR author. It cannot change routing or severity;
   Python renders the canonical evidence and routing.
8. **Placement.** Python decides which findings can go beside the code and writes the editable
   `review-draft.md` ([The draft](#the-draft)).

The specialist agents have separate contexts and are told not to consult each other's findings. The correctness,
security and standards reviewers run at the same time, at most `review_max_parallel` calls at once; each has a fixed
step ID and the results are merged in a fixed order, so the outcome does not depend on which finishes first. The
mapper runs before them and the validator and feedback author after them.

### Routing policy

A finding is `AUTO_FIX` only if every condition holds. Otherwise it is `HUMAN_REQUIRED`, with explicit reasons.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    F[("Validated finding<br/>(source evidence shows a defect the PR introduced or worsened)")] --> A1{"Severity LOW or MEDIUM?"}
    A1 -- no --> H["HUMAN_REQUIRED"]
    A1 -- yes --> A2{"Confidence at least 0.90?"}
    A2 -- no --> H
    A2 -- yes --> A3{"Intended behavior clear,<br/>fix local and bounded,<br/>a deterministic check exists?"}
    A3 -- no --> H
    A3 -- yes --> A4{"Protected boundary<br/>involved?"}
    A4 -- yes --> H
    A4 -- no --> AF["AUTO_FIX"]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class A1,A2,A3,A4,H,AF py
    class F rec
```

Protected categories include architecture, public API and event contracts, schema changes, authentication and
authorization, cryptography and secrets, data loss, concurrency and transactions, critical business rules,
infrastructure topology and significant dependency changes. The mapper's file-level protected classification is
conservative: it forces human handling even when a reviewer claims a local fix is eligible.

Unsupported speculation is rejected, not turned into a human defect. Coverage uncertainties are recorded
separately. A confirmed defect whose fix needs judgment stays a finding and goes to a human. Model confidence is an
estimate, not a calibrated probability: the gate enforces validated evidence fields and does not prove correctness.

| Finding | Route | Why |
|---|---|---|
| Off-by-one slice violates an explicit function contract | `AUTO_FIX` | Local change and a focused regression test |
| Missing owner check in account access | `HUMAN_REQUIRED` | Authorization boundary, whatever the patch size |
| Callers disagree about idempotency | `HUMAN_REQUIRED` | Intended behavior needs a decision |
| Suspicion contradicted by an existing guard | Rejected | No substantiated defect |

**Rule findings.** A finding from a standards reviewer cites a project rule (`standard_ref`) and uses the
`MAINTAINABILITY` category unless another fits better; only these findings may use it. A rule violation needs no
failure scenario. It goes through the same gate, so a file the mapper marks with a protected boundary still sends it
to a person. Two additions: a violation of a `NICE-TO-HAVE` rule, unless rated `HIGH`, is routed `SUGGESTION`, and a
rule finding on lines the PR does not add or change is a suggestion that is never validated (`outside_changed_lines`).
Suggestions are optional, never fixed automatically and never block.

The normative rules are in [the policy](../policies/source-review.md). The thresholds are fixed by
that policy and are not configurable.

## Before you run it

1. A running CAO server, the `cao` CLI and a configured `claude_code` provider.
2. Git and the GitHub CLI (`gh`) on the CAO server host. In GitHub mode `gh` needs read access to the PR, and Git
   needs HTTPS read access to its repository (`gh auth setup-git` is one way). The workflow never changes credentials.
3. The repository root and any fixture paths must be reachable **on the server host**.
4. Install the workflow and its six profiles:

   ```bash
   bash .agentic-sdlc/cao/workflows/install_source_review.sh "$PWD"
   ```

   The installer validates a small entry script, writes the shared workflow library under
   `~/.aws/cli-agent-orchestrator/sdlc-lib/` if that version is not there yet (never replacing one), and adds only
   `~/.aws/cli-agent-orchestrator/workflows/source_review.py` and the profiles `sdlc_source_mapper`,
   `sdlc_source_correctness`, `sdlc_source_security`, `sdlc_source_standards`, `sdlc_source_validator` and
   `sdlc_source_feedback`. It does not
   touch the other workflows, their profiles or the repository hook.

   It **refuses to overwrite** an installed `source_review` or any of the six profiles, so an ordinary reinstall
   cannot replace definitions another run is using. Installation is not transactional across the profile installs:
   if it fails part way, inspect the new names before retrying and do not delete unrelated profiles. To replace an
   installed version, follow [Upgrading](#upgrading).

CAO's profile validator may warn that `fs_write` is unrecognized. The Claude Code mapping supports it, and the
answer-file delivery relies on it. Do not silence the warning by granting `execute_bash`, `*` or broader tools.

### Upgrading

Because the installer never replaces an installed definition, an upgrade removes the old one first. CAO keeps each
installed profile as `agent-context/<name>.md`. `cao profile remove` only manages the local agent store
(`agent-store/`), so it cannot remove these profiles. Delete the files instead. Other workflows need not stop.

1. Wait until no `source_review` run is active (`cao workflow runs`).
2. Keep the installed workflow for rollback. The profiles can also be reinstalled from the repository.
3. Remove the installed workflow and the six profiles, then reinstall:

   ```bash
   CAO_HOME=~/.aws/cli-agent-orchestrator
   ROLLBACK=$(mktemp -d)
   cp -p "$CAO_HOME/workflows/source_review.py" "$CAO_HOME"/agent-context/sdlc_source_*.md "$ROLLBACK"/
   rm "$CAO_HOME/workflows/source_review.py"
   rm -f "$CAO_HOME"/agent-context/sdlc_source_{mapper,correctness,security,standards,validator,feedback}.md
   bash .agentic-sdlc/cao/workflows/install_source_review.sh "$PWD"
   ```

4. [Check that CAO matches the repository](../build-and-install.md#check-that-cao-matches-the-repository).

Runs made with an older version stay readable but may not be publishable: a run without `review-draft.md` needs a
new run. A draft whose blocks start with HTML markers (`<!-- general -->`, `<!-- finding id=… publish=… anchor=… reason=… -->`)
instead of headings is still accepted; edit `publish`, `anchor` and `reason` there.

Runs from before the results moved to `agentic-sdlc-records/` keep everything in their
`.agentic-sdlc/runtime/source-review/<run-id>/` folder; give that folder to the publish tool and to Source
remediation as before.

To roll back, remove the new files the same way and copy the saved ones back from `$ROLLBACK`. The paths are CAO's
defaults; `CAO_WORKFLOW_DIR` moves the workflows.

## Inputs

| Input | Required | Meaning |
|---|---|---|
| `repository_root` | yes | An existing directory where the run's results and working files are stored. Its working tree is not the review source. |
| `pr_url` | GitHub mode | A GitHub.com pull request URL. |
| `source_repository` | fixture mode | A local committed repository. |
| `base_sha`, `head_sha` | fixture mode | Exact 40-character commit SHAs. |
| `review_max_parallel` | no, default `4` | At most this many reviewer calls (correctness, security and the standards batches) run at the same time, 1 to 4. `1` runs them one after another. Recorded in `code-review.json`. |

Choose GitHub mode **or** fixture mode; mixing them is rejected. GitHub Enterprise, SHA-256 Git repositories,
configurable routing thresholds and automatic fixing are not supported.

## Run

Use a fresh run ID for every invocation.

```bash
cao workflow run source_review --run-id source-review-pr42-1 \
  --input repository_root="$PWD" \
  --input pr_url=https://github.com/OWNER/REPO/pull/42
```

Add `--detach` to submit without waiting, and follow only your run with `cao workflow status <run-id>`,
`cao workflow events <run-id> --follow` and `cao workflow result <run-id>`.

The review never touches your checkout:

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart LR
    PR{{"GitHub PR<br/>(may be from a fork)"}} --> OS[("Private bare object store<br/>for this run")]
    OS --> MB["Merge base to<br/>the pinned head"]
    MB --> EX["Export base and head files<br/>as plain data"]
    EX --> WS[("Isolated run workspace")]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class MB,EX py
    class OS,WS rec
    class PR ext
```

The PR is fetched into a private bare object store, the merge base is compared with the pinned head, and both trees
are exported as plain data. The developer repository is not checked out or fetched into, and uncommitted edits are
ignored. When the run completes, the base tip and head are checked again.

## Results

Each run has two folders. The results are what a person reads, edits and keeps; the working files are the
evidence behind them:

```text
agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/    results (not ignored by Git)
├── code-review.json       canonical, routed feedback
├── comments.md            full local review with commit-specific source links and the rules table (audit copy, never published)
├── review-draft.md        editable publication draft: each finding's heading says whether and where it is posted
├── publication-preview.md what the PR author would see; rewritten by every check, only after a check
├── publication.json       GitHub review receipt, only after publishing
└── published.md           what was posted where, with links, only after publishing

.agentic-sdlc/runtime/source-review/<run-id>/                working files (ignored by Git)
├── failure.json           only if orchestration failed
├── objects.git/           this run's private Git objects
├── publication.lock       only while publishing
└── workspace/
    ├── source/base/ and source/head/
    ├── diff.patch and snapshot.json
    ├── mapping.json, candidates.json, reported-gaps.json, adjudication.json, routed-findings.json
    ├── knowledge/          only with rules (core or project): rules/<RULE-ID>.md, index-b<k>.md and diff-b<k>.patch per batch, index.json
    └── .agentic-sdlc/runtime/<role>/    each agent's answer, raw output and stabilization log
```

`<repo>` is the repository's name without its owner, lower-cased, with every run of other characters replaced by
`-` and cut to 30 characters; for example `OWNER/Payments_Service` PR 42 gives `payments-service-pr42`. A fixture run
uses `local-<first 12 characters of the head SHA>` instead. All runs on one PR share its folder, one subfolder per run.

The results are the only copy: the draft is edited there, the publish tool and
[Source remediation](source-remediation.md) are given that folder, and they find the working files by run ID. The
workflow does not commit the results; commit them where you keep review records. Keep the working folder for as long
as you may publish, move or remediate the run: publishing a moved PR needs its object store and mapping, and
remediation re-checks every validated finding against it. There is no global "latest review".

`code-review.json` contains:

- `schema_version`, `policy_version` and `run_id`;
- `snapshot`: the PR identity, the base, head and merge-base SHAs and the changed paths;
- `status`: `REVIEWED` or `STALE`. Neither means the PR is approved;
- `coverage_status`: `COMPLETE` or `INCOMPLETE`, with explicit `coverage_gaps`. These are the snapshot's own gaps
  plus the agents' gaps after the Finding Validator merges reworded duplicates. Python checks that every reported
  gap is kept, merged or matched to a snapshot gap, so none is lost;
- `draft_sha256`, which shows whether `review-draft.md` was edited before publication;
- `findings`, each with location, `placement` (see below), severity, confidence, trigger, evidence, consequence, fix direction,
  verification method, eligibility fields and routing reasons;
- `queues.AUTO_FIX` and `queues.HUMAN_REQUIRED`: finding IDs; with rules (core or project) also `queues.SUGGESTION`;
- with rules, `suggestions` (rule findings outside the lines the PR changes) and `standards`: the project rule files
  with their SHA-256, `core` (the library id, the core rule files with their SHA-256 and the disabled core rules with
  their reasons), the settings, the applicable and skipped rules, the batches with their rules and files,
  `verdicts` per rule, `file_verdicts` per rule and file (the standards reviewers' answers, before validation),
  `not_assessed` as "RULE in file", `rules` (every enabled rule with its title, level, rule file, `source` (`core`
  or `project`) and the changed files it covers, empty when it does not apply) and `not_accepted` (per rule, the reported violations the Finding
  Validator rejected or merged as duplicates, with its reason);
- `review_max_parallel`;
- `comments_sha256`, which the publish tool checks so that an altered `comments.md` audit copy is detected.

Each finding carries a `stable_id` and `reviewed_head_sha`. The ID hashes the PR identity, path, symbol, category
and failure scenario, but not the head or line numbers, so it survives moved lines. A reworded scenario or a renamed
file or symbol can get a new ID, and there is no semantic reconciliation across runs, so an ID missing from a later
review does not prove that its defect was fixed.

## When a run stops early

| Outcome | Meaning | What to do |
|---|---|---|
| `status: STALE` | The base tip or head moved, or the PR closed, before completion. | A development agent must not act on it. A person can still publish it if the PR is open; see [When the PR moves](#when-the-pr-moves). |
| `coverage_status: INCOMPLETE` | Some files could not be reviewed (binary or non-UTF-8 files, control files, symlinks, submodules, files over 2 MB, or more than 100 MB per tree), or a project rule was not assessed for a file. | Assess the `coverage_gaps` before treating the review as complete. An empty findings list can still be `INCOMPLETE`. |
| The run fails and `failure.json` exists | Orchestration failed, for example incomplete agent execution or a diff over 2 MB (which fails instead of being truncated). | Keep the evidence and use a fresh run ID. |
| The run fails at once, with no working folder | The project rules in `repository_root` are invalid (see [Project rules](../reference/project-rules.md#writing-a-rule-file)), or an input is invalid. | Fix the rule file or the project file, then run again. |
| A reused run ID is refused | Each run creates its directory exclusively; reuse and resume are deliberately refused. | Use a fresh ID. |

`COMPLETE` means no gaps were reported within a source-only review; it is not proof of correctness.

## Human decisions

A person decides what reaches the pull request. The workflow never posts anything by itself.

### Review and publish a pull request, step by step

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    RUN[["1. source_review runs<br/>(started by a person)"]] --> OUT{"2. Person checks<br/>the run outcome"}
    OUT -- "failed" --> FAIL[/"Read failure.json,<br/>start a new run"\]
    OUT -- "completed" --> DRAFT[/"3. Open review-draft.md:<br/>What this draft posts"\]
    DRAFT --> DEC[/"4. Decide and edit each finding"\]
    DEC --> PREV{"5. Check: is every finding<br/>posted where you want it?"}
    PREV -- "no" --> DEC
    PREV -- "yes" --> PUB[/"6. --publish"\]
    PUB --> GH[/"7. Check the PR on GitHub<br/>and published.md"\]
    GH --> NEXT[/"8. New commits on the PR:<br/>start a new run"\]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class RUN wf
    class OUT,FAIL,DRAFT,DEC,PREV,PUB,GH,NEXT human
```

1. **Run the review** with a fresh run ID (see [Run](#run)). The command follows the run until it finishes, which
   usually takes a few minutes. Ctrl-C stops following but does not cancel the run.
2. **Check the outcome.** `cao workflow status <run-id>` shows each stage. CAO shows only the stage states, not the
   review, so open the results folder `agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/`. If it is missing and
   the working folder `.agentic-sdlc/runtime/source-review/<run-id>/` contains `failure.json`, the run failed: read the
   error, keep the folder, and start a new run with a new ID
   (see [When a run stops early](#when-a-run-stops-early)).
3. **Open `review-draft.md`.** It starts with **What this draft posts**:
   - how many findings are set to be posted (all of them, until you change a heading);
   - a table of every finding with its severity, route and what the route asks of you;
   - the findings set to the general comment because they cannot go beside the code, with the reason;
   - what is always posted (the general comment, any suggestions in it, and the coverage gaps) and what is never
     posted (`comments.md`, candidates rejected or merged on validation, and each finding's route and confidence).

   Then comes the general comment, then one block per finding, most important first. Each finding's heading is its
   switch, for example `## SR-4a25c4154b177682 · HIGH · Publish: yes · Where: app/payment_service/callback_controller.py:RIGHT:31-34`,
   so it shows in a Markdown preview and in an editor's outline. `comments.md` has the same findings with full
   evidence and routing; it is an audit copy and is never posted.
4. **Decide each finding and edit the draft** (the format is under [The draft](#the-draft)):

   | Finding | What to decide |
   |---|---|
   | `HUMAN_REQUIRED` | Whether the finding is right and how to word it. It touches a protected area (security, data, public contracts, …), is high impact, or needs a judgment. Keep it, reword it, or set `Publish: no` with a ` · Reason: …` if it is wrong. |
   | `AUTO_FIX` | The same decision. The label only means the fix looks local, clear and checkable. Nothing fixes it automatically; the PR author does. |
   | Set to the general comment | Whether it can go beside the code after all: point `Where:` at changed lines of the same problem, for example the deleted line itself. |
   | `SUGGESTION` | Whether to publish it. It comes from a `NICE-TO-HAVE` project rule; suggestions outside the changed lines are listed in the general comment. |
   | Coverage gaps | Whether a gap matters for this PR. They are always added after the general comment; add your own remarks there. |

5. **Check.** Run the command without `--publish`. It reads the PR from GitHub, posts nothing, says where each
   finding goes, and writes `publication-preview.md` in the results folder:

   ```text
   Beside the code: 2; general comment: 1; held: 0; not posted by you: 1; draft edited: yes; PR moved since review: no
     SR-4a25c4154b177682 HIGH "Missing or empty signature skips webhook HMAC verification": posted beside the code at app/payment_service/callback_controller.py:RIGHT:31-34
     SR-8b13c2d84bef47ad MEDIUM "Refund amount is not checked against the payment": posted in the general comment (lines 5-6 are not within one changed section of the current diff)
     SR-2099424d7bc27b2e LOW "Retry counter is never reset": NOT posted: Publish: no (false positive)

   What the PR author would see: agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/publication-preview.md
   Nothing was posted. Run again with --publish to post it.
   ```

   A finding is posted beside the code, posted in the general comment (with the reason), held because the code
   changed (see [When the PR moves](#when-the-pr-moves)), or not posted because you set `Publish: no`.
   `publication-preview.md` quotes exactly what `--publish` would send: the general comment with the coverage gaps,
   then each comment under its file and lines, then what is not posted. If something is not where you want it,
   edit the draft and check again. Draft mistakes are reported, with the line number where there is one. `--json`
   also prints the exact request. If the run is already on GitHub, the output starts with `Already published: <link>`
   and whether the draft was edited since.
6. **Publish** with `--publish`. It creates one `COMMENT` review containing the general comment and every comment
   beside the code. It never approves the PR or requests changes, so it does not block the PR.
7. **Check the result** on the PR's *Files changed* tab. The command prints what was posted where, with links,
   which is also saved as `published.md`; the full receipt is `publication.json` (see
   [Publishing to GitHub](#publishing-to-github)).
8. **Afterwards.** A posted review is never edited or deleted by the tool. Each run publishes once: running
   `--publish` again for the same run reuses its review, and draft edits made after posting are reported as not
   published. When the author pushes fixes or you want to publish a revised review, start a **new run**; it posts
   its own review. Each comment beside the code is a conversation that someone resolves in GitHub's UI.

### Situations and what to do

| Situation | What you see | What to do |
|---|---|---|
| The PR moved after the review | Preview says `PR moved since review: yes`; some findings `HELD` | Publish what is still current, or start a new run first. See [When the PR moves](#when-the-pr-moves). |
| The PR moved during the review | `code-review.json` has `status: STALE` | You can still publish; the same per-finding check applies. Start a new run if many findings are held. |
| A finding was held as `CONTEXT_CHANGED` | Its lines are unchanged but a related file changed | Look at the change. If it does not affect the finding, publish with `--include-context-changed`. |
| The draft is rejected | `review-draft.md: line N: …` | Fix that line. Keep the headings' format and the `<!-- end … -->` lines; do not delete a finding's block, set `Publish: no`. |
| The run is already on GitHub | The check starts with `Already published: <link>. Draft edited since: …` | Publishing again posts nothing. Start a new run to publish a revised review. |
| You edited the draft after publishing | `review-draft.md changed after the review was posted; those edits are NOT on GitHub`, also in `published.md` | Start a new run to publish a revised review, or comment on GitHub yourself. |
| GitHub rejected the review | `Not published: GitHub rejected the review, so nothing was posted …` | Read GitHub's reason, fix it (often an anchor), and rerun; nothing was half-posted. |
| No access to the PR | `Not published: GitHub request failed …; check gh auth status …` | Log in with `gh auth login`. Publishing needs pull-request write permission. |
| The PR is closed | `Not published: PR is closed` | Nothing can be published. |
| A previous publication crashed | `publication.lock exists …` | Check the PR on GitHub for this run's review, then delete `publication.lock` (in the run's working folder; the message gives its path) and rerun. |
| A fixture run | `This run reviewed a local fixture …` | Fixture runs are for trying the workflow; they cannot be published. |
| A run from before the draft existed | `This run has no review-draft.md …` | Start a new run with the current workflow. |

### The draft

Python places each finding before anything is written. A finding goes **beside the code** (`placement.mode` is
`INLINE`) only when its whole line range falls inside one changed section of the diff, on its side: the head is
GitHub's `RIGHT`, the base (deleted lines) is `LEFT`. GitHub accepts comments only there. Every other finding goes in the
**general comment**, with a link to its lines at the reviewed commit and the reason.

Only the general comment and the finding blocks of `review-draft.md` are read; the overview at the top is guidance
for you. Each block starts with a visible heading and ends with an `<!-- end … -->` line:

```markdown
## General comment · posted as the review's main text

Summary, editable. Add your own remarks here.
<!-- end general -->

## SR-4a25c4154b177682 · HIGH · Publish: yes · Where: app/payment_service/callback_controller.py:RIGHT:31-34

**Missing or empty signature skips webhook HMAC verification** (HIGH)

Editable text addressed to the PR author, ending with a collapsed "Details" block.
<!-- end finding -->
```

A finding's heading is `## <id> · <severity> · Publish: yes|no · Where: <place>`, optionally followed by
` · Reason: …` when `Publish: no`. In the draft you can:
- edit any text under the headings;
- set `Publish: no`, optionally with ` · Reason: why`, to leave a finding out;
- change `Where:` to other lines inside the diff, as `path:RIGHT|LEFT:start-end` (for example the deleted line
  itself, `path:LEFT:37-37`);
- send a finding to the general comment with `Where: general`.

You cannot add findings, change a severity, or delete a block: the tool refuses all three. Everything under a
finding's heading is posted, including the collapsed "Details" block (the finding ID, category, failure scenario,
evidence and consequence). The route, routing reasons and confidence are not in the draft; they stay in
`comments.md` and `code-review.json`, which are never changed. The draft's hash shows whether it was edited.

### Publishing to GitHub

```bash
RUN_DIR=agentic-sdlc-records/source-review/repo-pr42/source-review-pr42-1

# Check the draft: where each finding goes, and publication-preview.md. Reads GitHub, posts nothing.
python3 .agentic-sdlc/scripts/publish_source_review.py "$RUN_DIR"

# Post it.
python3 .agentic-sdlc/scripts/publish_source_review.py "$RUN_DIR" --publish
```

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart LR
    CMD[/"Person runs<br/>publish_source_review.py"\] --> PARSE["Strict parse"]
    DR[("review-draft.md<br/>(edited by a person)")] --> PARSE
    PARSE --> PR{"PR head or base<br/>moved?"}
    PR -- no --> LOC["Check each location<br/>against GitHub's current diff"]
    PR -- yes --> CUR["Per finding: are its lines<br/>unchanged at the new head?"]
    CUR --> LOC
    LOC --> REVW{{"GitHub: one atomic COMMENT review,<br/>general comment + comments beside the code"}}
    REVW --> REC[("publication.json receipt<br/>and published.md")]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class PARSE,PR,LOC,CUR py
    class DR,REC rec
    class CMD human
    class REVW ext
```

Before posting, the tool checks every location against GitHub's own diff for the PR (`pulls/{n}/files`). A location
that no longer fits moves to the general comment instead of failing the review. The general comment and all
comments beside the code are then created in **one request**, so a large PR produces one notification and never
ends up half-posted. If GitHub still rejects the request, nothing is posted and a rerun is safe.

Guarantees:
- The review is always `event=COMMENT`. The tool never approves, requests changes, dismisses, edits, deletes or
  resolves anything. An allow-list refuses any other GitHub call.
- One review per run. The review carries a hidden marker with the run ID and the reviewed base and head. Running
  `--publish` again for the same run finds that review and reuses it; a new run posts its own.
- A local exclusive lock in the run's working folder stops concurrent publication of the same run.
- `publication.json` records the review and the exact request sent (`request`): the general comment and every comment
  beside the code, including the notes the tool adds. It records the commit it was posted at, what happened to each
  finding (beside the code, general comment, held or omitted, with the reason), and whether the draft was edited.
  It also lists the comments as GitHub stored them (`comments`: ID, path, side, lines, commit and link), read back
  after posting. A rerun keeps the original record and sets `unpublished_draft_edits` when the draft changed after
  posting. If the review was posted without a receipt in this results folder, `request` is `null` and only the
  read-back comments are recorded.
- `published.md` says the same for a person: the review's link and commit, and per finding where it went, with a
  link to its comment. It notes draft edits made after posting, which are not on GitHub.

Publishing needs pull-request write permission for the `gh` account, and the review is posted as that account. If
branch protection requires **conversation resolution before merging**, each comment beside the code must be resolved
before the PR can merge; the general comment is not a thread. See [GitHub's create-review API](https://docs.github.com/en/rest/pulls/reviews#create-a-review-for-a-pull-request).

### When the PR moves

If the PR's head or base moved after the review started (including a `STALE` run), the tool fetches the new tips
into the run's private object store and checks each finding separately:

| Result | Meaning | What is published |
|---|---|---|
| `CURRENT` | The commented lines are identical at the new head, possibly shifted | The comment at the shifted lines on the new head, noting both commits |
| `CHANGED` | The commented lines were edited, or lines were inserted inside them | Listed in the general comment as needing a new review |
| `CONTEXT_CHANGED` | Lines unchanged, but a file the mapper related to them changed | Held like `CHANGED`, unless you pass `--include-context-changed` |
| `GONE` | The file was deleted or renamed | Listed in the general comment |

This proves only that the commented code is textually unchanged. A change elsewhere can still fix or invalidate a
finding; only a new review run can judge that.

### Using the result in a development workflow

A development agent should treat the artifact this way:

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    R[("code-review.json")] --> C{"status REVIEWED and<br/>checkout matches snapshot.head_sha?"}
    C -- no --> X["Do not use it:<br/>start a fresh run"]
    C -- yes --> Q{"Queue"}
    Q -- AUTO_FIX --> F(["Bounded fix by a development agent,<br/>verified in the development workflow"])
    Q -- HUMAN_REQUIRED --> HU[/"A person decides"\]
    F --> E{"Verified and<br/>still in scope?"}
    E -- no --> HU
    E -- yes --> CM["Commit, then run a new review<br/>against the new PR head"]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class C,X,Q,E,CM py
    class F agentw
    class R rec
    class HU human
```

1. Require `status == REVIEWED`, assess the coverage gaps, and confirm the checkout matches `snapshot.head_sha`.
   Never consume a stale or failed result automatically. Publishing a `STALE` result is different: a person
   publishes it and the per-finding check decides what is still current.
2. Take the findings in `queues.AUTO_FIX`, using their canonical evidence and verification method.
3. Attempt only the bounded fix and verify it in the development workflow.
4. Escalate to a person if the scope grows, the intended behavior is unclear, verification fails or the same finding
   persists. `HUMAN_REQUIRED` findings are never auto-fixed.
5. Commit and start a **new** review run against the new head, tracking repeated findings by stable ID and by comparison.

The [Source remediation workflow](source-remediation.md) implements this handoff without a ticket or approved
plan. It consumes the canonical review directory, preserves Source review eligibility and SHA binding, and
reuses Delivery's remediator and verification runner. Its dedicated independent fix reviewer assesses every
attempted finding and the resulting PR diff at each candidate HEAD. New findings remain human work.
The separate publisher can push verified fixes and reply to the original GitHub comments.

## Configuration

Source review's routing policy is fixed. What you choose is the mode, the inputs above and, optionally, project
rules and the provider and model of its agents (`agent_settings` in `repository_root`'s project file, never the PR's;
see [Provider and model per agent profile](../reference/agent-settings.md)). To try it without a real PR, use fixture
mode.

### Project rules

Source review applies the [core rules](../reference/project-rules.md#core-rules) from the installed workflow
library, and the project's own rules from `review_knowledge` in `agentic-sdlc-project.json` in `repository_root`,
never from the PR, so a PR that edits a rule file does not change the rules used to review it. `core_rules` in the
same file can switch a core rule off, with a reason. The rule files, their format, the settings and the batching are
described in [Project rules for the reviewers](../reference/project-rules.md).

- The rules whose patterns match a changed file are staged in the workspace (`knowledge/`), and each standards batch
  gets its index and its part of the diff (`knowledge/diff-b<k>.patch`).
- Rule findings on changed lines go to the Finding Validator with the other candidates, which accepts them when the
  added code violates the rule. Rule findings outside the changed lines become suggestions (see
  [Routing policy](#routing-policy)).
- A rule and file still without a verdict after the repair turn is reported as a coverage gap ("Rule X was not
  assessed in file") and makes the review `INCOMPLETE`.
- In `comments.md` and the draft, a rule finding shows its rule, whether it is a core or a project rule, and its
  level (`Rule: CORE-1 (core, MANDATORY)`); suggestions outside the changed lines have their own section in
  `comments.md` and are listed in the general comment.
- `comments.md` ends with a "Rules checked" table for the human reviewer, with one row per rule, core rules first:
  its rule file (`core: core_rules/<file>.md` for a core rule), whether it applies (the changed files its patterns match) and its result after validation. The
  result is `VIOLATED` with links to the accepted findings, `PASS` when every covered file was checked and no
  finding was accepted, or `NOT ASSESSED` with the files not checked; it also names suggestions outside the changed
  lines and reported violations the Finding Validator rejected or merged. `PASS` means no violation was found in the
  lines the PR adds or changes, not that the whole file complies. The table is written once by the run: the draft
  and the published review do not contain it, and findings it lists may later be dropped or reworded in the draft.
  A core rule the project switched off has a row "Disabled by project: <reason>".
- [Source remediation](source-remediation.md) points its remediator and fix reviewer at the rules the review staged.

Without `review_knowledge` the core rules still apply. Only when the project has no rules of its own and switches
off every core rule does no standards step run; the results then have no `standards`, `suggestions` or `SUGGESTION`
queue, and the table says that no rules applied.

### Local fixture

The fixture contains a clearly bounded off-by-one regression and a missing authorization check. The script creates
its own repository and never modifies an existing one:

```bash
# Prints source_repository, base_sha and head_sha for the command below.
python3 agentic-sdlc-local-inputs/source-review/create_fixture.py /tmp/my-source-review-fixture

cao workflow run source_review --run-id source-review-fixture-1 \
  --input repository_root="$PWD" \
  --input source_repository=/tmp/my-source-review-fixture \
  --input base_sha=BASE_SHA_FROM_FIXTURE \
  --input head_sha=HEAD_SHA_FROM_FIXTURE
```

Expect the slice defect to be `AUTO_FIX` and the missing ownership check to be `HUMAN_REQUIRED`. Agent wording,
candidate counts and duplicate handling can differ. The run writes a `review-draft.md` you can read, but fixture runs
cannot be previewed or published, because there is no GitHub PR.

## Safety boundaries

- PR source never supplies active hooks or agent settings. Agent-control files are excluded, and symlinks and
  submodules are not materialized. Reviewer profiles get no shell, network or subagent tools. A generated, trusted hook
  allows writes only inside the run workspace's answer tree; see [Agent answers and write scope](../reference/write-scope-hook.md).
- The hook is a write guard, not an operating-system read sandbox. The review agents run under the configured provider
  account and inherit its global configuration. Use a dedicated provider account or container if you must isolate
  a hostile repository.
- Both snapshots are UTF-8 text exports; whatever cannot be exported becomes a coverage gap.
- Project rules come from `repository_root`, not from the PR, and core rules from the installed library; their
  SHA-256 (and the library id) are recorded in `code-review.json`.
- Incomplete agent execution never becomes an empty review. A JSON or contract defect gets one repair attempt;
  an execution failure writes `failure.json` to the working folder, creates no results folder and fails the CAO run.
- Only this run's step terminals are cleaned up. The workflow never restarts the CAO server, cleans up shared
  terminals or modifies the reviewed repository. In `repository_root` it only adds this run's results and working
  folders.

## Tests

The suite covers routing overrides, contracts, validation accounting, deduplication, source export from real Git
commits, preservation of a dirty checkout, write-guard symlink escapes, the pipeline with and without rules (batches, per-file verdicts, suggestions, core rules and the opt-out), parallel reviewers, coverage
propagation, placement in the diff, draft parsing and reviewer edits, the GitHub call allow-list, the per-finding
check after the PR moves (with real Git commits), publication retries, the results and working folders (naming,
publishing from the results folder, refusing the wrong folder or another run's report) and failed-run evidence:

```bash
python3 -m unittest discover -s tests -v
bash -n .agentic-sdlc/cao/workflows/install_source_review.sh
```

The hook tests need local socket access. The live fixture and a live test PR with planted defects exercise the CAO,
provider and GitHub integration, including publication. They do not replace the regression suite or measure review
accuracy across real PRs. The [live verification record](../verification/source-review-live.md) has results and limits.

## See also

[Follow-up on review comments](source-review-follow-up.md) · [Delivery](delivery.md) · [Agent profiles](../reference/agent-profiles.md) · [Project rules](../reference/project-rules.md) ·
[Source-review contract](../contracts/source-review-workflow.md) · [Source-review policy](../policies/source-review.md)
