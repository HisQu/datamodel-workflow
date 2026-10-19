# UX review of the existing frontend (FR-UI-5)

**Status:** draft for Johannes, 2026-10-19. Milestone M0. Input only: every recommendation
here is a proposal, and the carry-over candidates in §5 are for Johannes to decide.

**What was reviewed:** Patrick's React app on v1's `dev` branch (last commit `847dbd44`,
"Merge pull request #176 … ontology-visualization-improvement"), at
`legacy/dmw/datamodel-workflow/frontend/`. About 19,900 lines of TypeScript in 142 files.
The backend routes it calls are in `legacy/dmw/datamodel-workflow/src/datamodel_workflow/`.

**Method:** source review only. `node_modules` is not installed, so the app was not run and
no screenshots were taken. Every finding cites a file and, where useful, a line. Findings
that depend on runtime behaviour say so.

**Users in mind:** domain experts with little RDF or LLM knowledge first (NFR-1), ontology
engineers second. The v2 concepts the app must later carry are taken from
[requirements](requirements.md) §5 and §6 and the [overview](overview.md) §2–§3.

Terms: this review uses the requirements' vocabulary (Document, Segment, Thread, Workflow,
Step, Version, Proposal, Change set). The [glossary](glossary.md) still defines a Thread as
private to one user (v1); the requirements make it shared (FR-THREAD-3). See Q-UX-9.

## 1. Screen inventory

The app has six routes. Almost everything happens inside one of them, `/app/*`, which
switches its content through URL query parameters (`view`, `type`, `rid`, `dialog`,
`ner_version`, `ontology_version`, `ontology_viewer_version`, `ontology_display`,
`ontology_entity_type`, `ontology_entity_iri`, `sort`, `branch`).
Source: `legacy/dmw/datamodel-workflow/frontend/src/App.tsx:235-244, 1052-1071`.

### 1.1 Routes

| Route | Purpose | Main components |
|---|---|---|
| `/`, `/login` | Landing page and sign-in, shown as two faces of an animated 3D "cube" | `legacy/dmw/datamodel-workflow/frontend/src/components/auth/AuthCubeShell.tsx`, `…/components/LandingPage.tsx`, `…/components/auth/LoginForm.tsx` |
| `/verify` | Confirm email from a link | `legacy/dmw/datamodel-workflow/frontend/src/auth/Verify.tsx` |
| `/forgot`, `/reset` | Request and confirm a password reset | `legacy/dmw/datamodel-workflow/frontend/src/auth/ForgotPassword.tsx`, `…/auth/ResetPassword.tsx` |
| `/profile` and `/app/profile` | Account details, resend verification, report an issue to GitHub, log out. Two routes for the same screen. | `legacy/dmw/datamodel-workflow/frontend/src/components/auth/Profile.tsx` |
| `/app` | The working app: shell plus one of three views | `legacy/dmw/datamodel-workflow/frontend/src/App.tsx` (1,073 lines; state, caching, URL sync) |

### 1.2 The app shell

| Part | Purpose | Main components |
|---|---|---|
| Top bar | App title "Regest Viewer", view switch **Regest / Ontology / Split**, **Branch** selector (switch, create, import), language and theme, Profile link | `legacy/dmw/datamodel-workflow/frontend/src/components/drawer/DrawerTopBar.tsx`, `…/src/ontologyBranch/BranchSelector.tsx`, `…/components/ui/LanguageThemeControls.tsx` |
| Left sidebar (closed by default) | Previous / Random / Next, **Batch** and **Export** buttons, **Filter**, search by document ID, short-ID toggle, list of documents with nested versions and delete icons, "Load more" | `legacy/dmw/datamodel-workflow/frontend/src/components/Drawer.tsx`, `…/components/drawer/DrawerSidebarControls.tsx`, `…/components/drawer/RegestList.tsx`, `…/components/Filter.tsx` |

### 1.3 Views inside `/app`

| View (`?view=`) | Purpose | Main components |
|---|---|---|
| Regest (default) | One document as a long vertical page: full text, annotation (header and subentries, inline spans), ontology output for this document (TBox, ABox, reasoning), competency questions | `legacy/dmw/datamodel-workflow/frontend/src/components/MainContent.tsx`, `…/components/TextField.tsx`, `…/components/ner/AnnotationField.tsx`, `…/components/ontology/OntologyField.tsx`, `…/components/CQ.tsx`, `…/components/ner/CurrationInfo.tsx` |
| Ontology | The project ontology at a chosen version: structured (classes, object, data and annotation properties, relations; hierarchy tree plus details) or raw Turtle in Monaco; import a TTL file | `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/viewer/OntologyViewerPage.tsx`, `…/viewer/OntologyViewer.tsx`, `…/viewer/OntologyHierarchyTree.tsx`, `…/viewer/OntologyRelationTree.tsx`, `…/viewer/OntologyEntityDetails.tsx`, `…/viewer/OntologyRawPanel.tsx`, `…/ontology/TtlMonacoEditor.tsx` |
| Split | Regest view on the left, Ontology view on the right, resizable | `App.tsx:118-167` (`AppSplitView`), `legacy/dmw/datamodel-workflow/frontend/src/components/ui/ResizableSplitPane.tsx` |

### 1.4 Dialogs (modal, opened from the views)

