# Design red flags

<!-- DMW adaptation: this file is DMW's one shared design lens, used when designing (architect), building and reviewing (blast-radius, every review brief); AGENTS.md `owner-and-level-first` points here. -->
Screen every candidate before synthesis, and every change while building or reviewing it. A red flag is a reason to revise or reject the shape.

## A problem that didn't need to exist

Ask first whether the problem a change solves should exist at all: who caused it, and was solving it necessary for the goal? A simpler design that removes the problem beats any fix for it, and trying a different, easier way is part of the work. Johannes, 30 Oct 2026: "A design that solves a problem is usually best, if the problem didn't exist in the first place. So thats what also is meant with ownership level, who caused the problem, and was it actually necessary to solve for reaching the goal." The same holds for data that travels through several modules as text or extra encodings where a direct, typed pass would do.

<!-- DMW adaptation: replaces upstream's "Split ownership", "Two ways to do one task" and "Hand-synced list" flags. The search, the report format and the seam exception come from DMW's retired one-owner-review skill, the search by value and the divergence check from the one-owner audit (Johannes, 2026-10-26). -->
## One owner per job

A reader of the diff alone can't see what the diff duplicates. So:

1. **Name each changed job,** its abstraction level and the module that should own it. Name the job by what it does, not by the new code's name.
2. **Search beyond the diff by value, not by name.** Grep each literal, pattern, format, key and limit of the change in every layer and language, tests included: each retypes one rule under its own name. `docs/code-map.md` names the owner of each area. Before building something new, also look outside the repo: v1 in `../legacy/` (read-only), the branches in `docs/carry-over/v1-branches.md`, the carry-over matrix and the HisQu components DMW reuses. A hit outside the repo is a reuse-versus-rebuild choice for Johannes (AGENTS.md, `reuse-components`).
3. **Reuse or fix the owner, and remove the superseded path** in the same change. Each piece of state has one writer; others read it or ask the owner. Each task has one supported way. A rule's copy in another layer is acceptable only as a generated type or under a shared golden test; a literal that matches a setting is always wrong. Deliberate adapters and generated views are not extra owners.
4. **Report** job → competing `file:line` locations → whether they diverge, from running both on edge inputs → proper owner and reason → smallest change, or the search that cleared it. Rank a weaker copy of a security rule first, then copies that diverge, then duplication that is merely untidy. A wrong owner fails the design contract even when nothing breaks yet.
5. **For a recurring failure, apply [`correct`](../../correct/SKILL.md);** prefer architecture, types and checks to another written rule.

## Shallow module

A shallow module exposes a large interface while hiding little complexity. Judge depth by the capability and policy hidden behind the public surface relative to the size of that surface. Prefer a simple interface backed by substantial behavior.

Do not confuse a deep module with a deep call chain. A deep call chain scatters understanding across layers. A deep module concentrates capability behind one interface.

Look for these signs:

- Callers coordinate several methods to complete one operation.
- Public options expose internal stages or implementation choices.
- Learning the interface does not save the caller from learning the implementation.

## Information leakage

Information leakage makes multiple modules depend on the same internal decision. A representation, policy, or protocol detail appears in more than one place, so changing it requires coordinated edits.

Public re-exports of transport or wire types are leakage. Parse external data into domain types behind the interface. Keep storage schemas, framework objects, and protocol details private.

## Temporal decomposition

Temporal decomposition organizes modules by execution order instead of the knowledge they own. Separate load, validate, transform, and save stages often repeat one representation and its invariants across several boundaries.

Group code around domain knowledge and ownership. Methods that run at different times can still belong to one module when they protect the same decisions.

## Pass-through method

A pass-through method forwards the same arguments to another method with the same shape. It adds a layer without hiding complexity.

Remove it or move responsibility to the module that can complete the operation. Keep a forwarding boundary only when it adds policy, adaptation, or a distinct abstraction.

## Importable internals

A caller can import a module's internals. An agent takes the shortest path that compiles, so it imports them directly and they become part of the interface.

Make internals unreachable from outside the module, so an import from outside fails the build.

<!-- DMW: annual-report table columns in the web app, and "invented register of petitions" in the generic prompts (2026-10-20). -->
## Corpus specifics in a generic item

A generic prompt, step, tool or core screen names one corpus's columns, wording, paths or IRIs. The next corpus inherits them (requirements §2.3, domain neutrality).

Take them from the project's bindings or artifacts.
