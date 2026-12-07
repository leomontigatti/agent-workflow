# Implement: a change a user sees

Read from step 1 of the `implement` skill ([SKILL.md](SKILL.md)) when the change will alter
anything a user sees or drives.

**Prototype first** when the change adds a screen or flow, or changes a screen's layout or
interaction. Say at the start which group the change is in; the user may move it. Unless the issue
already links an approved prototype (a `prototype/<n>` branch and its winner comment, on the
issue, in its `## Design` section or on its PRD for its screen), or the user picked one earlier in
this thread, use the `prototype` skill, follow its UI branch, and stop at the user's pick: the build starts
from the winner. A change to copy, spacing or a visual bug skips it.

The **reference** for what a user will see is the approved variant when there is one: step 4
captures it from its branch. Otherwise, if the change will alter anything a user sees, capture
its **before** now, by `docs/agents/verification.md` § Evidence: after the first edit there is no
before left to take.

With a prototype, copy the winner's markup and layout from its branch and rewrite its data,
mutations and behaviour test-first. Its casts, bare data access and absent error handling are
the prototype's shortcuts: write them to the project's standards, in copied markup and in a
lifted logic module alike. Each project style rule the winner comment says the pick
overrules changes in this same branch, citing the comment.
