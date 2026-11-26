# Plan: core rules shipped with the workflows

Status: **done 2026-11-26: steps 1-5 built, steps 1-3 and the wording fix live-verified**. D1-D11 settled (D4 delegated by the user); the section 6 questions answered 2026-11-26.

## 1. Why

Every rule a reviewer enforces today comes from the project (`review_knowledge` in `agentic-sdlc-project.json`).
Some good practices hold for almost any codebase, for example "no change-history comments". Each project has to
write them again, and a project without `review_knowledge` gets no standards review at all.

The goal: a small set of **core rules** that ships with the workflows and is enforced in every project, using the
same machinery as project rules (batches, a verdict per rule and file, the Finding Validator, routing by level, the
rules table in `comments.md`, the implementer guidance in Delivery). A project can switch off a core rule, but only
with a recorded reason.

## 2. Facts checked in the code (2026-11-26, `main` `a632ccc`)

| Fact | Where | Consequence |
|---|---|---|
| One loader feeds Source review, Delivery and the follow-up | `review_knowledge.load_review_knowledge`, called in `source_review.main`, `delivery.py:860`, `source_followup.main` | Merging core rules in the loader reaches all three. Source remediation reads the rules Source review staged (`knowledge/`), so it follows. |
| Without `review_knowledge` the loader returns `None`, and no standards step runs | `load_review_knowledge` | With core rules this case changes: the loader returns the core rules alone (D3). |
| Rule ids match `[A-Z][A-Z0-9]*-[0-9]+` | `RULE_HEADING` | Core ids are `CORE-1`, `CORE-2`, ... (D6). A prefix like `CORE-NAMING-1` does not fit the format. |
| A rule lists only positive globs (`Applicable files`), matched with `PurePosixPath.full_match` | `parse_rules`, `select_rules` | Generated, vendored and test code cannot be excluded deterministically today (D4). |
| Rule files must be listed in `review_knowledge.files` and live in `agentic-sdlc-pr-review-kb/` | `validate_knowledge_settings` | Core rules need their own source, outside the project's folder (D7). |
| `max_rules`, `max_files` and the batch limits come from `review_knowledge` with defaults | `KNOWLEDGE_LIMITS` | Core rules need a rule for which limits they count against (D8). |
| The library build accepts only `.py` modules and `prompts/**/*.md`; anything else stops the build | `build_library.library_files` | The build must also accept the core rule files (D7). |
| The library id hashes every library file, and CAO's plan id hashes the installed entry that names the library | `build_library.build_library`, CAO `plan_identifier` | A change to a core rule gives a new library id, a reinstall and a new CAO plan approval. That is the intended audit trail. |
| The project file's allowed keys are listed twice: `source_config.PROJECT_KEYS` and the write-scope hook's copy, with a parity test | `source_config.py:23`, `.claude/hooks/restrict-write-scope.py:98`, `tests/test_source_config.py` | The opt-out key must be added to both in the same commit, or the hook treats the project file as invalid and denies every source write. |
| Delivery's author guidance matches rule globs against the source roots generously (a folder matches any glob below it) | `review_knowledge.rule_may_apply`, `author_rules_guidance` | Core rules with `**/*.py`-style globs reach the implementer and the remediator in every project. |
| `comments.md` has a rules table with a Document column; `code-review.json` has `standards.rules` and `standards.files` | `source_review.rules_table`, `run_agents` | Core rules need a source label and an entry for disabled rules (D5). |

## 3. Decisions

