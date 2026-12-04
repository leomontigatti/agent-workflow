---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green loop. This skill is the reference that makes that loop produce tests worth keeping: what a good test is, where tests go, the anti-patterns, and the rules of the loop. Every section applies on every cycle: consult them before and during the loop, not after.

When exploring the codebase, read `GLOSSARY.md` so test names and interface vocabulary match the project's domain language, and respect ADRs in the area you're touching.

For each `docs/agents/tdd-*.md` whose kind of code the change touches (`tdd-db.md` for code that reaches the database, `tdd-frontend.md` for state machines and multi-step UI flows, and so on), follow it too: it holds this stack's facts only: how a test reaches a seam, what the framework already proves, and where fixtures live. The commands that run the tests are in `docs/agents/validation.md`.

## What a good test is

Tests verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A good test reads like a specification: "user can checkout with valid cart" tells you exactly what capability exists, and it survives refactors because it doesn't care about internal structure.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

- **Leave proofs to the compiler and the framework.** A return shape the type checker enforces, a required field the schema rejects, an access rule the framework applies: none of these needs a test. Spend tests on what only runs can show: ordering, sums and rounding, the state after a change, conflicts, the edge cases of the domain rule.
- **Pull logic out before testing it.** Complex state (a reducer, a state machine, a multi-step flow) moves into a plain module with no UI or I/O, tested there through its inputs and outputs; the component or handler that uses it stays thin and is wired last.

## Seams: where tests go

A **seam** is the public boundary you test at: the interface where you observe behavior without reaching inside. Tests live at seams, never against internals.

**Test only at named seams.** Before writing any test, write down the seams under test: every test sits at a seam on that list. You can't test everything, so naming the seams up front is how testing effort lands on the critical paths and complex logic instead of every edge case. Take them from the ticket or spec when it names them. Otherwise pick them yourself and name them in your report: a seam is a reversible choice, so you build on your pick.

Pick by asking "What's the public interface, and which seams catch its bugs?", from the behaviours at risk, not from the files: for each, the cheapest check that goes red on its bug (name the bug, as § Rules of the loop says), with a one-line note on what it catches and what it misses.

- **No test**: the type checker, the schema or the framework proves it (§ What a good test is).
- **A test at a seam**: domain logic, through its public interface.
- **A database test**: a constraint, a policy or a query only the database can prove; the project's `docs/agents/tdd-db.md` says how, when it has one.
- **An end-to-end flow**: a critical user path an unrelated change could break, when the project runs such flows in CI. Extend an existing flow before adding one: each costs run time and flakiness on every PR.
- **Verification only**: what a person judges on the screen (layout, spacing, how a screen reads). The `implement` skill's verification step proves it, and no test does.

List with the seams the existing tests the new ones make redundant (§ Keeping the suite lean). When a behaviour is a race, a retry or a state machine whose bug is costly and no test reliably reaches it, say so with the seams: whether it needs more than a test is the user's call, an **ask** in the `implement` skill's final report.

When the shape of that interface is itself in question (how deep the module is, where the seam belongs, what the interface should expose), use the `codebase-design` skill for the vocabulary. It is the shared source of the module, interface, depth, seam, adapter, leverage and locality terms, and it is a reference to consult, not a session to run.

## Anti-patterns

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of using the interface). The tell: the test breaks when you refactor but behavior hasn't changed.
- **Tautological**: the assertion recomputes the expected value the way the code does (`expect(add(a, b)).toBe(a + b)`, a snapshot derived by hand the same way, a constant asserted equal to itself), so it passes by construction and can never disagree with the code. Expected values must come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Restating text**: the assertion checks that a document contains a sentence, or that a component shows copy that nothing computes. The text lives in one place, so the test only fails when someone rewords it. Text earns an assertion when code computes it (a plural, a fallback, `"3 of 12 available"`), the law fixes it (the legal name of a document), or a real bug produced the wrong text. A doc is checked against structure, not wording: a link resolves, an index matches its files. Errors too: assert what callers branch on (the type, code or status), and the message only when a caller or the user reads it.
- **Pass-through**: the test mocks a collaborator to return a value, then asserts the code returned that same value. It is the tautology through a mock: assert what the code does with the value instead.
- **Guarding the past**: the test asserts that removed code stays gone as structure: a deleted file or export absent, a moved module missing from its old path. Nothing the code does today depends on the absence, so bringing it back would be a decision, not a regression. When the absence is behaviour (a stale fallback no longer taken, a closed endpoint refusing), its return is the bug, and a test of that behaviour stays.
- **Testing the platform**: the test checks a guarantee of the framework, the browser or the type system and nothing this code chose: that a click on a `<button>` fires its handler, that a typed field holds its type. No change to this code can make it fail. A test that this code renders a native button and not a clickable `<div>` checks this code's choice, and stays.
- **Horizontal slicing**: writing all tests first, then all implementation. Bulk tests verify _imagined_ behavior: you test the _shape_ of things rather than user-facing behavior, the tests go insensitive to real changes, and you commit to test structure before understanding the implementation. Work in **vertical slices** instead: one test → one implementation → repeat, each test a **tracer bullet** that responds to what the last cycle taught you.

## Rules of the loop

- **Name the bug first.** Before writing a test, say which wrong implementation would make it fail. If the only answer is "someone changed the constant, the copy or the doc", do not write it: it is one of the anti-patterns above.
- **Name only what it asserts.** Every clause of a test's name is a claim its assertions check: a role it says "every", a case it lists, a bound it names. Assert the clause, or cut it from the name.
- **Refusal changes nothing.** A test of input the code rejects, or of a call that fails part-way through, asserts the error and also, read back through a seam under test, that the stored data and counters the call must not touch are unchanged.
- **Red before green.** Write the failing test first, then only enough code to pass it. Don't anticipate future tests or add speculative features.
- **One slice at a time.** One seam, one test, one minimal implementation per cycle.
- **Refactoring is not part of the loop.** It belongs to the review stage (see the `code-review` skill), not the red → green implementation cycle.

## Keeping the suite lean

- **Extend a fixture before adding one.** Before creating a test-support file, look for the one that already builds those rows or requests (where each kind lives is in the coding standards `AGENTS.md` routes to, or the project's `docs/agents/tdd-*.md`) and extend it. A new support file needs a reason no existing one fits.
- **Delete what a better test made redundant.** When a test at a seam covers behaviour that older, shallower tests also cover, delete the older ones in the same change, and list them with the reason in the PR.