| Dialog | Opened from | Purpose | Main components |
|---|---|---|---|
| Annotation generation | Regest view, Annotation "Generate" | Generate annotations with an LLM, or copy an older version as a draft | `legacy/dmw/datamodel-workflow/frontend/src/components/ner/NerDialog.tsx`, `…/ner/NerGenerationForm.tsx` |
| Annotation review | On top of the generation dialog when a run ends | Edit spans inline, add or delete entities, accept, reject, retry, download | `legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationReviewDialog.tsx`, `…/ner/AnnotationTextEditor.tsx`, `…/ner/AnnotationEntityEditorSection.tsx` |
| Annotation guidelines | Annotation "Guidelines" menu | Read the guideline Markdown and changelog per version | `AnnotationField.tsx:401-452` |
| Ontology generation | Regest view, Ontology "Generate" | Generate a TBox/ABox for this document: model, context mode, token estimates, options, free-text requirements | `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyGenerationDialog.tsx`, `…/ontology/OntologyGenerationForm.tsx`, `…/ontology/ContextFallbackDetails.tsx` |
| Ontology review and merge | On top of the generation dialog | Explanation, TBox and ABox, diff against a version, debug prompts, per-entity merge decisions, prepare merge, publish | `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyReviewDialog.tsx`, `…/ontology/review/OntologyReviewPanel.tsx`, `…/ontology/review/OntologyMergeEntityCard.tsx`, `…/review/ontologyMergeDecisionState.ts` |
| Ontology import and version bump | Ontology view, version selector menu | Upload a TTL file, pick patch/minor/major and a changelog, push to GitHub as a new version | `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyImportDialog.tsx`, `…/components/VersionBump.tsx` |
| Batch processing | Sidebar "Batch" | Run annotation and ontology generation on a list of document IDs, with parallelism; live result table; export JSON | `legacy/dmw/datamodel-workflow/frontend/src/components/BatchE2EDialog.tsx`, `…/batch/BatchE2EForm.tsx`, `…/batch/BatchRunResultsTable.tsx`, `…/batch/batchRun.ts` |
| Export | Sidebar "Export" | Download stored data for a list of IDs as JSON | `legacy/dmw/datamodel-workflow/frontend/src/components/RegestExportDialog.tsx` |
| Filter | Sidebar "Filter" | Pick list type (raw, annotated, ontology) and sort | `legacy/dmw/datamodel-workflow/frontend/src/components/Filter.tsx` |
| Branch create, branch import | Top bar Branch selector | Create a shared branch from an ontology; copy annotations and ontologies from another branch | `legacy/dmw/datamodel-workflow/frontend/src/ontologyBranch/CreateOntologyBranchDialog.tsx`, `…/ontologyBranch/ImportOntologyBranchDialog.tsx` |
| Delete confirm, not-authorised notice | Trash icons in the list | Delete an annotation or ontology version | `Drawer.tsx:692-762`, `legacy/dmw/datamodel-workflow/frontend/src/components/ConfirmDialog.tsx` |

### 1.5 Shared building blocks

`legacy/dmw/datamodel-workflow/frontend/src/components/ui/` holds about 25 primitives (buttons,
modal shell, status message, loading, progress, version selector, split pane, dropdown,
tooltip, Markdown renderer, entity table). The theme lives in
`legacy/dmw/datamodel-workflow/frontend/src/theme/` as CSS tokens and semantic `app-*`
classes with four themes: light, dark, retro, neon. Usage rules are documented in
`legacy/dmw/datamodel-workflow/frontend/docs/frontend-component-guide.md` and
`…/docs/ui-primitives.md`.

```mermaid
flowchart TD
  L["/ landing + login cube"] -->|sign in| APP
  subgraph APP["/app shell"]
    TB["Top bar: Regest | Ontology | Split · Branch · Language/Theme · Profile"]
    SB["Sidebar: prev/random/next · Batch · Export · Filter · ID search · document list"]
    V1["Regest view: text · annotation · ontology output · CQs"]
    V2["Ontology view: structured / raw TTL"]
    V3["Split: Regest | Ontology"]
  end
  V1 --> D1[Annotation generation] --> D2[Annotation review]
  V1 --> D3[Ontology generation] --> D4[Ontology review + merge]
  V2 --> D5[Import TTL] --> D6[Version bump]
  SB --> D7[Batch] & D8[Export] & D9[Filter]
  TB --> D10[Branch create / import]
  TB --> P["/app/profile"]
```

## 2. Main user flows today

**F1 Sign in.** Open `/` → landing face → "Sign in" turns the cube → email and password →
`/app`. Register, verify email by link, and password reset exist as separate routes.

**F2 Find and open a document.**
1. Open the sidebar with the menu icon (it starts closed).
2. Open **Filter**, choose a list type: raw, annotated or ontology. Choose a sort. Apply.
3. Scroll the list (20 at a time, "Load more"), or type an exact document ID in the search
   box, or press Random / Previous / Next.
4. If the document has several versions of the chosen type, expand it and pick a version.
5. The main area shows full text, annotation, ontology output and competency questions.

**F3 Annotate a document.**
1. In the Regest view, press **Generate** in the Annotation section.
2. Pick "Generate" or "Copy" mode, a guideline version, a model, an optional minimum
   version, "Top N examples" and "Example limit".
3. Press Generate. A progress bar runs inside the dialog. The dialog cannot be closed.
4. When it ends, the review dialog opens on top. Select text to add an entity, delete
   entities, then **Accept**, **Reject** or **Retry**.
5. On accept, the list switches to the "annotated" type and selects the new version.

**F4 Model from a document (ontology generation).**
1. On an annotated document, press **Generate** in the Ontology section.
2. Pick a model, an ontology version, RAG or full context (with token estimates), options
   ("include annotations", "existing terms only", "allow text interpretation"), a minimum
   example version, and write "Your requirements". The box is pre-filled with a German
   prompt from `legacy/dmw/datamodel-workflow/frontend/src/config/defaultPrompts.ts`.