| # | Question | Decision |
|---|---|---|
| D1 | Can a project switch off a core rule? | **Agreed 2026-11-26: yes, with a reason.** New project-file key `core_rules`: `{"disabled": [{"id": "CORE-3", "reason": "Helpers stay beside their callers in this codebase"}]}`. The reason is required (1-500 characters). An unknown id or a repeated one is an error that stops the run before any agent, so a typo cannot silently keep a rule on. Accepted in the project file and the registry like the other project keys. A disabled rule is recorded with its reason and shown in the rules table as `Disabled by project: <reason>`. |
| D2 | Overlap between a core rule and a project rule | **Agreed 2026-11-26: accept the duplication.** No automatic detection or merging. If both report the same code, the project amends or removes its own rule. |
| D3 | Always enforced | **Agreed 2026-11-26.** Every Source review, Delivery and follow-up run applies the enabled core rules, also in a project without `review_knowledge`. Rules that match no changed file cost nothing, as today. Only when there are no project rules and every core rule is disabled does the run behave as today without rules. |
| D4 | Which files core rules apply to | **Decided in this plan (delegated).** Per rule, globs for the most used languages: Python `**/*.py`; Java `**/*.java`; Kotlin `**/*.kt`; Scala `**/*.scala`; JavaScript `**/*.js`, `**/*.jsx`, `**/*.mjs`, `**/*.cjs`; TypeScript `**/*.ts`, `**/*.tsx`; C# `**/*.cs`; Go `**/*.go`. The two comment rules also cover C/C++ (`**/*.c`, `**/*.h`, `**/*.cpp`, `**/*.hpp`), PHP, Ruby, Rust and Swift; the placement rule does not, because those codebases rarely separate "domain" and "shared" modules the same way. **New optional section `Excluded files`** in the rule format (same `- \`glob\`` lines), available to project rules too: a file matching any excluded glob is not covered. Core rules use it for generated, vendored and minified code (`**/node_modules/**`, `**/vendor/**`, `**/third_party/**`, `**/generated/**`, `**/*.min.js`, ...) and, for the placement rule, for test code. Deterministic and recorded, rather than asking the reviewer to skip such files. |
| D5 | Recording | **Agreed 2026-11-26.** `code-review.json` (and the Delivery manifest and follow-up record) gain `standards.core`: the core rule files with their SHA-256, the library id, and the disabled rules with their reasons. Each rule entry gains `source`: `core` or `project`. In the rules table the Document column shows `core: core_rules/<file>.md`, core rules come first, and a disabled core rule has its own row. |
| D6 | Ids | `CORE-<n>`. A project rule whose id starts with `CORE-` is rejected at load time, so the two sets can never clash. Ids are never reused once a core rule is retired, so an old opt-out or record cannot point at a different rule. |
| D7 | Where the core rules live | `.agentic-sdlc/cao/sdlc_workflows/core_rules/*.md`, in the project rule format. `build_library.library_files` also accepts `core_rules/*.md`, so they are frozen into the library and covered by its id. They are read from the installed library at run time, never from the reviewed repository or the PR. |
| D8 | Limits | Core rules do not count against the project's `max_rules` or `max_files`: they are few and fixed, and a project at its limit should not lose rules because the workflow added some. Batching (`batch_max_rules`, `batch_max_kb`, `batch_max_files`) uses the project's settings, or the defaults without `review_knowledge`, and treats core and project rules alike. A test checks that every core rule fits the default `max_rule_kb`. |
| D9 | First core rules | **Agreed 2026-11-26 (answers 1 and 2).** Four: **CORE-1** no change-history comments (MANDATORY); **CORE-2** no commented-out code added (MANDATORY); **CORE-3** a new class, function or method that handles only a technical concern (logging, formatting, string/date/collection helpers, retries, I/O wrappers) and uses no domain types does not belong in a domain module; suggest a shared module (NICE-TO-HAVE, so a non-blocking suggestion; only new declarations, never edits); **CORE-4** a new TODO/FIXME/HACK/XXX names a ticket or an owner (NICE-TO-HAVE). Full texts in `core_rules/maintainability.md`, for your review after step 1. |
| D10 | Is the follow-up affected? | Yes, through the loader: its change check and judges see the core rules like project rules. No separate wiring beyond the record (D5). |
| D11 | Docs | A "Core rules" section in `reference/project-rules.md` (list, opt-out, `Excluded files`); the workflow guides (`source-review.md`, `delivery.md`, `source-review-follow-up.md`) say that core rules always apply; `build-and-install.md` mentions the library's `core_rules/`. |

## 4. Design

### Loading

`load_review_knowledge(repo)` becomes:

1. Read the core rules from the library package (`Path(__file__).parent / "core_rules"`), parse them with
   `parse_rules` and check their ids start with `CORE-`.
2. Read `core_rules.disabled` from the project settings (project file, else registry), validate it against the core
   ids and drop the disabled rules.
3. Read the project rules as today (if `review_knowledge` is set) and reject any project id starting with `CORE-`.
4. Return `None` only when both sets are empty. Otherwise return the merged rules, the settings (the project's or the
   defaults), the project files, the core files and the disabled list.

`select_rules` skips a file that matches an `Excluded files` glob of the rule before testing `Applicable files`.
Everything downstream (batches, staging, verdicts, routing, the rules table, author guidance) is unchanged apart
from the labels in D5.

