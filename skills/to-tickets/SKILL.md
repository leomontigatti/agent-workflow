---
name: to-tickets
description: Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring its blocking edges, published to the project's issue tracker with native blocking links.
disable-model-invocation: true
---

# To Tickets

Break a plan, spec, or conversation into a set of **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it.

Read `docs/agents/issue-tracker.md` first: it says how this repo's tracker expresses specs, tickets, sub-issues and blocking; `~/.agents/workflow/labels/README.md` gives the labels.

## Process

### 1. Gather context

Work from whatever is already in the conversation context. If the user passes a reference (a spec path, an issue number or URL) as an argument, fetch it and read its full body and comments.

### 2. Explore the codebase (optional)

If you have not already explored the codebase, do so to understand the current state of the code. Ticket titles and descriptions should use the project's domain glossary vocabulary, and respect ADRs in the area you're touching; where an ADR and the code disagree, ask the user which stands.

Look for opportunities to prefactor the code to make the implementation easier. "Make the change easy, then make the easy change."

### 3. Draft vertical slices

Break the work into **tracer bullet** tickets. When the PRD carries winner comments from its prototype pass, cut the slices along the approved designs: each screen a winner settled is built as it shows.

<vertical-slice-rules>

- Each slice cuts a narrow but complete path through every layer (schema, API, UI, tests): vertical, not a horizontal slice of one layer
- A completed slice is demoable or verifiable on its own
- Each slice is sized to fit in a single fresh context window
- Any prefactoring should be done first

</vertical-slice-rules>

Give each ticket its **blocking edges**: the other tickets that must complete before it can start. A ticket with no blockers can start immediately.

**Wide refactors are the exception to vertical slicing.** A **wide refactor** is one mechanical change (rename a column, retype a shared symbol) whose **blast radius** fans across the whole codebase, so a single edit breaks thousands of call sites at once and no vertical slice can land green. Don't force it into a tracer bullet; sequence it as **expand–contract**. First expand: add the new form beside the old so nothing breaks. Then migrate the call sites over in batches sized by blast radius (per package, per directory), each batch its own ticket blocked by the expand, keeping CI green batch to batch because the old form still exists. Finally contract: delete the old form once no caller remains, in a ticket blocked by every migrate batch. When even the batches can't stay green alone, keep the sequence but let them share an integration branch that all block a final integrate-and-verify ticket; green is promised only there.

### 4. Quiz the user

Present the proposed breakdown as a numbered list. For each ticket, show:

- **Title**: short descriptive name
- **Blocked by**: which other tickets (if any) must complete first
- **What it delivers**: the end-to-end behaviour this ticket makes work
- **Out of scope**: what it leaves alone

Check each acceptance criterion first: name the observation that would show it false, and confirm from the code that it fails at the commit the implementer starts from. Rewrite one already true there, and move one only another ticket can satisfy to that ticket.

Ask the user:

- Does the granularity feel right? (too coarse / too fine)
- Are the blocking edges correct: does each ticket only depend on tickets that genuinely gate it?
- Should any tickets be merged or split further?

Iterate until the user approves the breakdown.

### 5. Publish the tickets to the configured tracker

Publish the approved tickets, one issue per ticket, in dependency order (blockers first) so each ticket's blocking edges reference real numbers. Use the tracker's native blocking relationship, make each ticket a sub-issue of the PRD, and give it the PRD's priority (or `needs-triage`) and type labels; assign one that needs hands-on work no agent can do to the user: the steps are in `docs/agents/issue-tracker.md` § Ticket operations. Two tickets that each add a migration get a blocking edge between them: run in parallel, they would collide on the migration's number or chain. When the repository has no remote yet, show the tickets to the user instead of publishing them.

Work the **frontier**: any ticket whose blockers are all done. For a purely linear chain that means top to bottom.

Never close or edit a parent issue.

<issue-template>

## Parent

The parent issue's title and tracker reference; omit the section unless the source was an existing issue.

## What to build

The end-to-end behaviour this ticket makes work, from the user's perspective, not layer-by-layer implementation.

## Acceptance criteria

- [ ] Criterion 1
- [ ] Criterion 2

## Out of scope

What a reader could take as part of this ticket and is not: a neighbouring screen, a cleanup,
data it must leave as it is. The implementer leaves each alone, and every reviewer of its PR
reports a hunk that touches one.

## Design

For a ticket that builds a screen the PRD's prototype pass settled: the `prototype/<PRD>` branch, the variant, and a link to its winner comment. Omit this section otherwise.

## Test seams

The seams from the spec's Testing Decisions that this ticket's behaviour is tested through, each with the check that proves it. The implementer tests only at these; when they are missing, it takes the spec's, or else picks seams by the `tdd` skill's § Seams and names them in its report.

## Blocked by

- A reference to each blocking ticket, or "None (can start immediately)". Omit this section when blockers were set as native edges.

</issue-template>

Avoid specific file paths or code snippets: they go stale fast. Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.
