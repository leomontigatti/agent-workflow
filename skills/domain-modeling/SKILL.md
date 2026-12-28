---
name: domain-modeling
description: Build and sharpen a project's domain model. Use when discussing codebase terminology, writing or editing a GLOSSARY.md, or recording or editing an ADR.
---

# Domain Modeling

Actively build and sharpen the project's domain model as you design. This is the _active_ discipline: challenging terms, inventing edge-case scenarios, and writing the glossary and decisions down the moment they crystallise. (Merely _reading_ `GLOSSARY.md` for vocabulary is not this skill: that's a one-line habit any skill can do. This skill is for when you're changing the model, not just consuming it.)

## File structure

A project has a single context:

```
/
├── GLOSSARY.md      ← the terms
└── docs/
    └── adr/         ← the decisions, one numbered file each
        ├── 0001-….md
        └── 0002-….md
```

`AGENTS.md` routes to any further domain docs (the detailed rules the glossary points at). If no
`docs/adr/` file covers a decision, create the next numbered ADR when it is needed.

An ADR records why; the code says what is. When your output contradicts an ADR, say so rather than
silently overriding it: "Contradicts ADR-0002, but worth reopening because…". When the code
already contradicts one, the code is current: raise the mismatch with the user, who rules which of
the two changes. When a decision changes, [ADR-FORMAT.md](./ADR-FORMAT.md) § When a decision changes
says what to write and what to delete.

`python3 -I ~/.agents/workflow/skills/domain-modeling/scripts/anchors.py` lists every ADR and
glossary term whose **anchor** has left the code. Run it before relying on either and after
editing one: each `gone:` line is such a mismatch. A `stale status:` line
is only a hint that one has shipped: read the code before correcting its status.

## During the session

### Challenge against the glossary

When the user uses a term that conflicts with the existing language in `GLOSSARY.md`, call it out immediately. "Your glossary defines 'cancellation' as X, but you seem to mean Y. Which is it?"

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. "You're saying 'account': do you mean the Customer or the User? Those are different things."

### Qualify generic nouns

When a generic noun (action, event, status, type) would mean two things in the project, propose it qualified by the concept that owns it: **Message Action**, not **Action**.

### Discuss concrete scenarios

When domain relationships are being discussed, stress-test them with specific scenarios. Invent scenarios that probe edge cases and force the user to be precise about the boundaries between concepts.

### Cross-reference with code

When the user states how something works, check whether the code agrees. If you find a contradiction, surface it: "Your code cancels entire Orders, but you just said partial cancellation is possible. Which is right?"

### Update GLOSSARY.md inline

When a term the code already names is resolved, update `GLOSSARY.md` right there. Don't batch these up: capture them as they happen. A term for something not built yet goes into the spec or issue that plans it, and enters `GLOSSARY.md` in the change that introduces its identifier: every glossary term is one the code names, a retired one, or a **spoken term**. When the user names a concept no identifier carries, or you write any entry, read [GLOSSARY-FORMAT.md](./GLOSSARY-FORMAT.md): it defines a spoken term, says when to add one, and gives the entry format.

`GLOSSARY.md` should be totally devoid of implementation details. Do not treat `GLOSSARY.md` as a spec, a scratch pad, or a repository for implementation decisions.

### Offer ADRs sparingly

An ADR is the last resort: a decision that a type, a lint rule or a test can hold lives there,
where a break fails a check. Before offering to create one, read [ADR-FORMAT.md](./ADR-FORMAT.md) § When to offer an ADR: all three of its tests must hold, and when one is missing, skip the ADR. It also gives the format.
