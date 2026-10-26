---
name: one-owner-review
description: "Review a DMW v2 change for scattering: a job, rule, constant, format, setting or component that now exists in more than one place, or sits at the wrong owner. Searches the whole codebase for what already does the job, not only the diff. Use in every code review (Sol or Opus reviewers get this file named in their brief), for /one-owner-review, or when Johannes says code is scattering."
---

# One owner per job

Johannes: "we need to make sure the single source of truth rule is enforced better … unified and functional and
more component based with clear roles and ownership and configurability so it can be better reused" (26 Oct
2026). AGENTS.md already says "nothing is duplicated". A reviewer who reads only the diff can't see what the diff
duplicates. This skill makes the reviewer look outside the diff.

## The questions, for every new or changed piece

1. **Does this job already exist?** Name the job in a few words, not the code. Then search the whole repository
   for it: similar names, the same strings, the same constants, the same data shape, the same API call, the same
   regular expression, the same UI pattern. Check `docs/code-map.md` for the package that owns the job, and
   `frontend/src/ui/`, `frontend/src/shared/` and `frontend/shared-components.json` for the frontend. If something
   does the job already, the change must reuse or extend it, or replace it and delete the old one. Two live
   versions of one job is a finding.
2. **Who owns it?** Each fact, rule, format, limit or setting has exactly one owner: a module, a domain type, a
   config entry with a single owner, a generated schema, a shared component. Everyone else reads it from there.
   Look for copies: a literal that repeats a config value, a second parser or formatter for the same format, a
   client-side re-implementation of a server rule, a mirror type maintained by hand where a generated one exists,
   a test helper that duplicates a fixture in another test folder.
3. **Is it at the right level?** Domain logic in `domain/` (pure), use cases in `services/`, I/O behind ports, UI
   logic in the shared component rather than in a feature screen. A fix in a caller for a defect in a shared
   component is a finding.
4. **Is it configurable where it should be?** A value someone might reasonably want to change (a limit, a
   timeout, a label, a policy) lives in one named setting with a default, not as a literal at its use site. Don't
   go the other way and make everything configurable: name only what has a reason.
5. **Can the next feature reuse it?** If the change builds something a second caller will obviously need, it
   should be shaped as the shared piece now, with a clear name and contract, not buried in one feature.

## How to report

For each finding, give:
- the job;
- every place that does it, as `file:line`;
- which one should own it, and why;
- the smallest change that leaves one owner.

Rank scattering that already caused or will cause divergent behaviour above duplication that is merely untidy.
Don't count deliberate seams (a port and its adapters, a generated client and its server) as duplicates.

When a kind of scattering keeps coming back, propose a mechanical check, following the `correct` skill: a lint
rule, an import contract, a ratchet with a baseline. Prose rules are the last resort.
