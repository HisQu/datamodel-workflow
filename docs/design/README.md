# Design brief for the new frontend (2026-10-03)

| Document | What it settles |
|---|---|
| [UX-Foundation.md](UX-Foundation.md) | the binding design brief: users, stories, journeys, forced decisions (F1–F26), the two-sided layout, the T3-style thread bar (§8.5), link rules |
| [Workflow-System-Design.md](Workflow-System-Design.md) | what is versioned and where, review as nodes, frozen runs, examples, change impact (§7a), decisions |
| [Backend-Review.md](Backend-Review.md) | spec gaps G1–G12 (G1–G5 block the MVP), contract inconsistencies C1–C6, structure smells, suggested order |
| [Frontend-Rebuild.md](Frontend-Rebuild.md) | why a new React shell (Vite, TanStack, generated client) that ports Patrick's proven components; the generic top-down model |
| [mockup/](mockup/) | `mockup.html` (open with `#docs-onto`, `#thread-review`, `#thread-wide`, `#pipeline-design`, `#pipeline-examples`) and screenshots |

One change since the mockup: each side chooses its view with tabs at its own top (like VS Code editor groups); the top bar keeps only global controls.
