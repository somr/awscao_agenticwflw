# Workflow contract — source review

## Purpose and boundary

Review an existing PR's source and test code for introduced or worsened defects.
Produce evidence-based feedback routed to automatic fixing or human handling.
The workflow does not implement fixes, execute project code/tests, assess a plan or
CI, approve/merge a PR, or publish comments without a separate explicit command run
by a person.

## Inputs and immutable evidence

GitHub.com PR URL plus a server-accessible artifact root; alternatively, a local Git
repository and exact base/head SHAs for fixtures. Pin both tips; review merge-base to
HEAD. Source exports, diff and agent answers are isolated per unique run ID.

## Required stages

Context mapping → independent correctness, security and (when the repository declares
project rules) standards reviews, run in parallel → independent candidate
validation/deduplication → deterministic eligibility gate → feedback authoring. Standards
reviews give every applicable rule a verdict per changed file it covers; rule findings outside
the changed lines become unvalidated, non-blocking suggestions.
Source semantics are agent decisions; routing, JSON validation, provenance and artifact
publication are deterministic orchestration. Account for every changed path, every
candidate and every reported coverage gap. Reject unsupported findings; retain coverage
limitations separately, merging only gaps that describe the same limitation.

## Outputs and states

`code-review.json`, `comments.md`, `review-draft.md` and, after publication, `publication.json`
and `published.md` are the run's results, written once to `agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/`;
the check command also writes `publication-preview.md` there, a view it rewrites on every check;
candidate decisions and step evidence stay in the Git-ignored runtime folder of the same run ID.
Python places each finding beside the code only when its range lies within one changed
section of the diff on its side; otherwise it goes in the general comment. The draft is
the only human-editable artifact: each finding's visible heading says whether it is posted
(`Publish: yes|no`) and where (`Where:`), and every finding is posted unless set to `no`.
The audit artifacts are never modified and never posted; a finding's route and confidence
are not posted. Publication
creates one `COMMENT` review per run and never approves or requests changes. After the
PR moves, including a `STALE` run, a finding is placed only if its lines are textually
unchanged at the new head; a closed PR cannot be published.
Successful orchestration emits `REVIEWED` or `STALE`, independently of coverage
`COMPLETE`/`INCOMPLETE`. Execution failure writes `failure.json` and fails the run.
A result with no findings is not an approval. Moving either PR tip invalidates currency.

Every accepted finding includes stable identity, reviewed HEAD, source location,
category/severity/confidence, failure scenario, evidence, consequence, remediation
direction, suggested verification, eligibility conditions, route and routing reasons; a rule
finding also its rule (`standard_ref`) and level. Routes are `AUTO_FIX`, `HUMAN_REQUIRED` and,
for project rules only, `SUGGESTION`.
Apply [source-review policy](../policies/source-review.md).

## Development handoff

Automatic eligibility permits a bounded attempt; the development workflow owns fixes,
verification and escalation. `HUMAN_REQUIRED` findings remain human work. New commits
require new review runs. Cross-run ID matching is best-effort; absence is not resolution.

See [installation and usage](../workflows/source-review.md).
