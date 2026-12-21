---
name: to-spec
description: "Turn the current conversation into a spec and publish it to the project issue tracker: no interview, just synthesis of what you've already discussed."
disable-model-invocation: true
---

Synthesize what you already know, without interviewing the user.

A spec is for a build too big for one session, split across several: `to-tickets` cuts it into tickets and `implement-spec` builds them. Work one session can finish skips it and goes straight to the `implement` skill: there a spec buys nothing, and its synthesis is one more step where the model can drift from what the user said. When the conversation is about such work, say so and stop.

Read `docs/agents/issue-tracker.md` first: it says how this repo's tracker expresses specs, tickets, sub-issues and blocking; `~/.agents/workflow/labels/README.md` gives the labels.

## Process

1. Explore the repo to understand the current state of the codebase, if you haven't already. Use the project's domain glossary vocabulary throughout the spec, and respect any ADRs in the area you're touching; where an ADR and the code disagree, ask the user which stands.

2. Sketch out the seams at which you're going to test the feature. Existing seams should be preferred to new ones. Use the highest seam possible. If new seams are needed, propose them at the highest point you can. The fewer seams across the codebase, the better - the ideal number is one. Propose them as the `tdd` skill's § Seams says, with the user stories at risk as its behaviours at risk: each with the cheapest check that proves it, including the stories no test needs to cover.

Check with the user that these seams match their expectations.

3. Write the spec using the template below, then publish it as `docs/agents/issue-tracker.md` § Ticket operations says for a PRD, with a type label and the priority the user gave it (triaged means ready), or `needs-triage` when the user gave none.

<spec-template>

## Problem Statement

The problem that the user is facing, from the user's perspective.

## Solution

The solution to the problem, from the user's perspective.

## User Stories

A numbered list of user stories. Each user story should be in the format of:

1. As an <actor>, I want a <feature>, so that <benefit>

<user-story-example>
1. As a mobile bank customer, I want to see balance on my accounts, so that I can make better informed decisions about my spending
</user-story-example>

Done when every actor, flow and edge case the conversation named or the codebase read showed has its story.

## Implementation Decisions

A list of implementation decisions that were made. This can include:

- The modules that will be built/modified
- The interfaces of those modules that will be modified
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts
- Specific interactions

Leave out specific file paths and code snippets: they go stale fast.

Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it within the relevant decision and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

## Testing Decisions

A list of testing decisions that were made. Include:

- The agreed seams, and for each user story at risk the check that proves it (no test, a seam test, a database test, an end-to-end flow, or verification only)
- Prior art for the tests (i.e. similar types of tests in the codebase)
- The existing tests the new ones make redundant

## Out of Scope

A description of the things that are out of scope for this spec.

## Further Notes

Any further notes about the feature.

</spec-template>

4. When the spec adds a screen or flow, or changes a screen's layout or interaction, the **prototype pass** comes next, before `to-tickets`: use the `prototype` skill for every such screen in the spec, on one `prototype/<PRD>` branch, and hand them to the user together, to review in one sitting. Each winner comment goes on the PRD. Say so as you publish, and stop: the tickets follow the approved designs.

## A snapshot, not a source

The spec records what was decided when it was written, and stays the one place the reasoning behind the tickets lives while they are built. Nothing keeps it in sync with the code, and the build will teach things it doesn't say. What should outlast the build goes to `GLOSSARY.md`, each term with the code that names it, or to `docs/adr/` (the `domain-modeling` skill), never into the spec. When a decision is replaced mid-build and the destination stays the same, leave the spec's sections as written and append to its body a `## Changed during the build` section: one line per replaced decision, what replaces it, and why. The review at the end of `implement-spec` reads the spec whole, so that section is what tells it which decision governs; `implement-spec` § Route change retires and replaces the tickets the change touches. When the destination changes, that is a new spec. Once the PRD's PR merges, the spec is history: the code, its tests, the glossary and the ADRs describe the system.
