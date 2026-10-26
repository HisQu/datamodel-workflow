# Notice for the vendored skills

The skills `correct`, `blast-radius` and `architect` in this folder are adapted copies of
MIT-licensed work. They are pinned to one commit and are not installed as a plugin.

## Source

| Item | Value |
| --- | --- |
| Port | [michael-denyer/pstack-claude@3cff27a](https://github.com/michael-denyer/pstack-claude/tree/3cff27a2dda8ab0390e3db55f4190539c5b86759) (2026-10-18) |
| Upstream | [cursor/plugins@99743e9](https://github.com/cursor/plugins/tree/99743e9c151c8537cbbf1f98bb38f34ef3368453/pstack), the `pstack` sync point in the port's `tools/upstream.json` |
| Copied paths | `plugins/pstack/skills/{correct,blast-radius,architect}/SKILL.md` and `plugins/pstack/skills/architect/references/*.md` |
| Not copied | any `scripts/`, `hooks/` or `agents/` files, and every other skill |

All three skills come from upstream `cursor/plugins/pstack`, (c) 2026 Lauren Tan:
`architect` from `e46364b`, `correct` from `e43c7ee` and
`architect/references/design-red-flags.md` from `4612556` (port `NOTICE.md`), and
`blast-radius` from the `e46364b` sync (port `CHANGES.md`, release 0.9.2). The port's
changes (c) 2026 Michael Denyer. Both are covered by the port's `LICENSE`, reproduced
below. The port's `LICENSE-cursor-team-kit` and `LICENSE-thermos` cover other skills
only, so they are not reproduced.

## Licence

```text
MIT License

Copyright (c) 2026 Lauren Tan
Copyright (c) 2026 Michael Denyer

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## DMW adaptations

Each changed passage carries an `<!-- DMW adaptation: … -->` comment. In summary:

- **All three:** Codex and Copilot lines and the model-override sections
  (`pstack-models.md`, reasoning effort) removed. DMW's workspace, delegation and
  decision rules apply by a reference to `AGENTS.md`, not as copies. Scratch folders
  outside the repo; chat logs and external services only on request. References to
  pstack skills that are not vendored (`how`, `why`, `arena`, `unslop`, principle skills)
  are replaced by what they do. Descriptions narrowed to DMW triggers.
- **correct:** enforcers named for DMW (types, lint, import-linter contracts in
  `server/pyproject.toml`, `just check`, tests). Written rules go to the highest DMW
  document that owns them. Evidence limited to the repo. The AGENTS.md rule table is
  dropped: a check states its rule where it lives.
- **blast-radius:** new "Check owners and working components first" step, which applies
  the shared design lens in `architect/references/design-red-flags.md`; a working
  component elsewhere becomes a reuse-versus-rebuild trade-off for Johannes. Proof scripts
  run in a scratch folder only. DMW's own seams named in step 3.
- **architect:** Phase C checkpoint is mandatory (upstream: opt-in). Rationale lands in
  `docs/adr/`, `docs/components/` and `docs/open-questions.md`. Phase D records accepted
  deviations as "As built" sections (template section renamed from "Implementation
  reconciliation"). Candidate runners work in scratch folders. Scrapping returns through
  Phase C. `design-red-flags.md` is DMW's shared design lens: its "One owner per job"
  section replaces upstream's split-ownership, two-ways and hand-synced-list flags, and
  "Corpus specifics in a generic item" is DMW's; the other flags are verbatim.

## Re-sync

1. Clone the port into a new scratch folder outside the repo; do not run its scripts,
   hooks or installs.
2. Diff the three skills between `3cff27a` and the newer commit:
   `git diff 3cff27a <new> -- plugins/pstack/skills/{correct,blast-radius,architect}`.
3. Review each upstream change by hand and carry it into these copies, keeping every
   `DMW adaptation` passage. Check `NOTICE.md` and `LICENSE` for provenance changes.
4. Update the commits in this file, rerun the frontmatter and grep checks, delete the
   scratch clone, and propose the commit.

## `frontend-design` (Anthropic)

`frontend-design/SKILL.md` and `frontend-design/LICENSE.txt` are unchanged copies from
[anthropics/skills@41bbe19](https://github.com/anthropics/skills/tree/41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f/skills/frontend-design),
copied 2026-10-20. They are licensed under the Apache License 2.0, whose full text is in
`frontend-design/LICENSE.txt`. To update, diff the upstream folder against this commit and
copy both files again.
