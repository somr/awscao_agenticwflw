# Plan: make it visible what a source review posts to GitHub

Status: **planned 2026-12-04, decisions D1-D8 agreed.** Nothing is built. Round 1 is Source review only; the
follow-up workflow is round 2 (D7).

## 1. Why

When a reviewer works through a source review run, it is hard to tell which findings will be posted to the pull
request, where they will land, and what text the PR author will see:

- the only switch is `publish="yes"` inside an HTML comment, which every Markdown preview hides, and every finding
  starts as `yes`;
- "Needs your decision" lists the `HUMAN_REQUIRED` findings. That is about who fixes a finding, not about publishing,
  and `AUTO_FIX` findings are posted too but are missing from that summary (run `source-review-settings-2`: two
  finding blocks, "Needs your decision (1)");
- `comments.md`, the file that looks like "the comments", is never posted and does not say so;
- part of what is posted does not look posted: the collapsed "Review details" block (route, routing reasons,
  confidence) goes to the PR author, and coverage gaps are always appended to the general comment;
- where each finding lands (beside the code, general comment, held) is known only when the check command runs, and
  that command prints finding IDs and the raw JSON request;
- after publishing, `publication.json` is a raw GitHub API dump, and edits made after posting are reported only on
  stderr.

## 2. Facts checked in the code (2026-12-04, `main` `7471deb`)

| Fact | Where | Consequence |
|---|---|---|
| The draft is written by `render_draft`; each finding block is `draft_comment(finding)` between `<!-- finding id=… publish=… anchor=… reason=… -->` and `<!-- end finding -->`; the general block is `<!-- general -->` … `<!-- end general -->` | `sdlc_workflows/source_review.py` `render_draft`, `draft_comment` | The new visible format (D1) is a change to these two functions. |
| The publish tool parses the draft strictly, with line-numbered errors, and requires every finding block to stay | `scripts/publish_source_review.py` `parse_draft` | The parser accepts both the old and the new form (D1), never a mix in one draft. |
| `source_review.py` is in the frozen workflow library; the publish script is a repository script | `cao/build_library.py`, `.agentic-sdlc/scripts/` | Changing the draft needs a library rebuild, a Source review reinstall by its upgrade procedure and a new CAO plan approval. The script change needs nothing installed. |
| Nothing else reads `review-draft.md`; Source remediation reads only `publication.json`; the follow-up finds posted findings by the hidden `cao-source-finding` token, not by the text | `source_remediation.py:215`, `review_threads.py`, `review_comments.finding_comment_marker` | Changing the draft's visible text and trimming the details block (D2) does not break the follow-up or remediation, as long as the token stays at the end of each posted comment. |
| `comments.md` is hashed at run time (`comments_sha256`) and checked by the publish tool | `source_review.main`, `publish_source_review.load` | A banner in `comments.md` must be written by the run, never added afterwards. |
| The check command already computes, per finding, `INLINE`, `GENERAL` (with reason), `HELD` (with status) or `OMITTED` | `publish_source_review.plan_review` `decisions` | The readable preview (D5) only renders what is already decided; no new placement logic. |
| A rerun of `--publish` reuses the existing review and keeps the first receipt; later draft edits set `unpublished_draft_edits` | `publish_source_review.publish` | `published.md` (D6) is written from the receipt, so a rerun rewrites the same content. |
| The follow-up draft has the same hidden markers (`<!-- reply item=… verdict=… publish=… -->`, `<!-- new-finding … -->`) and its own "Review details" block | `sdlc_workflows/followup_draft.py` | Same problem; round 2 (D7). |
| Tests pin the draft's shape: `## Needs your decision (1)`, round trip of `draft_comment`, line-numbered errors | `tests/test_source_review.py` around lines 280-400, 600, 959, 1011 | These tests change with step 1. |

## 3. Decisions (agreed 2026-12-04)