3. Press Generate. Progress runs inside the locked dialog.
4. The review dialog opens on top: explanation, TBox, ABox, diff against an ontology
   version, "Debugging: generated prompts", and **entity matching decisions**: for each
   generated class or property choose add, merge (with a ranked target and field choices)
   or reject. Blocking conflicts must be resolved.
5. **Prepare merge**, then publish. The merged ontology is pushed to GitHub as a new version.

**F5 Browse the ontology.** Top bar **Ontology** → pick a version → Structured (pick an
entity type, walk the hierarchy, read labels, definitions, parents, children, domain,
range, relations) or Raw TTL.

**F6 Import an ontology.** Ontology view → version selector menu → **Import** → drop a
`.ttl` file → preview → "Push to GitHub" → choose patch, minor or major and write a
changelog → a new version exists at once.

**F7 Compare a document with the ontology.** Top bar **Split**. Document on the left,
ontology viewer on the right.

**F8 Batch.** Sidebar **Batch** → paste IDs or ranges → options, two models, guideline and
ontology versions, requirements, parallelism (1–8), stagger → **Start batch** → live table
per document (phase, status, duration, message). The dialog cannot be closed while running.
Export the results as JSON.

**F9 Export.** Sidebar **Export** → IDs or ranges → JSON download.

**F10 Branches.** Top bar **Branch** → switch to another branch (this clears the current
selection and all view parameters, `App.tsx:366-396`), create one (name, slug, starting
ontology, initial upload, changelog), or import examples from another branch.

**F11 Competency questions.** In the Regest view, add or remove a question for this
document. See UX-10: these changes are not saved.

## 3. Findings

Severity: **high** blocks the v2 MVP or hurts domain experts badly; **medium** costs time
or trust; **low** is polish.

### 3.1 Navigation and structure

**UX-1 · high · Everything is one screen driven by query parameters.**
Evidence: `App.tsx:190-244` and `src/ontologyBranch/OntologyBranchContext.tsx:56-57` read
twelve query parameters; `App.tsx:1052-1071` has a single
working route `/app/*`. Switching branch wipes all parameters (`App.tsx:382-395`).
Dialogs are encoded as `?dialog=ner-review`. There is no URL for "this ontology class",
"this run" or "this review" that survives a branch switch.
v2 needs stable links to Threads, entries, versions and reviews (FR-THREAD-8, NFR-16).
Recommendation: give every object its own route, for example
`/p/:project/sources/:docId@:version`, `/p/:project/threads/:threadId#entry-:n`,
`/p/:project/workflows/:id@:version`, `/p/:project/ontology/:version/:iri`,
`/p/:project/reviews/:changeSetId`. Keep query parameters only for view state such as a
tab or split ratio.

**UX-2 · high · The document list mixes documents with their processing stage.**
Evidence: `Filter.tsx` and `App.tsx:252-364` load the list per "regest type" (raw,
annotated, ontology). A document appears under the type you filter by, with versions
nested under it (`RegestList.tsx:92-263`). To see a document's annotation versions you
switch the filter; accepting an annotation silently switches the filter for you
(`App.tsx:810-836`).
Users think "this document", not "the annotated-ontology list".
Recommendation: one Source list of documents. Show stage and version count as badges, and
offer stage as a facet, not as the list's identity. Outputs (annotations, model changes)
are reached from the document and from the Threads that made them.

**UX-3 · medium · The sidebar starts closed and the empty state points the wrong way.**
Evidence: `Drawer.tsx:149-152` defaults `drawerOpen` to `false`. With nothing selected the
main area says "No regest selected. Use the button above to select one."
(`mainContent.noneSelected`), but the control is the menu icon top-left. The sidebar is
200 px wide while the main area is offset 240 px (`Drawer.tsx:589` vs `Drawer.tsx:684`),
leaving a 40 px gap.
Recommendation: open the sidebar on first visit; make the empty state offer actions
("Open a document", "Start a Thread", "Search"); fix the offset.

**UX-4 · medium · Search only finds one exact document ID.**
Evidence: `Drawer.tsx:448-467` normalises the query to a regest ID and fails otherwise
("drawer.invalidRegestId"). No text search, no search in the ontology, no search across
outputs.
FR-THREAD-8 and FR-UI-3 require good search over Threads and content.
Recommendation: one search box (with a keyboard shortcut) across documents, ontology
terms, Threads and Workflows, grouped by kind.

**UX-5 · medium · Project-level actions have no consistent home.**
Evidence: Batch and Export sit as the most prominent buttons in the document sidebar under
"Process actions" (`DrawerSidebarControls.tsx:105-125`). Ontology import is hidden in the
version selector's action menu (`OntologyViewerPage.tsx:257-263`). Branch create and import
sit in the top bar (`DrawerTopBar.tsx:77-81`).
Recommendation: put actions where their object lives: project actions in a project menu,
view actions in the view header, item actions on the item. Batch becomes "Run Workflow on
many documents" (see UX-22).

### 3.2 Runs, feedback, errors and loading

**UX-6 · high · Long LLM runs lock the user inside a modal, and batches run in the browser.**
Evidence: `NerDialog.tsx:679-683` sets `closeDisabled={isBusy}`;
`OntologyGenerationDialog.tsx:641` sets `closeDisabled={isGenerating}`;
`BatchE2EDialog.tsx:577-584` sets `closeDisabled={isRunning}`. Runs take minutes. The batch scheduler, its parallel
workers and its stagger live in the browser (`batch/batchRun.ts:205-240`), so closing or
reloading the tab ends scheduling and loses the results table.
This blocks multitasking (NFR-9, FR-UI-3) and the T3-style overview of many running Threads.
Recommendation: a run is a Thread on the server. Progress shows in the Thread and in the
Thread list, never in a blocking modal. The user can leave and come back.

