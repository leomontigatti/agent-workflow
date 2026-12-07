# Naming the seams

How the `tdd` skill's § Seams picks the seams a change is tested through ([SKILL.md](SKILL.md)).

You can't test everything, so naming the seams up front is how testing effort lands on the critical paths and complex logic instead of every edge case. Take them from the ticket or spec when it names them. Otherwise pick them yourself and name them in your report: a seam is a reversible choice, so you build on your pick.

Pick by asking "What's the public interface, and which seams catch its bugs?", from the behaviours at risk, not from the files: for each, the cheapest check that goes red on its bug (name the bug, as [the `implement` skill's](../implement/SKILL.md#rules-of-the-loop) § Rules of the loop says), with a one-line note on what it catches and what it misses.

- **No test**: the type checker, the schema or the framework proves it ([SKILL.md](SKILL.md) § What a good test is).
- **A test at a seam**: domain logic, through its public interface.
- **A database test**: a constraint, a policy or a query only the database can prove; the project's `docs/agents/tdd-db.md` says how, when it has one.
- **An end-to-end flow**: a critical user path an unrelated change could break, when the project runs such flows in CI. Extend an existing flow before adding one: each costs run time and flakiness on every PR.
- **Verification only**: what a person judges on the screen (layout, spacing, how a screen reads). The `implement` skill's verification step proves it, and no test does.

List with the seams the existing tests the new ones make redundant ([SKILL.md](SKILL.md) § Keeping the suite lean). When a behaviour is a race, a retry or a state machine whose bug is costly and no test reliably reaches it, say so with the seams: whether it needs more than a test is the user's call, an **ask** in the `implement` skill's final report.

When the shape of that interface is itself in question (how deep the module is, where the seam belongs, what the interface should expose), use the `codebase-design` skill for the vocabulary. It is the shared source of the module, interface, depth, seam, adapter, leverage and locality terms, and it is a reference to consult, not a session to run.
