---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green loop. This skill is the reference that makes that loop produce tests worth keeping: what a good test is, where tests go, and how to keep the suite lean, beside the rules and anti-patterns in the `implement` skill's step 2. Every section applies on every cycle: consult them before and during the loop, not after.

When exploring the codebase, read `GLOSSARY.md` so test names and interface vocabulary match the project's domain language, and respect ADRs in the area you're touching.

For each `docs/agents/tdd-*.md` whose kind of code the change touches (`tdd-db.md` for code that reaches the database, `tdd-frontend.md` for state machines and multi-step UI flows, and so on), follow it too: it holds this stack's facts only: how a test reaches a seam, what the framework already proves, and where fixtures live. The commands that run the tests are in `docs/agents/validation.md`.

## What a good test is

Tests verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A good test reads like a specification: "user can checkout with valid cart" tells you exactly what capability exists, and it survives refactors because it doesn't care about internal structure.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

- **Leave proofs to the compiler and the framework.** A return shape the type checker enforces, a required field the schema rejects, an access rule the framework applies: none of these needs a test. Spend tests on what only runs can show: ordering, sums and rounding, the state after a change, conflicts, the edge cases of the domain rule.
- **Pull logic out before testing it.** Complex state (a reducer, a state machine, a multi-step flow) moves into a plain module with no UI or I/O, tested there through its inputs and outputs; the component or handler that uses it stays thin and is wired last.

## Seams: where tests go

A **seam** is the public boundary you test at: the interface where you observe behavior without reaching inside. Tests live at seams, never against internals.

**Test only at named seams.** Before writing any test, name the seams under test as [seams.md](seams.md) says, and read it to its last line: every test sits at a seam on that list.

## Anti-patterns and the rules of the loop

They live in step 2 of the `implement` skill, the one copy every build reads:
`~/.agents/skills/implement/SKILL.md` § Rules of the loop and § Anti-patterns. Apply them on every
cycle.

## Keeping the suite lean

- **Extend a fixture before adding one.** Before creating a test-support file, look for the one that already builds those rows or requests (where each kind lives is in the coding standards `AGENTS.md` routes to, or the project's `docs/agents/tdd-*.md`) and extend it. A new support file needs a reason no existing one fits.
- **Delete what a better test made redundant.** When a test at a seam covers behaviour that older, shallower tests also cover, delete the older ones in the same change, and list them with the reason in the PR.