**UX-7 · high · The hardest task, reviewing a model change, happens in a modal on top of a modal.**
Evidence: the review dialog opens over the generation dialog (`NerDialog.tsx`, 
`OntologyReviewDialog.tsx`; `z-[70]` over `z-50`). The ontology review holds explanation,
TBox, ABox, a diff, prompts and per-entity merge cards in a `max-w-6xl` box with an inner
scroll area (`ui/ModalShell.tsx:22-30`).
Recommendation: make review a full page with its own route (UX-1), with the Ontology and
Source views available side by side.

**UX-8 · high · Errors reach the user in many forms, some raw, some silent.**
Evidence:
- API errors become `HTTP 500: …` strings with up to 220 characters of response body
  (`legacy/dmw/datamodel-workflow/frontend/src/utils/apiError.ts:63-80`).
- Backend messages are shown untranslated; only five batch messages are mapped
  (`legacy/dmw/datamodel-workflow/frontend/src/i18n/backendMessages.ts`).
- Run failures are classified by matching English substrings such as "stalled" or
  "session lost" (`NerDialog.tsx:477-492`).
- A failed guideline load is written into the content as the English Markdown heading
  `# Error loading guideline file: …` (`AnnotationField.tsx:241`).
- If the first list load fails, the whole app is replaced by "Error: …"
  (`App.tsx:980-988`). Later failures are only logged (`App.tsx:354`).
This breaks NFR-5 (one consistent error model) and is hard for domain experts to act on.
Recommendation: one error component fed by v2's typed error codes. Each code maps to an
i18n key, says what happened and what to do, and offers retry where it makes sense. Errors
stay local to the pane that failed.

**UX-9 · medium · Run state is guessed, not shown.**
Evidence: a "generation placeholder" puts an unexplained warning icon on a list row
(`RegestList.tsx:122-124`, `aria-hidden`, no tooltip). The detail hint says it "may still
be generating, or may be stale after a failed/crashed generation. If it is stale, delete it
and retry" (`generationPlaceholder.detailHint`).
Recommendation: show the run's explicit state from v2's state machine (queued, running,
waiting for input, failed, done) as a labelled badge, with the matching action (open,
retry, cancel).

**UX-10 · high · Competency questions look editable but are not saved.**
Evidence: `CQ.tsx:71` posts to `/api/regests/update/{id}`. No such route exists in the
backend (checked against every route in `legacy/dmw/datamodel-workflow/src/datamodel_workflow/`).
The call uses plain `fetch` without the auth wrapper or branch. The question list updates
optimistically and is not rolled back on error; removal needs no confirmation
(`CQ.tsx:39-44`). The "Load questions" button only logs to the console
(`CQ.tsx:112`). Questions hang off a single document, not the model.
Recommendation: leave this panel behind. In v2, competency questions are versioned project
items with their own view and checks (FR-MODEL-3, FR-MODEL-4).

**UX-11 · medium · Stubs and debug output are visible to everyone.**
Evidence: "To be implemented..." (`ontologyReview.merge.outOfScope`); "Debugging:
Generated prompts" with the full system prompt in every ontology review
(`OntologyReviewPanel.tsx:172-180`); "Store debug output on server" in the batch form;
the CQ "Load questions" stub (UX-10).
Recommendation: remove stubs; show prompts by design in the Thread step entry (the step's
prompt and inputs are part of the record, FR-THREAD-5), not as a debug block.

**UX-12 · medium · Destructive actions are everywhere and permission is checked too late.**
Evidence: a trash icon on every version row (`RegestList.tsx:128-146, 192-208, 237-253`).
Deletion "cannot be undone". The permission check runs only after the click and then shows
a "not authorised" modal (`Drawer.tsx:485-494, 741-762`). No other action is gated in the
UI: generate, accept, merge, publish and import show for every user (`permissionLevel` is
read only in `Drawer.tsx:145`).
v2 never overwrites or deletes versions (FR-VERSION-1) and has per-process curators
(FR-ACCESS-3).
Recommendation: replace delete with "scrap" or "archive" on proposals. Hide or disable
actions the user's role does not allow, with the reason on hover.

**UX-13 · medium · Importing an ontology publishes a version with no review.**
Evidence: `OntologyViewerPage.tsx:203-236` uploads the TTL with a semver bump and changelog
straight to `/api/github_ontology/upload`. No diff, no check, no reviewer. The merge review
also ends in "publish to GitHub" (`OntologyReviewDialog.tsx:388-445`).
Recommendation: every import and every merge result becomes a proposal and goes through
change-set review (FR-VERSION-3, FR-VERSION-4). "GitHub" disappears from the user's view;
the mirror is an operator concern (FR-VERSION-8).

**UX-14 · medium · Loading states block the whole app or show placeholders as data.**
Evidence: on first load the entire screen is "Loading regests..." (`App.tsx:974-978`).
List entries are created with the text "Loading…" as their `full_text`, header and TBox
(`App.tsx:289-321`, `Drawer.tsx:85-121`); if the detail fetch fails, that fallback entry is
selected and shown (`App.tsx:542-546`).
Recommendation: per-pane skeletons; never store placeholder strings in data objects.

