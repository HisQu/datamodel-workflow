# Frontend: rebuild, keep, or switch framework? (2026-10-03)

## What's there today (measured in the refactor checkout)

| Fact | Number |
|---|---|
| Hand-written TypeScript (without tests) | ~24,000 lines (33,000 including 8,800 lines of generated API types) |
| Tests | 79 files, 8,300 lines |
| Build tool | Create React App (`react-scripts` 5). **Deprecated by the React team on 2025-02-14** |
| Production bundle | one file, 1.7 MB (480 KB gzipped); no code splitting; target ES5 |
| Unused dependencies | MUI, Emotion, Material Tailwind, Headless UI, axios: installed, imported nowhere |
| RG-specific names in code | 817 occurrences of `regest*` (types such as `IRegestaEntry`, keys such as `regestView`, URL parameter `rid`, route `/api/regests`) |
| API typing | the thread routes use the generated OpenAPI types; recipes and some others are typed by hand. That caused today's crash: the frontend expected `stages`, the backend sends `steps` |

**Patrick's rename (branch `feature/cleanup`, 2026-09-30)** changes only the German display text: "Regest Viewer" → "Petentenvita-Viewer". The keys, types, routes and URL parameters keep the RG names. Phasing those out is exactly what a neutral naming layer has to do (plan G6 and §3, WP16, WP23).

**Where the code is:**

| Part | Lines | Author | Status |
|---|---|---|---|
| Ontology viewer, ontology review, merge review | 5,400 | Patrick (+ merge work) | proven; port it |
| Annotation editor and NER review | 2,100 | Patrick | proven; port it, used inline |
| Drawer, record list, branches, auth, UI kit | ~4,000 | Patrick | port the behaviour; rework the shell |
| Source revisions, import (corpus) | 1,600 | refactor | port; follows the contracts |
| Threads, pipelines, batches, profile screens | ~5,500 | refactor **harness** | replace with the new design (Contracts §8 calls these a test harness) |
| `App.tsx` | 1,100 | mixed | rewrite (routing, global state) |


## Top-down: the platform is small, so the frontend can be (your point, 2026-10-03)

Seen from the top, the platform has six generic concepts. Most of today's code serves one RG facade on top of them.

| Concept | Generic meaning | RG today |
|---|---|---|
| **Corpus · Document · Segment** | any document store, with revisions and addressable parts | `RG_raw`, regests, header/subentries, `@1/14` |
| **Datamodel release** | versioned modules with shapes, CQs and a labellist | the Core ontology, `core 1.4.2` |
| **Pipeline · Step** | a typed recipe of AI, computed and human steps | "NER & OPA", "Annotation" |
| **Thread · Run** | a conversation and its frozen executions | per-regest threads |
| **Result · Review · Accept** | a typed output, its decisions, the accepted record | annotations, models |
| **Release · Export** | a frozen contract for extraction; writing to a store | Mode B, export |

**The new frontend is built on these six concepts, and nothing else is hard-coded:**
- **Four views:** Document, Ontology, Pipeline, Thread. Plus the shell, the thread bar and a few full pages (Sources import, Profile, Project settings).
- **One viewer per result type,** chosen by the type's name (annotations, model, questions, extraction, report). A new step kind with an existing result type needs no new UI code.
- **RG is configuration plus example content, not code:**
  - the corpus adapter supplies the ID syntax, the segment names ("header", "subentry") and the view title ("Regest", "Petentenvita")
  - the installed pipelines ("NER & OPA", "Annotation") are example recipes shipped with the RG project
  - the labellist and guidelines come from the datamodel release
- **The RG example workflow stays fully represented:** it's one configured project with its pipelines, not a branch in the code.

**What this removes:**
- every `regest*` identifier (817 today)
- task-specific screens and buttons (annotation vs datamodel vs extraction)
- the harness forms
- the hand-written API types
- the unused UI libraries

A realistic target is **a clear reduction from today's ~24,000 hand-written lines**. Patrick's ontology, merge and annotation components move over at roughly their current size; the rest shrinks because it becomes generic. I'd only put a number on it after porting the first view.

## Options

| | A. Keep and repair | **B. New shell in React, port the proven parts** | C. Switch framework (Svelte, Vue, Solid) |
|---|---|---|---|
| What happens | CRA → Vite, delete unused dependencies, neutral names, replace the harness screens in place | a new app (React 19, strict TypeScript, Vite, TanStack Router and Query, generated API client, Tailwind with the existing tokens, `@xyflow/react`). Patrick's components move over with their tests. The harness screens are rebuilt from the UX foundation | rewrite everything in another framework |
| Keeps Patrick's work | yes | **yes**: components and tests move nearly unchanged | no: 10,000+ lines of working ontology, merge and annotation code would be rewritten |
| Removes the structural problems | partly: `App.tsx` and the hand-typed API stay entangled | **yes**: one generated client, neutral names from day one, code split per view | yes |
| Performance | better (Vite, splitting) | **same gain as C** for this app: the cost is the single bundle and data fetching, not React's rendering | no measurable gain beyond B for screens like these |
| Team knowledge | kept | **kept** | lost; everyone relearns |
| Node editor | React Flow | React Flow (`@xyflow/react`, already used) | Svelte Flow or Vue Flow exist, but are less mature |
| The T3 Code reference | — | **same stack**: T3 Code uses React 19, Vite, Tailwind 4, TanStack Router and Query, and Zustand | different |
| Effort | lowest | medium | highest |

## Recommendation: B

**Switching framework buys nothing measurable here.** The performance problem is CRA's single bundle and the missing code splitting, not React. The thing we model the inbox on, T3 Code, is built with exactly the stack in option B. A framework switch would throw away Patrick's proven ontology, merge and annotation work, which is the part users rely on most.

**Option B gets rid of the "garbage" without losing that work:**
- No CRA; Vite instead.
- No unused UI libraries.
- No hand-typed API: the generated OpenAPI client is the only API typing, so a schema change fails the type check instead of crashing at runtime.
- No hard-coded RG names. The code says corpus, document, segment, datamodel release; display words come from the project configuration ("Regest" for RG, "Petentenvita" in German).
- No harness screens: they're rebuilt from the UX foundation.

**Order of work:**
1. Build the new app next to the old one (`frontend-next/`), on the same backend.
2. Shell: top bar, panes, the T3-style thread bar.
3. Port Patrick's parts one at a time, with their tests: the ontology viewer, then merge review, the annotation editor, sources, branches and auth.
4. Build the new screens: threads, pipelines, runs.
5. Switch over when the stories in [UX-Foundation.md](UX-Foundation.md) are covered; then delete the old frontend.

**Not blocking:** Patrick's open branches (`feature/cleanup`, `feature/label-versioning`) are merged when convenient (your call, 2026-10-03).

**Before switching over:** the backend needs neutral routes (WP23) for everything the new app calls, so it never uses `/api/regests`.

**For the team meeting:** frame it as moving Patrick's components into a new shell and replacing the harness, not as replacing his work. That's also what the numbers say: his parts are the ones worth keeping.

Sources:
- [react.dev: Sunsetting Create React App](https://vi.react.dev/blog/2025/02/14/sunsetting-create-react-app)
- [DevClass on the CRA deprecation](https://devclass.com/2025/02/18/react-team-formally-deprecates-create-react-app-following-perfect-storm-of-incompatibility/)
- [T3 Code repository](https://github.com/pingdotgg/t3code) and [T3 Code architecture notes](https://github.com/luckyrandom/chat-notebook/pull/18)
