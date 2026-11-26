# Source-only review and fix-routing policy

Policy version: `source-review-v1`. This policy applies only to Source review (and the findings Source
remediation consumes from it); it does not replace Delivery's PR review policy.

## Accepted finding

A concrete, source-supported defect introduced or worsened by the PR, anchored to a
changed production/test source file. Include a reachable failure scenario and observable
consequence. Exclude requirements/plan compliance, CI status, stylistic preferences,
speculation and pre-existing issues. Independent validation must accept it explicitly.

## Project rule findings

Every review applies the workflow's core rules (unless the project switches one off with a
reason), and the project's own rules when it declares them (`review_knowledge`). A violation of a
rule by lines the PR adds or changes is an accepted finding even without a reachable failure
scenario. It cites its rule (`standard_ref`), normally uses `MAINTAINABILITY` (allowed only
with a rule), and goes through independent validation and the gate below like any finding.
Severity is normally LOW or MEDIUM for a `MANDATORY` rule and LOW for a `NICE-TO-HAVE` rule,
higher only when the violation also causes a concrete problem; the reviewer's severity stands.

- A violation of a `NICE-TO-HAVE` rule, unless HIGH, is routed `SUGGESTION`.
- A rule finding on lines the PR does not add or change is a non-blocking suggestion that is
  not validated (`outside_changed_lines`).
- Suggestions are optional: never automatically fixed and never blocking.
- Every applicable rule gets a verdict per changed file it covers; a rule and file left
  unassessed is a coverage gap.

The rules come from the trusted `repository_root`, never from the PR.

## AUTO_FIX

All conditions are mandatory for both LOW and MEDIUM severity:

- Sufficient source evidence (`evidence_sufficient`).
- Clear intended behavior (`intended_behavior_clear`).
- Local bounded scope (`localized_and_bounded`).
- Focused deterministic verification method (`deterministically_verifiable`).
- Confidence >= 0.90.
- No protected boundary detected by either the validator or context mapper.

## HUMAN_REQUIRED

Any failed condition, HIGH severity or protected category forces human handling.
Protected categories: `ARCHITECTURE`, `PUBLIC_API`, `DB_SCHEMA`, `AUTHN_AUTHZ`,
`CRYPTO_SECRETS`, `DATA_LOSS`, `CONCURRENCY`, `BUSINESS_RULES`, `INFRA_TOPOLOGY`,
`DEPENDENCY`. These represent material/sensitive changes, not every incidental use
of a dependency or business-domain identifier. Explicit mapper file-level classification
is conservative and applies to every finding on that file.

The orchestrator derives the route, reviewed HEAD and finding ID; agents cannot override
them. Missing/malformed required fields fail validation rather than defaulting to eligible.
Unsubstantiated candidates are rejected, not sent to a human as confirmed defects.

## Downstream obligations

Require current reviewed HEAD, assess coverage gaps, and verify the proposed fix.
Escalate expanding scope, ambiguous behavior, unsuccessful verification and repeated
findings. Never silently reinterpret `HUMAN_REQUIRED` as automatic eligibility.
No review result authorizes approval or merge. Re-review each changed HEAD; publishing
after the HEAD moved places only findings whose lines are unchanged and lists the rest
as needing a new review. What reaches GitHub is the human-edited draft, always as a
non-blocking `COMMENT` review, one per review run. A development agent never consumes a
`STALE` result; a person may publish one under the same per-finding check.