**UX-15 · medium · A prompt is hard-coded in the frontend and pre-filled for every user.**
Evidence: `legacy/dmw/datamodel-workflow/frontend/src/config/defaultPrompts.ts` holds an
informal German prompt ("… du bist die Beste! :)") used as the default requirements in
ontology generation and batch (`OntologyGenerationDialog.tsx:5`, `BatchE2EDialog.tsx:4`).
It shows in the English UI too.
Recommendation: prompts are versioned step content (FR-WF-1), never frontend constants.

### 3.3 Terminology

**UX-16 · high · Jargon and corpus-specific words dominate the interface.**
Evidence (from `legacy/dmw/datamodel-workflow/frontend/src/i18n/locales/en/common.json`):
"Regest" in titles, list labels and empty states; NER, OPA, RAG, "TBOX (Schema)",
"ABOX (Instances)", "Top N examples", "Example limit", "Min example version",
"Selective merge fields", "E2E workflow"; the branch slug hint says it "becomes the GitHub
branch and Mongo collection suffix"; "Push to GitHub". The app calls itself "Regest
Viewer" in the top bar and "Datamodel Workflow" on the landing page.
Domain experts have little RDF or LLM knowledge (requirements §3), and DMW is
domain-neutral (requirements §2.3).
Recommendation: use the project's own vocabulary only where the project configures it
(the RG project may call documents "Regesten"). System terms come from the v2 glossary
in plain words: Document, Segment, Annotation, Schema (TBox) and Instances (ABox) with the
technical term as a hint, Examples, Model change, Proposal. Move model and retrieval knobs
behind "Advanced" in the step settings.

**UX-17 · medium · "Version" and "Branch" mean several things.**
Evidence: an annotation's "version" is the guideline tag it used (`AnnotationField.tsx:186-219`,
`NerGenerationForm.tsx:136-153`); an ontology output on a document has its own version;
the project ontology has versions as GitHub tags (`hooks/useGithubTags.ts`); and the whole
app is scoped to a branch that resets everything on switch (F10).
Recommendation: one version vocabulary across the app, shown as `ID @ version`
(FR-CORPUS-4). In v2, today's branches map to proposals (for changes) or Thread forks
(for exploring), not to a global switch.

**UX-18 · low · Copy slips.**
Evidence: "i.e." where "e.g." is meant (`drawer.searchPlaceholderFull`: "i.e. 10300057");
generic "Success!" and "Error!" titles (`ontologyGen.result.*`, `ontologyReview.result.*`);
the untranslated "(ann.)" in the Filter button (`DrawerSidebarControls.tsx:139`).
Recommendation: a short writing guide for UI text (plain, specific, no exclamation marks),
checked in review.

### 3.4 Consistency and visual system

**UX-19 · medium · The declared UI libraries are mostly unused; the real system is good.**
Evidence: `package.json` lists MUI, Material Tailwind, Headless UI, Emotion, axios,
socket.io-client and js-yaml. In the source, `@mui/material`, `@material-tailwind/react`,
`@headlessui/react`, axios, socket.io-client and js-yaml are imported nowhere. MUI icons
appear in two files (`DrawerTopBar.tsx`, `DrawerSidebarControls.tsx`); Heroicons in 20.
Tailwind 3 (`devDependencies`) and `@tailwindcss/postcss` 4 (`dependencies`) are both
listed. The actual look comes from Tailwind utilities, the semantic `app-*` classes and
the primitives in `components/ui/`, which are applied fairly consistently.
So the "mixed UI libraries" problem is mostly a dependency problem, not a visual one.
Recommendation: on carry-over, drop the unused libraries, use one icon set (Heroicons) and
one Tailwind version. Keep the token and primitive system.

**UX-20 · low · A few places bypass the theme.**
Evidence: the delete dialog's checkbox uses `border-gray-300 text-indigo-600` and
`text-gray-700` (`Drawer.tsx:707-735`), which will look wrong in dark, retro and neon.
Inline `style={{…}}` in eight files, for example `MainContent.tsx:70`.
Recommendation: use `app-checkbox` and tokens; keep the existing check scripts
(`check:duplicate-patterns`) and add a lint rule against raw colour utilities.

**UX-21 · low · Four themes to keep working.**
Evidence: `src/theme/themes/` has light, dark, retro and neon; `docs/ui-primitives.md`
lists only three. Retro and neon carry 180+ lines of overrides each.
Recommendation: treat light and dark as the tested baseline for every new view; keep retro
and neon if Johannes wants them as part of the identity (Q-UX-1), and check their contrast.

### 3.5 Accessibility basics

**UX-22 · medium · Dialogs and menus are not accessible.**
Evidence: `ui/ModalShell.tsx` renders plain `div`s: no `role="dialog"`, no `aria-modal`,
no focus trap, no Escape key, no focus return. Dropdowns close on outside `mousedown`
only (`AnnotationField.tsx:255-266`). Status icons for conflicts and placeholders are
`aria-hidden` without a text alternative (`RegestList.tsx:117-124`). The expand button of
a document row is labelled "Navigation" (`RegestList.tsx:155`). The auth cube animation
does not respect `prefers-reduced-motion` (`theme/base/auth-transitions.css`; only
`App.css:10` checks it).
Good already: the split pane is a keyboard-operable `separator` with ARIA values
(`ResizableSplitPane.tsx:142-154`); `IconButton` requires a label.
Recommendation: put an accessible dialog and menu primitive (for example Radix UI or
React Aria) behind the existing `ModalShell` and `DropdownPopover` APIs, so callers do not
change. Fix labels and text alternatives.

### 3.6 Languages (EN/DE)