| # | Question | Decision |
|---|---|---|
| D1 | How the switch looks | A visible heading per finding is the switch: `## SR-ab5e24916c80c15d · HIGH · Publish: yes · Where: app/billing/cart.py:RIGHT:4-9`, with an optional ` · Reason: …` when `Publish: no`. `Where:` takes the same values as today's `anchor` (`path:RIGHT\|LEFT:start-end` or `general`). The general block also gets a visible heading, `## General comment (posted as the review's main text)`. Blocks still end with the invisible `<!-- end finding -->` / `<!-- end general -->`, so text after a block is never swallowed. The parser still accepts the old HTML markers, so earlier runs stay publishable. |
| D2 | The collapsed "Review details" block | Post only what the author needs: the finding ID, category, evidence, failure scenario and consequence (and the rule, for rule findings). Route, routing reasons and confidence stay in the local records. The block's summary becomes "Details". |
| D3 | Coverage gaps | Stay forced into the general comment. The draft lists them under "Always posted". |
| D4 | Default for new findings | Stays "every finding posted". A per-project setting (`all` / `human_required` / `none`) is a later round. |
| D5 | Check-command output | A readable summary on stdout, one line per finding with ID, severity, title and outcome (beside the code at path:lines / in the general comment, with why / held, with status / not posted, with your reason). It also writes `publication-preview.md` in the results folder, rendering what the PR author will see: the general comment, then each comment under its file and lines. Overwritten by every check. The raw request JSON moves behind `--json`. |
| D6 | After publishing | `--publish` writes `published.md` in the results folder: the review's link, the commit it was posted at, and per finding its outcome and the link to its comment. When the run was already published, the check command starts with "Already published at <link>; draft edited since: yes/no; publishing again posts nothing." |
| D7 | Follow-up workflow | Round 2, with the same pattern, after round 1 is live-verified. |
| D8 | Live verification | Fixture run, then a real test PR, including a real publish, so the preview can be compared with what GitHub shows. Ask before posting. |

### Detail decided while planning (tell me if you disagree)

- **The top of the draft has no "posted" column.** A table generated at run time would go stale as soon as you change
  a heading, which is the drift D1 avoids. The top of the draft instead says how many findings are set to be posted by
  default, lists every finding with its severity, route and what that route asks of you, and lists what is always
  posted (summary, coverage gaps, suggestions) and what is never posted (`comments.md`, the rules table, rejected and
  merged candidates). The current state per finding is in the headings, which also show in an editor's outline view,
  and the full picture is in `publication-preview.md`.
- **"Needs your decision" is replaced** by that list, so `AUTO_FIX` findings appear too.

## 4. Steps

1. **Draft format (D1, D3).** `render_draft`: the new top section, visible headings for the general block and each
   finding. `parse_draft`: accept the new headings with strict, line-numbered errors (bad `Publish:` value, malformed
   `Where:`, `Reason:` with `Publish: yes`, unknown or repeated ID, mixed old and new forms) and keep accepting the
   old form. Tests: round trip of the new form, every error, an old-form draft still publishes the same request.
2. **What is posted and the audit copy (D2).** `draft_comment` without route, routing reasons and confidence.
   `render_comments` starts with "Audit copy, never posted to GitHub. What is posted is controlled by
   review-draft.md; check it with …", and each finding gets a line "Draft default: posted beside the code at …" or
   "… in the general comment: <reason>". Tests: posted bodies hold no route or confidence and still end with the
   finding token.
3. **Check output (D5).** Readable summary with titles, `publication-preview.md`, `--json`. Tests: one case per
   outcome (inline, general by choice, general because outside the diff, held, omitted), and the preview matches the
   request body and comments exactly.
4. **After publishing (D6).** `published.md` from the receipt, on first publish and on reuse; the "already published"
   line in check mode. Tests with the existing GitHub fakes.
5. **Docs.** `workflows/source-review.md`: "Review and publish a pull request, step by step", "The draft",
   "Publishing to GitHub", "Results" (new files), "Situations and what to do". `contracts/source-review-workflow.md`
   where it names the result files.
6. **Live verification (D8)**, smallest first:
   - the local fixture run: the draft renders with headings in a Markdown preview; the check command reports a
     fixture cannot be published;
   - a new test PR on the test repository (as PR #3): review run, then in the draft set one finding to
     `Publish: no` with a reason and one to `Where: general`; check; read `publication-preview.md`; **ask you**;
     publish; compare GitHub with the preview and `published.md`; rerun `--publish` to see the reuse path;
   - a follow-up run on that PR: it still finds the posted findings (token unchanged, D2 trimmed text only);
   - publish an earlier run's old-form draft in check mode only: it still parses.
7. **Reinstall** Source review from `main` by its upgrade procedure, and check it with "Check that CAO matches the
   repository" in `build-and-install.md`. The other workflows are not touched in this round.

## 5. Out of scope

- The follow-up draft and its publish tool (round 2, D7).
- A per-project default for publishing (D4, later).
- Editing a review already posted on GitHub. Posted reviews are never edited; a new run publishes a revised review.

## 6. Progress log

- 2026-12-04: plan written, D1-D8 agreed.
- 2026-12-04: step 1 built (visible headings, "What this draft posts" overview, parser accepting both forms with
  line-numbered errors). The `draft_comment` part of step 2 (D2) went in with it, so the draft's "Never posted"
  line is true. 469 tests pass. Offline check on the real run `source-review-pr3-1`: its `code-review.json`
  rendered in the new form parses to the same switches and general comment as its original old-form draft. Not yet
  installed or live-run.
- 2026-12-04: step 2 built: `comments.md` starts with an "Audit copy, never posted" banner and each finding says
  where the draft starts it ("Draft default: posted beside the code at …" or "… in the general comment (reason)").
  469 tests pass.
- 2026-12-04: Source review reinstalled by its upgrade procedure (library `ba79ad7b2163e071`; the other four
  workflows already differed from `main` and were left alone), plan approved by the user. Live fixture run
  `source-review-visibility-1` (Claude Code): completed; the draft has the overview table with both findings (HIGH
  `HUMAN_REQUIRED` ownership check, MEDIUM `AUTO_FIX` slice), visible headings that parse to the expected switches,
  no route or confidence in any posted body; `comments.md` starts with the audit-copy banner and shows each draft
  default; the publish tool refuses the fixture ("nothing to publish to"), as expected.
- 2026-12-04: step 3 built: the check command prints one line per finding with its title and where it goes, writes
  `publication-preview.md` (the exact request quoted: general comment, each comment under its file and lines, then
  what is not posted), and prints the request JSON only with `--json`. Found and fixed while testing: a finding the
  review itself placed in the general comment (it cannot go beside the code) was labelled "Placed in the general
  comment by the reviewer" in the posted text; it now keeps the review's reason. 471 tests pass. Offline check with
  the fixture run's real data (stand-in PR file list, one finding set to `Publish: no`): summary and preview correct.
  The check against a real PR is part of step 6.
- 2026-12-04: step 4 built: `--publish` writes `published.md` (review link, commit, and per finding its outcome
  and comment link; a reuse without a receipt says the outcomes are unknown and lists the comments found), and
  prints it instead of the receipt JSON (`--json` adds the receipt). The check command starts with "Already
  published: <link>. Draft edited since: no / yes (NOT on GitHub) / unknown", printed before the check so it shows
  even when the PR is closed. Printing `published.md` instead of the JSON was not in D6; it follows D5. 474 tests
  pass. Live check is part of step 6.
- 2026-12-04: step 5 done: `workflows/source-review.md` (results tree, step-by-step flowchart and steps 3-5 and 7,
  situations table, "The draft", "Publishing to GitHub", older-draft note under "Upgrading") and the outputs
  paragraph of `contracts/source-review-workflow.md`. The follow-up guide is unchanged (round 2).
- 2026-12-04: merged to `main` and pushed at the user's request **before step 6**. Not yet verified live: the check
  command, `publication-preview.md`, `--publish`, `published.md` and the "Already published" notice against a real
  PR, and a follow-up run on comments posted with the trimmed text. Verified so far: unit tests, offline runs on
  real records (PR #3 draft and receipt, fixture run data) and the live fixture run. Installed Source review is
  `main` (library `ba79ad7b2163e071`). Round 2 (the follow-up draft, D7) is still to do.