### Opt-out validation

`core_rules` is added to `PROJECT_KEYS` in `source_config.py` **and** in the hook's copy in the same commit; the
parity test covers it. The shape is validated in `review_knowledge` (like `review_knowledge` itself), because the hook
only needs the key list.

### Records and table

- `standards.core = {"library_id", "files": [{"path", "sha256"}], "disabled": [{"id", "reason"}]}`.
- Each `standards.rules` entry gains `source`.
- `rules_table`: core rows first, then project rows, each group sorted by id; a disabled rule shows
  `Disabled by project: <reason>` in the Applies column and `—` as its result.
- Delivery's manifest and the follow-up record get the same `core` object.

## 5. Steps

Each step ends with the full test suite, a reinstall of the five workflows (the library id changes), your CAO plan
approval for the first run, and a live run where noted.

1. **Core rule files and loader.** Write `core_rules/maintainability.md` with CORE-1 to CORE-3; add `Excluded files`
   to the parser and to `select_rules`; merge core and project rules in the loader; reject `CORE-` project ids;
   extend `build_library`. Unit tests: parsing, exclusions, the merge, no project rules, the id clash, library
   contents, every core rule within `max_rule_kb`. **You review the three rule texts before step 2.**
2. **Opt-out.** `core_rules.disabled` in `source_config` and the hook copy, validation, the records (D5). Unit tests:
   valid and invalid opt-outs, unknown and repeated ids, hook parity, every rule disabled with no project rules (as
   today).
3. **Source review.** Rules table labels and disabled rows, `standards.core` in `code-review.json`, docs.
   **Live:** a small Java + Python fixture that adds a change-history comment, commented-out code, a TODO without
   a ticket and a logging helper in a domain package, run (a) with this repository's project rules, (b) with
   `core_rules` disabling CORE-3. Expect CORE-1 and CORE-2 violations, CORE-3 and CORE-4 as suggestions in (a), and
   CORE-3 as a disabled row in (b).
4. **Delivery and the follow-up.** Records, the author guidance, the follow-up's change check. Unit and integration
   tests on the manifest, the standards batch and the guidance text. **No live Delivery run** (answer 4: too slow
   and costly); the follow-up through its existing test path.
5. **Docs** (D11) and a final check that every workflow and profile matches the repository.

## 6. Questions answered 2026-11-26

1. **CORE-2 level:** MANDATORY.
2. **A fourth rule:** yes, CORE-4 (a new TODO names a ticket or an owner), NICE-TO-HAVE.
3. **This repository's COMMENTS-1:** removed from `agentic-sdlc-pr-review-kb/code-readability.md`; CORE-1 replaces it.
4. **Live Delivery run:** no. Delivery is covered by unit and integration tests; the live runs are Source review's.

Also settled 2026-11-26: the full rule texts are not copied into the docs. The docs list the core rules, and the
rules table and records name the core rule file.

## Progress

**Step 1, 2026-11-26 (branch `feature/core-rules`, not committed).**

- `core_rules/maintainability.md` with CORE-1 to CORE-4: per-language `Applicable files` (D4) and `Excluded files`
  for generated, vendored and minified code, plus test code for CORE-3.
- `review_knowledge.py`: optional `Excluded files` section (parsed like `Applicable files`; `rule_covers` checks
  both, used by `select_rules` and for files in `rule_may_apply`; folders stay generous); `load_core_rules` reads the
  library folder at call time; `load_review_knowledge` merges core and project rules (each tagged `source`), returns
  the core rules alone with default settings without `review_knowledge`, rejects `CORE-` project ids and does not
  count core rules against `max_rules`; `knowledge["core"]["files"]` carries the core file digests.
- `build_library.py` ships `core_rules/*.md`.
- `agentic-sdlc-pr-review-kb/code-readability.md`: COMMENTS-1 removed (answer 3); the follow-up fixture's expected
  result now names CORE-1.
- Tests: the Delivery harness and the loader tests run without core rules unless a test asks for them; new tests for
  the core rule format and sizes, exclusions, the merge, reserved ids, the library contents and a Delivery run with
  only core rules (standards batch, implementer guidance, verdicts). Full suite: 452 tests, OK.
- Not yet: opt-out (step 2), records and table labels (steps 2-3), docs (step 5). Until step 5 the workflow guides
  still say that without `review_knowledge` no standards step runs. No reinstall or live run yet.