**UX-23 · medium · German users can see raw keys, and parity is not checked.**
Evidence: English has 816 keys, German 811. Missing in German: `drawer.deleteWithAnnotation`
(used in the delete dialog, `Drawer.tsx:718`), `common.deleteAnnotationMessage`,
`common.deleteOntologyTitle`, `common.deleteOntologyMessage`,
`common.deleteWithAnnotation`. Because `fallbackLng` is `"de"`
(`legacy/dmw/datamodel-workflow/frontend/src/i18n/index.ts:15`), a missing German key has
no fallback and shows as the key itself. 184 values are identical in both files; most are
fine ("Status"), some are untranslated English in German ("Batch", "Split", "Top N",
"Selective merge fields" style terms). Backend text is English only (UX-8).
Recommendation: a CI check for key parity (a locale test already exists,
`src/i18n/localeEncoding.test.ts`); fall back to English for missing keys; localise errors
through codes.

### 3.7 Fit for the v2 concepts

**UX-24 · high · There is no Thread, Workflow or Step in the app.**
Evidence: the only processes are two fixed forms with hard-wired parameters:
annotation (`NerGenerationForm.tsx`) and ontology generation (`OntologyGenerationForm.tsx`),
plus a batch that chains them (`BatchE2EForm.tsx`). There is no chat, no participants, no
host, no live status, no fork, no "save as Workflow". The workflow event stream
(`utils/workflowEvents.ts`, Server-Sent Events) is the only live channel.
This is the opposite of one generic step (FR-WF-1) and no corset (FR-WF-4, NFR-7).
Recommendation: add Thread and Workflow views (§4). Render step settings generically from
the step definition; today's two forms become two step configurations. "Generate" on a
document becomes "Start a Thread on this document".

**UX-25 · high · The merge review is the best seed for change-set review, but too narrow.**
Evidence: `OntologyReviewPanel.tsx` and `OntologyMergeEntityCard.tsx` already offer
per-entity decisions (add, merge, reject), ranked match candidates with scores, field-level
choices, an "open decisions" counter, "jump to next unresolved", and blocking conflicts
that must be resolved before merging.
Gaps for v2: it compares one generated TBox with one ontology version; edits are raw Turtle
(`merge.editTbox`, `merge.editAbox`); no comments; no other item kinds (examples, CQs,
shapes, label lists) in the same change set (FR-VERSION-4); no conflict levels against
earlier decisions (FR-VERSION-5, §6.10); no curator or reviewer record (FR-VERSION-3).
Recommendation: carry the interaction pattern into a full-page change-set review: a list of
items grouped by kind and by conflict level (conflict, check, info), decision cards,
next-unresolved, a blocking counter, comments per item, then merge, send back or scrap.

**UX-26 · medium · Split view is one fixed pairing.**
Evidence: `AppSplitView` hard-wires the Regest view left and the Ontology view right
(`App.tsx:118-167`). One split ratio per branch (`splitStorageKey`, `App.tsx:1028`).
v2 needs Threads, Workflows, Ontology and Source "in different combinations and linked"
(FR-UI-2; overview §1c point 7). v1's refactor already settled mono/split panes with a view
type per pane, pinned panes and link rules (V1-S13…S15, [retrospective](carry-over/v1-retrospective.md)).
Recommendation: generalise the split: each pane picks its view type; selecting a term or a
document in one pane can follow in the other. `ResizableSplitPane` and the URL-persisted
viewer state are a good base.

**UX-27 · medium · The document page mixes source, outputs and project model.**
Evidence: `MainContent.tsx:67-120` stacks full text, annotation, a per-document ontology
(TBox, ABox, reasoning) and competency questions on one page.
In v2 a per-document model output is a Thread step output that may become a proposal; CQs
belong to the project model.
Recommendation: the Source view shows the document's text by segment with its annotations
and links to the Threads that used it. Model outputs live in Threads and proposals.

**UX-28 · low · The landing page is corpus-specific.**
Evidence: `landing.*` speaks of "medieval regests" and "charters"
(`LandingPage.tsx`, `common.json`). A local install (C-1) has no visitors to convince.
Recommendation: neutral copy set per installation, or go straight to sign-in for local
installs (Q-UX-2).

**UX-29 · low · Two routes for the profile.**
Evidence: `/profile` and `/app/profile` render the same `Profile` (`App.tsx:1013-1014,
1060`; `DrawerTopBar.tsx:25-29`).
Recommendation: one route inside the app shell.

### 3.8 Count

| Severity | Findings |
|---|---|
| high | 9: UX-1, UX-2, UX-6, UX-7, UX-8, UX-10, UX-16, UX-24, UX-25 |
| medium | 15: UX-3, UX-4, UX-5, UX-9, UX-11, UX-12, UX-13, UX-14, UX-15, UX-17, UX-19, UX-22, UX-23, UX-26, UX-27 |
| low | 5: UX-18, UX-20, UX-21, UX-28, UX-29 |

## 4. Where the Thread and Workflow views fit

Aim: add Threads and Workflows with the least change to what exists (FR-UI-1, C-6), and
leave the final layout open (FR-UI-2).

**Proposal:**

1. **Sections in the top bar.** Extend the existing view switch (`DrawerTopBar.tsx:31-75`)
   from Regest / Ontology / Split to **Threads · Workflows · Sources · Ontology**, plus
   **Reviews** once M5 lands (Q-UX-3). Each section is a route (UX-1). The Branch selector
   stays for now and is retired when proposals replace branches (UX-17).
