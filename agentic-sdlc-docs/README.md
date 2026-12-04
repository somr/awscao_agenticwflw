# Documentation map

Start with the [project README](../README.md) for the quick start and current capabilities. Use this index to find detailed guides, specifications and evidence.

## Guides

| To… | Read… |
|---|---|
| Understand components, workflow relationships and deployment | [Architecture and diagrams](architecture.md) |
| Read the diagrams: which steps are a person, an agent or Python | [Reading the diagrams](architecture.md#reading-the-diagrams) |
| Locate tooling, records and runtime evidence | [Layout and evidence lifecycle](architecture.md#layout-and-evidence-lifecycle) |
| Build, validate, install or upgrade workflows | [Build and install](build-and-install.md) |
| Run the workflow test suites | [Tests](build-and-install.md#tests) |
| Plan work, supply guidance, warm-start or approve a plan | [Planning](workflows/planning.md) |
| Deliver a plan, resume a blocked delivery, configure source roots or record a delivery decision | [Delivery](workflows/delivery.md) |
| Review an existing PR or publish feedback | [Source review](workflows/source-review.md) |
| Fix eligible review findings without a ticket and publish done replies | [Source remediation](workflows/source-remediation.md) |
| Check whether the developer addressed the review comments, and review the changes since | [Follow-up on review comments](workflows/source-review-follow-up.md) |
| Extend Delivery with workers, skills or verification toolchains | [Specialists and skills](workflows/hybrid-delivery.md) |
| Install or change agent profiles and providers | [Agent profiles](reference/agent-profiles.md) |
| Inspect the answer protocol and write hook | [Agent answers and write scope](reference/write-scope-hook.md) |
| Give the reviewers the project's own coding standards | [Project rules for the reviewers](reference/project-rules.md) |
| Choose the provider and model of each agent profile | [Provider and model per agent profile](reference/agent-settings.md) |
| Check current enforcement boundaries and limitations | [Enforcement and human authority](architecture.md#enforcement-and-human-authority) |

## Contracts and policies

- Runtime contracts: [Planning](../.agentic-sdlc/contracts/planning-workflow.md), [Context package](../.agentic-sdlc/contracts/context-package.md), [Delivery](../.agentic-sdlc/contracts/delivery-workflow.md).
- Runtime policies: [Governance](../.agentic-sdlc/policies/governance.md), [PR review](../.agentic-sdlc/policies/pr-review.md).
- Source-review specifications: [Contract](contracts/source-review-workflow.md), [Policy](policies/source-review.md).
- Source-remediation specifications: [Contract](contracts/source-remediation-workflow.md), [Policy](policies/source-remediation.md).
- Schema: [Planning Context](../.agentic-sdlc/schemas/planning-context.schema.json).

## Templates

- [Development Plan](../.agentic-sdlc/templates/development-plan.md)
- [Plan approval record](../.agentic-sdlc/templates/plan-approval-record.json)
- [Human Review Brief](../.agentic-sdlc/templates/human-review-brief.md)
- [Planning Context example](templates/planning-context.example.json)
- [Developer guidance](templates/developer-guidance.md)

## Plans

Proposed work and remaining gaps:

- [Workflow hardening plan](../hardening-plan.md)
- [Future versions and reassessment criteria](../future-versions.md)

Implementation design history; use the workflow guides above for current operating instructions:

- [Planning guidance and warm start](plans/planning-guidance-and-warm-start.md)
- [Configurable source roots](plans/configurable-source-roots.md)
- [Source review comments alongside the code](plans/source-review-inline-comments.md)
- [Consistent agent profiles](plans/profile-consistency.md)
- [Parallel hybrid workers](plans/parallel-hybrid-workers.md)
- [Source remediation](plans/source-remediation.md)
- [Consolidation and follow-ups](plans/consolidation-and-follow-ups.md)
- [Resume a BLOCKED Delivery run](plans/delivery-resume.md)
- [Per-suite verification timeouts and repair turns](plans/verification-timeouts-and-repair-turns.md) (planned)
- [Project knowledge for the reviewers](plans/reviewer-knowledge.md)
- [Follow-up on review comments](plans/source-review-follow-up.md)
- [Frozen workflow library and prompt files](plans/workflow-library-and-prompt-files.md) (prompt files deferred)
- [Provider and model per agent profile](plans/per-project-agent-settings.md)
- [Core rules shipped with the workflows](plans/core-rules.md) (planned)
- [Step output and progress log for observability](plans/step-output-observability.md) (parked)

## Verification records

- [Modular refactor validation](verification/modularity-verification.md)
- [Source-review live verification](verification/source-review-live.md)
- [Source-remediation verification and remaining live checks](verification/source-remediation.md)
- [Follow-up on review comments live verification](verification/source-review-follow-up-live.md)
- [Hybrid delivery live verification](verification/hybrid-delivery-live.md)
- [Configurable source roots live verification](verification/configurable-source-roots-live.md)
- [Parallel workers worktree spike](verification/parallel-workers-spike.md)
- [Parallel workers live verification](verification/parallel-workers-live.md)
- [Consolidated branch live verification](verification/consolidation-live.md)
- [Activity-based answer wait spike](verification/activity-wait-spike.md)
- [Delivery resume live verification](verification/delivery-resume-live.md)
- [Frozen workflow library spike](verification/workflow-library-spike.md)
- [Frozen workflow library live verification](verification/workflow-library-live.md)
- [Per-call model spike](verification/agent-settings-spike.md)
- [Provider and model per agent profile live verification](verification/agent-settings-live.md)

## Examples

- [Payment-service application](../app/README.md)
- [PAY-DEMO-001 requirements fixture](../agentic-sdlc-local-inputs/PAY-DEMO-001/)
- [PAY-DEMO-001 records of a complete Planning and Delivery cycle](../agentic-sdlc-records/PAY-DEMO-001/) (the delivered code is on the local branch `archive/sdlc-PAY-DEMO-001-deliver10`, not on `main`)
- [Source-review fixture instructions](workflows/source-review.md#local-fixture)
