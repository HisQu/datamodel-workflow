# Frontend decisions

Johannes's decisions on the web app's screens, as `F1`, `F2` …. His words are verbatim in
`sources/johannes-intent-<date>-frontend.md`.

These decisions are collected here first. None goes to the orchestrator until Johannes signs
off on it ([his words](sources/johannes-intent-2026-10-26-frontend.md#how-frontend-decisions-are-passed-on)).
Each item's **Passed on** line says whether it has.

## F1 · Where "manage projects" lives

**At stake.** A grid icon next to the project dropdown in the top bar links to the projects
page (`frontend/src/shell/TopBar.tsx:52-54`). Its only label is a tooltip, so its meaning
isn't visible. The projects page is otherwise reached only through "choose a project" links
or once after the first administrator's setup. The page lists projects (the same job as the
dropdown), the chosen project's members, invitations and permission history, inviting
someone to DMW, and creating a project (`frontend/src/projects/ProjectsPage.tsx:31-67`).
It has no next step: after creating a project you stay on the page. v1 had no projects.

**Options.**
- A: remove the grid icon. Add "Projekte verwalten…" and "Neues Projekt…" as the last
  entries of the project dropdown, as in Linear and Vercel.
- B: keep the icon and give it a visible label.
- C: leave it as it is.

**Decision (26 Oct).** A, as in Linear and Vercel.
[His words](sources/johannes-intent-2026-10-26-frontend.md#projects-page-and-the-grid-icon-f1)

**Not decided yet.** What the projects page leads to next, for example opening the new
project's Quellen after creating it, and whether "invite someone to DMW" (an installation
job) moves off this page.

**Passed on.** No, waiting for his sign-off.

## F2 · Quellen and Daten: one place or two

**At stake.** He finds two top-bar sections, Quellen and Daten, hard to tell apart, and
expects the import to be reachable from Daten.

- **Quellen** is the input: the documents of the project's corpus (in RG, the regests).
  It isn't code. It lists the documents in the sidebar and opens one to read and annotate
  it. This is v1's main view, the regest list in the left drawer
  (`legacy/dmw/datamodel-workflow/frontend/src/components/drawer/RegestList.tsx`). Its
  page also holds "Dokumente importieren" (a JSON Lines file) and source connections
  (`frontend/src/features/sources/SourcesIndexPage.tsx`).
- **Daten** is the output: extraction results from Threads, waiting for a curator, and
  datasets, the licensed and versioned releases of accepted results
  (`frontend/src/features/knowledgeData/DataIndexPage.tsx:14-18`).
- **Neuer Datensatz** on Daten doesn't import anything. It creates an empty release (name,
  licence) for accepted results. In German "Datensatz" usually means a single record,
  which adds to the confusion.

**Options.** Open; not presented to him yet.

**Decision.** Open.
[His words](sources/johannes-intent-2026-10-26-frontend.md#quellen-and-daten-as-one-place-f2)

**Passed on.** No.