**Steps 2-4, 2026-11-26 (branch `feature/core-rules`, not committed).** Rule texts approved by the user.

- Opt-out: `core_rules` added to `PROJECT_KEYS` in `source_config.py` and the hook copy (parity test compares the
  whole list); `review_knowledge.validate_core_opt_out` checks `{"disabled": [{"id", "reason"}]}` (known core id,
  once, reason 1-500 characters, no other keys); `load_review_knowledge` drops disabled rules and returns `None`
  only when no rule is left. `knowledge["core"]` = library id (from the installed `sdlc-lib/<id>/` path, `None` in a
  source checkout), core file digests, disabled rules with title, level, file and reason.
- Records: `standards.core` in Source review's `code-review.json`, the Delivery manifest, the follow-up report and
  the staged `index.json`; each `standards.rules` entry carries `source`.
- Rules table renamed "Rules checked": core rows first, document `core: core_rules/maintainability.md`, a disabled
  core rule shows `Disabled by project: <reason>`.
- Tests: opt-out (valid, empty, registry, every rule off, invalid shapes, both files), library id, audit index,
  hook accepts the key and still denies writes to the core rules, table ordering and disabled rows, Delivery manifest
  records the core rules. Full suite: 462 tests, OK.
- Installed library `12a55ce3d9ea3901` (all five workflows and profiles match the branch). Live runs on a fixture
  (Python `app/payments/refunds/refund_service.py` with a history comment, commented-out code and a TODO without a
  ticket; Java `RefundService.java` with a `logElapsed` helper, beside an existing `com.acme.common.logging.Timing`):
  - `source-review-core-rules-a1` (this repository: core rules + NAMING-1): CORE-1 and CORE-2 VIOLATED (routed to a
    human because the mapper marked refunds as business rules), CORE-3 VIOLATED as a suggestion pointing at
    `com.acme.common.logging.Timing`, CORE-4 VIOLATED as a suggestion, NAMING-1 PASS (Python file only); every core
    rule NOT_VIOLATED in the other file; comments hash checked; no table in the draft.
  - `source-review-core-rules-b1` (scratch project, no project rules, CORE-3 disabled): the same CORE-1/2/4
    results, CORE-3 as a disabled row with its reason, `standards.core.disabled` recorded, library id recorded.
- Found: the agents call core rules "project rule CORE-1" in author-facing text, because the prompts and the
  rendered "Project rule:" labels say "project". Fix proposed for step 5.

**Wording fix and step 5, 2026-11-26.**

- Wording: `review_knowledge.RULE_SOURCES_NOTE` ("Rules whose id starts with CORE- are the workflow's core rules ...
  Call a CORE- rule a core rule, never a project rule.") is in Source review's shared instructions (every agent),
  each batch index, the author guidance and the follow-up's workspace description; Delivery's standards prompt names
  both sources. Rendered labels are `Rule: CORE-1 (core, MANDATORY)` / `Rule: NAMING-1 (project, MANDATORY)` in
  `comments.md`, the review draft and the follow-up draft (`rule_label`). Gaps say "Rule X was not assessed in
  file"; the Delivery brief section is "Review rules (core and project)"; remediation's note says "Review rules".
  Profile texts unchanged (no profile reinstall).
- Docs: `reference/project-rules.md` (core rules section, switching a core rule off, `Excluded files`, reserved
  ids, trust and records), `workflows/source-review.md`, `delivery.md`, `source-review-follow-up.md`,
  `source-remediation.md`, `policies/source-review.md`, `architecture.md`, `build-and-install.md` and the root
  `README.md` (`core_rules` key). Links and anchors checked; every Mermaid diagram in the edited files parses
  (mermaid 11.17.2), except an unchanged sequence diagram in `architecture.md` that the headless check cannot load
  (same result on `main`).
- Tests: label and prompt-note tests; the parallel-order assertion in
  `test_without_rules_no_standards_step_runs_and_the_report_is_unchanged` made order-independent (it failed now and
  then because correctness and security finish in either order).
- Live check `source-review-core-rules-a2` (library `042bda2ba6e9159b`, same fixture and settings as a1): the agents
  write "Core rule CORE-1 does not allow ..."; every rendered label reads `Rule: CORE-<n> (core, <LEVEL>)` in
  `comments.md` and the draft; "project rule" appears only in the table's caveat naming the two sources. The
  rule outcomes match a1.

