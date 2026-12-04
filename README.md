# Agentic SDLC on CAO

This repository is a learning and validation project for an agentic software-development lifecycle built on AWS Labs CLI Agent Orchestrator (CAO). The maintained implementation lives under [.agentic-sdlc/](.agentic-sdlc/).

Current repository capabilities (2026-11-19):

- Planning (`sdlc_dev_plan`) retrieves and normalizes requirements, analyses the repository, authors a Development Plan, and performs an independent plan review before human approval. It supports developer guidance, review history, and warm starts from eligible non-converged candidates.
- Delivery (`sdlc_deliver`) implements an approved plan, runs configured verification commands, performs independent PR review and up to three remediation rounds, and prepares a human review package. Hybrid mode is the default: a supervisor assigns tasks to registered workers, independent tasks run at the same time in separate Git worktrees, and an integration pass follows. Single-implementer mode is also available. A run that ends `BLOCKED` can be resumed after a fix, keeping the tasks it finished. The agents that write code get the core and project rules for their files, and standards reviewers check the added code against them.
- Source review (`source_review`) reviews an existing GitHub pull request in an isolated snapshot and routes validated findings into `AUTO_FIX` or `HUMAN_REQUIRED` queues. Standards reviewers also check the PR against the workflow's core rules and the project's own coding standards, and optional findings go to a `SUGGESTION` queue. It produces feedback only; it does not apply fixes or run tests. A person edits the generated `review-draft.md` and publishes it with a separate command, as one non-blocking `COMMENT` review with comments beside the code.
- Source remediation (`source_remediate`) fixes selected eligible findings without a ticket, verifies and independently reviews the changes, then prepares local records for human review. A separate command can push the verified commit and post GitHub done replies.
- Follow-up on review comments (`source_followup`) judges, for every open comment the reviewer made on a PR, whether the developer's later changes address it (a reply alone never does), and reviews those changes for new problems. A person edits the drafted replies and posts them with a separate command; nothing is resolved, approved or changed in the code.

Python owns orchestration, validation, Git operations, verification and routing. Human approval is recorded separately for the reviewed plan and the delivered commit. Delivery produces local PR artifacts; it does not push, open a GitHub PR or merge.