2. **The sidebar follows the section.** Today it always lists documents. With Threads
   active it lists Threads T3-style: title, Workflow, host, live/saved state, last activity,
   unread (FR-UI-3). With Workflows active it lists the Workflow library. With Sources it
   keeps today's document list, simplified (UX-2). `Drawer.tsx` already separates the
   controls (`DrawerSidebarControls`) from the list (`RegestList`), so only the list part
   swaps.
3. **Thread view in the main area** at `/p/:project/threads/:id`: the entry log with
   attribution, step entries (prompt, inputs, versions used, model, usage) and talk entries,
   the composer with `@agent` and mentions, host and live status, fork at any output,
   hand-off, "Save as Workflow". Step outputs reuse existing viewers: the annotation span
   editor (`AnnotationTextEditor.tsx`) for annotation outputs, the merge cards for proposed
   model changes.
4. **Split becomes "open beside".** Keep `ResizableSplitPane`. Any section can open a
   second pane with Source or Ontology, for example a Thread on the left and the document
   or ontology term it discusses on the right (UX-26).
5. **Workflow view** at `/p/:project/workflows/:id@:version`: a list of steps with their
   settings and version history for the MVP; the React Flow graph is a later "should"
   (FR-UI-4).
6. **Entry points from today's screens.** "Generate" on a document becomes "Start Thread
   with…" (pick a Workflow, the document is pre-bound). Batch becomes "Run Workflow on many
   documents", which opens the orchestrator Thread (overview §3, FR-DATA-2, after MVP).
7. **Reviews** at `/p/:project/reviews/:changeSetId`, full page, Ontology and Source beside
   it (UX-7, UX-25).

```mermaid
flowchart LR
  TB["Top bar: Threads · Workflows · Sources · Ontology · Reviews"]
  TB --> TH["/threads: T3-style list"] --> TV["Thread view<br/>entries · composer · fork · hand-off"]
  TB --> WF["/workflows: library"] --> WV["Workflow view<br/>steps · versions"]
  TB --> SO["/sources: document list"] --> SV["Source view<br/>segments · annotations · used in Threads"]
  TB --> ON["/ontology"] --> OV["Ontology viewer (existing)"]
  TB --> RV["/reviews"] --> CS["Change-set review<br/>(from merge review)"]
  SV -->|Start Thread with…| TV
  TV -->|Save as Workflow| WV
  TV -->|proposal| CS
  TV -. open beside .- SV
  TV -. open beside .- OV
  CS -. open beside .- OV
```

What does not change: the theme, the primitives, the auth screens, the ontology viewer and
the annotation editor. The shell gains sections and routes; the sidebar gains a second and
third list type.

## 5. Carry-over candidates

Candidates only. Johannes decides; accepted rows go into
`docs/carry-over/carry-over-matrix.md`. Paths are under
`legacy/dmw/datamodel-workflow/frontend/`.

### 5.1 Carry over as is (or nearly)

| Candidate | Path | Why |
|---|---|---|
| Theme system: tokens, semantic `app-*` classes, four themes, theme switch | `src/theme/`, `src/components/ui/LanguageThemeControls.tsx` | Confirmed visual identity (retrospective); one source of truth already |
| UI primitives | `src/components/ui/` | Consistent, documented, small |
| Split pane | `src/components/ui/ResizableSplitPane.tsx` | Accessible, persisted; base for panes |
| Ontology viewer (structured and raw) | `src/components/ontology/viewer/`, `src/components/ontology/TtlMonacoEditor.tsx` | Works on any OWL ontology; tested relation tree; base for FR-MODEL-6 |
| Inline annotation span editor and span utilities | `src/components/ner/AnnotationTextEditor.tsx`, `src/utils/annotationSpans.ts` (+ tests) | Core of FR-MODEL-7; domain-neutral |
| Auth screens | `src/components/auth/LoginForm.tsx`, `src/auth/Verify.tsx`, `ForgotPassword.tsx`, `ResetPassword.tsx` | FR-ACCESS-1 needs exactly these |
| Markdown renderer | `src/components/ui/MarkdownRenderer.tsx` | Needed for Thread entries and guidelines |
| i18n set-up and locale files as a start | `src/i18n/` | Both languages exist; re-key with v2 terms |
| Previous / Random / Next browsing | `src/hooks/useGlobalRegestNavigation.ts` | Good for working through a corpus; rename |
| Frontend guides and maintainability checks | `docs/`, `scripts/check-*.cjs` | Keep the discipline |

### 5.2 Carry over with rework

| Candidate | Path | Rework |
|---|---|---|
| App shell | `src/App.tsx`, `src/components/Drawer.tsx`, `src/components/drawer/` | Routes per object; sections; sidebar list per section; split state out of the 1,073-line `App.tsx` into a router and a data layer |
| Document list | `src/components/drawer/RegestList.tsx`, `src/components/Filter.tsx` | One Source list, stage as facet, no delete icons |
| Modal and dropdown | `src/components/ui/ModalShell.tsx`, `DropdownPopover.tsx` | Accessible primitive behind the same API |
| Merge review | `src/components/ontology/review/` | Full-page change-set review for all item kinds with conflict levels and comments |
| Generation forms | `src/components/ner/NerGenerationForm.tsx`, `src/components/ontology/OntologyGenerationForm.tsx` | Generic step settings rendered from the step definition |
| Batch results table | `src/components/batch/BatchRunResultsTable.tsx` | Becomes the child-Thread list of an orchestrator Thread |
| Version selector and version bump | `src/components/ui/VersionSelector.tsx`, `src/components/VersionBump.tsx` | `ID @ version`; bump becomes "propose new version" |
| API client and error parsing | `src/api/client.ts`, `src/utils/apiError.ts` | Typed client on v2's error model and codes |
| Live updates | `src/utils/workflowEvents.ts`, `src/utils/progressPolling.ts` | One Thread event stream; drop polling heuristics |
| Profile | `src/components/auth/Profile.tsx` | One route; issue reporting to DMW's own issues (FR-VERSION-6) instead of GitHub |