The workflow source is modular. Installation copies it into a frozen, read-only library and gives CAO a small entry script per workflow, which checks the library before running it. The repository copy is the source of truth; installed CAO copies are deployment artifacts. This remains a learning prototype with [known enforcement gaps and planned hardening](#current-limits-and-planned-work).

## Quick start

Use Python 3.14 or newer, Git, the `cao` CLI, and a configured `claude_code` provider. The commands in these guides call `python3`; if your system `python3` is older, activate a 3.14 virtual environment first (for example `source .venv/bin/activate`). The workflows and guides are checked against locally installed CAO 2.5.4. Run the commands below from the repository root, with paths accessible on the CAO server host. Keep the repository's [Claude hook configuration](.claude/settings.json) and [write-scope hook](.claude/hooks/restrict-write-scope.py) in place.

Start the server in a separate terminal:

```bash
cao-server
```

Install the four planning profiles, then the workflow. The planning installer does not install profiles:

```bash
for profile in context-normalizer planning-analyst plan-author plan-reviewer; do
  cao profile validate ".agentic-sdlc/cao/profiles/$profile.md"
  cao install ".agentic-sdlc/cao/profiles/$profile.md"
done
bash .agentic-sdlc/cao/workflows/install.sh "$PWD"
```

Run the local PAY-DEMO-001 fixture, replacing the example run ID with a fresh one on each invocation:

```bash
BASELINE_SHA=$(git rev-parse --verify HEAD)
cao workflow run sdlc_dev_plan --wait --json \
  --run-id plan-PAY-DEMO-001-1 \
  --input ticket_id=PAY-DEMO-001 \
  --input repository_root="$PWD" \
  --input source_dir="$PWD/agentic-sdlc-local-inputs/PAY-DEMO-001" \
  --input baseline_sha="$BASELINE_SHA" \
  --input base_branch=main \
  --input max_review_rounds=3
```

The default `local_fixture` source adapter retrieves files without network access; the workflow still uses the configured model provider. The optional `jira_confluence_live` adapter uses credentials supplied through environment variables. It has been tested against a local fake server, not a real Atlassian tenant. See the [Planning guide](agentic-sdlc-docs/workflows/planning.md).

Only a passing independent review publishes a plan with outcome `AWAITING_HUMAN_APPROVAL`. A run that cannot converge or needs a human decision returns `AWAITING_HUMAN_CLARIFICATION` and preserves a non-approvable candidate under `agentic-sdlc-records/<ticket>/candidates/<run-id>/`. Read its `human-needed.json`, then use `guidance_file` and, where eligible, `resume_from` for a new run. CAO's `completed` state alone does not mean a plan is ready to approve.

## Approve the plan, then deliver

After `AWAITING_HUMAN_APPROVAL`, a human reads the published plan and records the decision. Approval binds the reviewed plan's SHA-256, repository baseline and any developer guidance:

```bash
python3 .agentic-sdlc/scripts/approve_plan.py --repository-root "$PWD" --ticket-id PAY-DEMO-001 \
  --decision APPROVED --approved-by "<your name>" --reference "<ticket or review link>"
```

Install the five delivery profiles, then the workflow:

```bash
for profile in code-supervisor implementer pr-reviewer standards-reviewer remediator; do
  cao profile validate ".agentic-sdlc/cao/profiles/$profile.md"
  cao install ".agentic-sdlc/cao/profiles/$profile.md"
done
bash .agentic-sdlc/cao/workflows/install_deliver.sh "$PWD"
```

Use a clean checkout with an existing base branch and exclusive access while Delivery runs. It switches to `sdlc/<ticket>` and commits source changes there. Run it with a fresh run ID:

```bash
cao workflow run sdlc_deliver --wait --json --run-id deliver-PAY-DEMO-001-1 \
  --input ticket_id=PAY-DEMO-001 --input repository_root="$PWD" --input base_branch=main
```

Add `--input implementation_mode=single` to use one implementer. The default hybrid mode runs tasks that do not depend on each other at the same time, each in its own Git worktree (at most four; `--input hybrid_max_parallel=1` runs them one after another).

When Delivery reaches `AWAITING_HUMAN_REVIEW`, read `agentic-sdlc-records/PAY-DEMO-001/human-review-brief.md` and review the branch before recording a human decision:

```bash
python3 .agentic-sdlc/scripts/record_pr_approval.py --repository-root "$PWD" --ticket-id PAY-DEMO-001 \
  --decision APPROVED --approved-by "<your name>" --reference "<review link or note>"
```

This decision is bound to the exact reviewed commit. Delivery leaves the checkout on its delivery branch. See the [Delivery guide](agentic-sdlc-docs/workflows/delivery.md) for outcomes, recovery and approval rules.

A run that ends `BLOCKED` keeps its finished work: fix the cause on the delivery branch, commit, and run Delivery again with `--input resume=true` (see [Resume a `BLOCKED` run](agentic-sdlc-docs/workflows/delivery.md#resume-a-blocked-run)).

## Review an existing pull request

Source review runs independently of Planning and Delivery. GitHub mode additionally needs authenticated `gh` and Git HTTPS read access on the server host:

```bash
bash .agentic-sdlc/cao/workflows/install_source_review.sh "$PWD"
cao workflow run source_review --wait --json --run-id source-review-pr42-1 \
  --input repository_root="$PWD" \
  --input pr_url=https://github.com/OWNER/REPO/pull/42
```

Replace the PR URL and run ID. This installer includes its six profiles and refuses to overwrite an existing workflow or profile; use the [Source-review guide](agentic-sdlc-docs/workflows/source-review.md) for upgrades, local fixture mode and optional publication. Results are `code-review.json`, `comments.md` and the editable `review-draft.md` under `agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/`; the working files stay in `.agentic-sdlc/runtime/source-review/<run-id>/`.

Eligible Source review findings can be fixed with the ticket-independent
[`source_remediate` workflow](agentic-sdlc-docs/workflows/source-remediation.md). It creates a local branch,
verifies each batch and independently reviews the result. Records use
`agentic-sdlc-records/source-remediation/pr-<number>-<run-id>/`. After reviewing the fixes, use the separate
publisher to optionally push the verified commit and post GitHub done replies.

After the developer answers the published comments and pushes changes, the
[`source_followup` workflow](agentic-sdlc-docs/workflows/source-review-follow-up.md) judges whether each comment
was addressed and reviews the changes since. Install it after Source review, whose standards profile it reuses; its
installer adds its own two profiles:

```bash
bash .agentic-sdlc/cao/workflows/install_source_followup.sh "$PWD"
cao workflow run source_followup --run-id followup-pr42-1 \
  --input repository_root="$PWD" \
  --input pr_url=https://github.com/OWNER/REPO/pull/42
```

Results go to `agentic-sdlc-records/source-review/<repo>-pr<N>/followup-<run-id>/`; a person edits the drafted
replies and posts them with a separate command.

## Configure for your project

The sample application lives under `app/`. `.agentic-sdlc/` is common to every project; what differs per project lives in [`agentic-sdlc-project.json`](agentic-sdlc-project.json) at the repository root:

- `source_roots`: the directories where generated source is written, committed and diffed (default `["app"]`);
- `write_profiles`: which agent profiles may write there;
- `verification`: the commands that verify a change, so use your own build and test commands;
- `review_knowledge` (optional): the project's own coding standards, as rule files in `agentic-sdlc-pr-review-kb/`, which Delivery's and Source review's standards reviewers check and Delivery's authors follow. See [Project rules for the reviewers](agentic-sdlc-docs/reference/project-rules.md);
- `core_rules` (optional): core rules switched off, each with a reason. The workflows ship a few core rules (no change-history comments, no commented-out code, generic helpers outside business modules, TODOs with a ticket or owner) that apply to every project. See [Core rules](agentic-sdlc-docs/reference/project-rules.md#core-rules);
- `agent_settings` (optional): the provider and model each agent profile runs on, as a default and per profile. See [Provider and model per agent profile](agentic-sdlc-docs/reference/agent-settings.md).

The common [`.agentic-sdlc/cao/specialists.json`](.agentic-sdlc/cao/specialists.json) holds `workers` and `skills`, the specialists Delivery can assign work to. A skill is available only when the project defines its verification suites.

Agents cannot edit either file. An invalid file, or a per-project key set in both, stops Delivery and denies all source writes instead of falling back to `app/`. Verification commands are configured separately from the source roots. Planning gives the roots to its agents, and the plan reviewer flags tasks outside them, but a human should still check that the plan's tasks fit the permitted directories before approval.

The shipped registry has one general `developer` worker and AngularJS/Spark skills. This repository's project file defines their suites, which need project files and toolchains beyond the Python payment fixture. See [source roots](agentic-sdlc-docs/workflows/delivery.md#source-roots), the [registry reference](agentic-sdlc-docs/workflows/delivery.md#registry-reference) and the [specialist/skill extension guide](agentic-sdlc-docs/workflows/hybrid-delivery.md).

Project-file, registry, skill and contract edits are read from the repository on subsequent runs. After changing Python workflow code, reinstall all five workflows (they share one library); after changing profiles, reinstall them before the workflows. See [build and install](agentic-sdlc-docs/build-and-install.md) for validation-only commands and installed-copy comparisons.

## Repository layout and verification

| Path | Purpose |
|---|---|
| `.agentic-sdlc/` | Embeddable workflow modules, installers, profiles, registry, skills and runtime contracts |
| `.claude/` | Repository hook and its configuration |
| `agentic-sdlc-docs/` | Operating guides, references and dated verification records |
| `agentic-sdlc-local-inputs/` | Local requirements and source-review fixtures; demonstration records |
| `agentic-sdlc-records/<ticket>/` | Durable plans, approval records, delivery evidence and non-converged candidates |
| `agentic-sdlc-records/source-review/`, `source-remediation/` | Source review results (report, comments, editable draft, publication receipt), follow-up results (`followup-<run-id>/` beside them) and Source remediation records |
| `.agentic-sdlc/runtime/` | Detailed per-run evidence, ignored by Git |
| `app/` | Python payment-service example |
| `tests/` | Workflow, integration, packaging and hook tests |

Run the workflow suite (the installed library is these modules byte for byte), then the sample application tests:

```bash
python3 -m unittest discover -s tests -v
python3 -m unittest discover -t app -s app/tests -v
```

These tests simulate agent responses and CAO transport; local HTTP fixtures need socket access. Real CAO/provider checks are recorded separately in the [verification records](agentic-sdlc-docs/README.md#verification-records), including the latest [agent settings check](agentic-sdlc-docs/verification/agent-settings-live.md).

## Current limits and planned work

The [hardening plan](hardening-plan.md) is proposed work, not implemented protection. Current limitations include:

- Agents are instructed to write one answer file, but hooks permit the broader runtime subtree; exact per-step answer authorization is still planned.
- Delivery checks baseline ancestry, which does not detect all changes that could invalidate an approved plan. Clean-source and empty-index preconditions are currently enforced for hybrid mode, not consistently for single mode.
- Without `resume=true`, a run on an existing `sdlc/<ticket>` implements the plan again on top of it instead of refusing. A resume checks the recorded commits and file overlap with the base branch, not the full drift gate the hardening plan describes.
- Verification runs application code and tests in host subprocesses; the agent write hook does not sandbox that execution. Delivery also shares its checkout and has no enforced run isolation.
- Human PR decisions are local records, not verified GitHub reviews. Remote PR creation and deployment automation are outside the current implementation. Parallel workers own files by declaration only: the hook confines each worker to its worktree and the source roots, not to its listed files.

See [future versions](future-versions.md) for remaining gaps, mitigation directions and reassessment criteria, including planning/source-root alignment and failure reporting, and the parked
[step-output plan](agentic-sdlc-docs/plans/step-output-observability.md): an informative line per step on the CAO
screen instead of `Written.`, and a progress log of checked facts.

## Where to read next

- [Workflow overview and repository layout](agentic-sdlc-docs/architecture.md)
- [Modular workflow build, validation, and installation](agentic-sdlc-docs/build-and-install.md)
- [Planning workflow](agentic-sdlc-docs/workflows/planning.md)
- [Delivery workflow: running, configuring and approving](agentic-sdlc-docs/workflows/delivery.md)
- [Delivery contract](.agentic-sdlc/contracts/delivery-workflow.md)
- [Hybrid delivery and specialist/skill extension guide](agentic-sdlc-docs/workflows/hybrid-delivery.md)
- [Source-review workflow](agentic-sdlc-docs/workflows/source-review.md)
- [Source remediation and GitHub done replies](agentic-sdlc-docs/workflows/source-remediation.md)
- [Follow-up on review comments](agentic-sdlc-docs/workflows/source-review-follow-up.md)
- [CAO profiles](agentic-sdlc-docs/reference/agent-profiles.md)
- [Documentation map](agentic-sdlc-docs/README.md)
- [Payment-service fixture](app/README.md)