### 5.3 Leave behind

| Candidate | Path | Why |
|---|---|---|
| Competency question panel | `src/components/CQ.tsx` | Not saved, stub button, wrong scope (UX-10) |
| Client-side batch scheduler | `src/components/batch/batchRun.ts`, `src/hooks/useBatchE2EState.ts` | Runs belong on the server (UX-6) |
| Generation dialogs as containers | `src/components/ner/NerDialog.tsx`, `src/components/ontology/OntologyGenerationDialog.tsx`, `src/components/BatchE2EDialog.tsx` | Replaced by Threads |
| Delete flows and placeholder handling | `Drawer.tsx:485-762`, `generationPlaceholder.*` | v2 never deletes versions; explicit run states |
| Hard-coded prompt | `src/config/defaultPrompts.ts` | Prompts are versioned step content (UX-15) |
| GitHub-coupled UI | `src/hooks/useGithubTags.ts`, import "Push to GitHub" | Versions come from DMW's content module |
| RG ID utilities as system code | `src/utils/regestIdParser.ts`, `regestIdFormatter.ts`, short-ID toggle | Corpus-specific; at most a configurable display ID per segmenting scheme (Q-UX-4) |
| Mock conflicts | `App.tsx:25-29` | Dead code |
| Landing copy | `src/components/LandingPage.tsx` | Corpus-specific (UX-28) |
| Unused dependencies | `package.json`: `@mui/material`, `@material-tailwind/react`, `@headlessui/react`, `@emotion/*`, `axios`, `socket.io-client`, `js-yaml`; one of the two Tailwind versions | Not imported (UX-19) |

## 6. Priorities

### 6.1 For the MVP

Ordered by when the milestone needs them ([architecture §9](architecture.md#9-mvp-build-order)).

| # | Do | Findings | Milestone |
|---|---|---|---|
| 1 | Drop unused dependencies, one icon set, one Tailwind version, as part of copying the frontend in | UX-19 | M0 |
| 2 | Routes per object; sections in the top bar; split `App.tsx` into router and data layer | UX-1, UX-5 | M0–M1 |
| 3 | One error component on v2 error codes; per-pane loading skeletons | UX-8, UX-14 | M0–M1 |
| 4 | Source list of documents with stage as a facet; working empty states; sidebar open by default | UX-2, UX-3 | M1 |
| 5 | Accessible dialog and menu behind the existing APIs | UX-22 | M1 |
| 6 | i18n key parity in CI; English fallback; new keys with v2 terms; plain-language pass on existing strings | UX-16, UX-18, UX-23 | M1 onwards |
| 7 | Remove or hide the CQ panel, stubs, debug blocks, delete icons and the hard-coded prompt | UX-10, UX-11, UX-12, UX-15 | M1–M2 |
| 8 | Thread list and Thread view; generic step settings; non-blocking run states | UX-6, UX-9, UX-24 | M3 |
| 9 | "Open beside" panes: Thread with Source or Ontology | UX-26, UX-27 | M3–M4 |
| 10 | Ontology import and merge results become proposals | UX-13, UX-17 | M2, M5 |
| 11 | Full-page change-set review from the merge review | UX-7, UX-25 | M5 |
| 12 | Hide actions the role does not allow | UX-12 | M5 |
| 13 | Search across documents, terms and Threads | UX-4 | M4 |

### 6.2 Later

- Workflow graph with React Flow (FR-UI-4).
- Freely combinable, pinned panes as in V1-S13…S15 (FR-UI-2).
- Contrast pass on retro and neon (UX-21).
- Theme-bypass clean-up beyond new views (UX-20).
- Landing page per installation (UX-28); single profile route (UX-29).
- Orchestrator Thread view replacing Batch (after the MVP, FR-DATA-2).

## 7. Open questions

- **Q-UX-1 Themes.** Keep all four themes (light, dark, retro, neon) for v2, or only light
  and dark until the final design?
- **Q-UX-2 Landing page.** Should a local install skip the landing page and open sign-in
  directly?
- **Q-UX-3 Reviews as an entry point.** The requirements name four views (Threads,
  Workflows, Ontology, Source). Should Reviews be a fifth top-level section, or live inside
  Threads and the Ontology view?
- **Q-UX-4 Display IDs.** RG uses a short ID form (`3/57` for `10300057`). Should a
  segmenting scheme be able to define such a display ID, or is it dropped?
- **Q-UX-5 C-6 versus fixes.** C-6 says the current frontend "stays as it is until the
  backend is rebuilt", while FR-UI-1 and FR-UI-5 ask to reuse and improve it. Which of the
  §6.1 items are allowed before the backend is done: only removals and wiring, or also
  the routing, error and accessibility rework?
- **Q-UX-6 Per-document model output.** Today each document can carry its own ontology
  output. In v2, is that only a Thread step output and proposal, or should the Source view
  still show "the model for this document"?
- **Q-UX-7 Batch table.** Is a batch-style results table wanted in the MVP for vetting
  runs on a few documents (FR-DATA-1), before the orchestrator exists?
- **Q-UX-8 Project vocabulary.** Should projects be able to rename system terms in the UI
  (for example "Regest" for Document), or should the UI always use the system terms?
- **Q-UX-9 Glossary.** The glossary still defines a Thread as private to one user (v1).
  Should it be updated to the shared Thread of FR-THREAD-3?
