# Intent map: Johannes's intent, screen by screen

Owner: the frontend companion (DMW Grilling). The companion records here and doesn't design. Each line points to its
record in [decisions-frontend.md](decisions-frontend.md) or directly to his verbatim words in `sources/`. Where this map
and his words differ, his words win; report the difference to the companion.

**How to use it.**
- A brief names its sections on a "Surface intent: IM-…" line (`template.dmw-brief`). Before building or reviewing,
  read [IM-RULES](#im-rules--standing-rules-for-every-screen) and those sections.
- A report or review gives a **surface verdict**:
  - Does the whole screen still meet its section?
  - Does a second component do the same job?
  - Does anything still point at a replaced entry?
- **Open** points are his to decide. Build on one reading only after asking him through the orchestrator.
  Before listing a point as open, the keeper checks his recorded words and v1 for an answer.
- **Status words:**
  - *decided* and *passed on* are his decisions, with the orchestrator.
  - *withdrawn* and *superseded* items are left out, unless a later item points back to them.
  - **built**, **not built**, **differs from the build** cite inspected source code, not a live deployment.
    **Unchecked** means no build comparison was made. Code citations were read in the shared checkout at
    `d7e2f43a7541` on 4 Nov; they do not establish the state of package worktrees or the live deployment.

**Sections:**
[IM-RULES](#im-rules--standing-rules-for-every-screen) ·
[IM-SHELL](#im-shell--top-bar-navigation-tabs-help) ·
[IM-THREADS](#im-threads--the-runs-sidebar-and-the-runs-page) ·
[IM-THREAD](#im-thread--the-run-view-starting-steps-chat-hosting) ·
[IM-WORKFLOW-LISTS](#im-workflow-lists--lists-and-choosers-of-workflows-and-items) ·
[IM-WORKFLOW-EDITOR](#im-workflow-editor--the-workflow-graph-its-legend-and-editing) ·
[IM-DOCUMENTS](#im-documents--documents-corpora-the-regest-search-import) ·
[IM-DATA-MODEL](#im-data-model--the-data-model-page) ·
[IM-CONNECTORS](#im-connectors--the-connector-and-the-connectors-page) ·
[IM-ACCOUNT](#im-account--profile-preferences-memories) ·
[IM-PROJECTS](#im-projects--projects-settings-members-permissions) ·
[IM-DEPLOY](#im-deploy--the-demo-and-the-deployed-server)

## IM-RULES · Standing rules for every screen

- **His words govern:** “loose guidance” that lets agents find relevant intent, without conflicting instructions.
  Read this section and the named screen sections before building; report ambiguities to the orchestrator.
  [29 Oct guidance](sources/johannes-intent-2026-10-27-frontend.md#loose-guidance-not-overkill-intents-without-conflicts-29-oct),
  [companion sorts, orchestrator designs](sources/johannes-intent-2026-10-27-frontend.md#the-companions-role-intent-not-design),
  [4 Nov repeated failures](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **One owner and shared parts:** “sources of truth … references rather than hardcoded”; unify repeated controls,
  searches and views; organise components by meaning, with short files and less code.
  [vocabulary references](sources/johannes-intent-2026-10-27-frontend.md#fix-the-port-in-the-vocabulary-sources-of-truth-referenced-not-hardcoded-v1-to-v5),
  [F78–F80](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80),
  [component organisation](sources/johannes-intent-2026-10-27-frontend.md#width-follows-the-content-ui-components-sorted-by-meaning-f80),
  [right ownership and less piping](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier principles: P-A/P-K require searching for competing components; P-H sorts UI code by meaning; P-G keeps personal memories with their owner.
  Decision records: [P-A to P-K](decisions-frontend.md#principles-and-lessons-from-the-28-oct-review-f78-to-f83-for-the-orchestrator), [F83](decisions-frontend.md#f83--memories-as-project-data-beside-skills-and-tools-and-shareable-withdrawn-28-oct).
- **Useful words and actions:** “actionable items not just dead displays”; no filler, repetition, unexplained internal
  labels or irrelevant metadata; details on demand and subtle hover hints. “Write for historians” still uses
  standard ontology terms first. Actions are proper buttons; links navigate. Agent-written stored text follows
  the language of the person who starts the Run.
  [F24](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F48](sources/johannes-intent-2026-10-27-frontend.md#actions-as-proper-buttons-not-links-f48),
  [F81–F82](sources/johannes-intent-2026-10-27-frontend.md#preferences-and-the-account-page-dead-displays-and-too-much-space-f81-f82),
  [standard terms and hints](sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night),
  [31 Oct stored-text language](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  P-B gives unavailable actions a reason and route forward; P-C puts current work first, with details on demand; P-F writes for historians and keeps the console as backup. No explanatory paragraphs or eyebrow labels.
  Decision records: [F48](decisions-frontend.md#f48--actions-are-buttons-not-text-links).
- **Width follows content:** “threads need to stretch widths based on elements”; forms, lists and workspaces share
  a frame but use appropriate widths, scaling down with the window. Review sidebars add width beside the Run.
  [F80 page width](sources/johannes-intent-2026-10-27-frontend.md#page-width-f80),
  [F80 response](sources/johannes-intent-2026-10-27-frontend.md#width-follows-the-content-ui-components-sorted-by-meaning-f80),
  [28 Oct review sidebar](sources/johannes-intent-2026-10-26.md#page-widths-and-the-ui-taste-questions-28-oct-night),
  [29 Oct clarification](sources/johannes-intent-2026-10-27-frontend.md#edit-in-the-thread-filled-by-the-edit-page-widths-f116-f80-29-oct). **Unchecked.**
  Decision records: [F80](decisions-frontend.md#f80--ui-split-brain-pages-built-one-by-one-instead-of-from-shared-parts), [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct).
  Earlier categories: form, list and full-width workspace; Runs, graphs, Documents and Data model take the full workspace width.
- **Names:** “better named Process Schema”; Process Schema / Prozessschema is the template, Run / Durchlauf its
  execution (“i like Durchlauf in german more”). The UI says Run, not Thread; the 3 Nov name replaces Workflow.
  Section IDs IM-THREADS and IM-THREAD stay.
  “Model” identifies its kind: LLM, data model or another specific kind. “DMW process ontology” names DMW's own.
  [Run naming](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3 Nov vocabulary](sources/johannes-intent-2026-10-27-frontend.md#a-review-of-the-vocabulary-3-nov-1616),
  [3 Nov 17:05](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906),
  [LLM route](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories--and-people-in-threads-v4-v7-f70),
  [ontology name](sources/johannes-intent-2026-10-27-frontend.md#verification-tooling-is-fundamental-v18-v19). **Unchecked.**
  Earlier records: F129 / ADR-0041 (30 Oct), P-E (one name per thing), V18 (DMW process ontology), V23 (labels served from the data model). The code name `thread` stays.
  Decision records: [F129](decisions-frontend.md#f129--naming-a-workflows-run-is-a-run-in-german-a-durchlauf), [vocabulary section](decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct).
- **Readable versions:** “semantic versioning”, labels and useful names replace hashes, UUIDs and URNs; offer
  versions that actually differ for the selected item, with the change understandable.
  [F29](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F29 accepted](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [F92](sources/johannes-intent-2026-10-27-frontend.md#only-361-documents-a-full-demo-on-the-server-tomorrow-f92-f93),
  [ontology version correction](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6). **Unchecked.**
  Decision records: [F29](decisions-frontend.md#f29--versions-people-can-read-semantic-versions-aware-of-their-changes), [ADR-0033](adr/0033-readable-versions-and-lineage.md), [F92](decisions-frontend.md#f92--the-demos-rg-holds-361-documents-not-the-corpus-its-version-is-a-raw-id).
- **Readable references:** “semantic useful information … like labels”; no “random ids and hashes”, raw IRIs or
  broken character encoding. **Differs from the build:** [TermUnit.tsx:61](../frontend/src/features/reviews/focus/TermUnit.tsx#L61)
  prints the term IRI below its name. Encoding and formatting are **unchecked**.
  [F94](sources/johannes-intent-2026-10-27-frontend.md#the-regest-viewer-on-the-document-page-f94),
  [F94 answers](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [4 Nov 09:31](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906).
- **One visual language:** “all over the place formatting” must be corrected; the existing viewer design must fit
  “agnostic DMW output”. [4 Nov 09:31–09:37](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Acceptance follows intent:** “reviewer ask the correct question”; review the whole connected research journey,
  its focus and usefulness, with the named reference products and v1 as evidence.
  [F94–F96](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [F84 end to end](sources/johannes-intent-2026-10-27-frontend.md#wait-for-the-next-demo-an-end-to-end-design-pass-first-f84),
  [drift feedback](sources/johannes-intent-2026-10-27-frontend.md#feedback-to-the-orchestrator-on-the-drift-29-oct). **Unchecked.**
  A named product's behaviour governs unless he says otherwise; otherwise follow leading practice (Lords `follow-industry-practice`). P-I judges the whole screen against intent; P-J requires the demo to show the decided design or state its departures.
  Decision records: [F35](decisions-frontend.md#f35--v1s-random-previous-and-next-buttons), [F77](decisions-frontend.md#f77--the-data-model-page-one-level-v1s-layout-real-versions), [F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled), [F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design).
- **Work happens in Runs:** “nothing starts in a modal”; every content change is a Run step with provenance (ADR-0031 D1).
  [His words](sources/johannes-intent-2026-10-27-frontend.md#no-work-starts-in-a-modal-f31-f34). **Unchecked.**
  Decision records: [F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation), [ADR-0031](adr/0031-work-happens-in-threads.md).
- **Compact settings (P-D):** “very short easy and intuitive … option cards”; declare a setting in one place.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72). **Unchecked.**

## IM-SHELL · Top bar, navigation, tabs, help

- **Four work areas:** “Documents, Threads, Workflows and Ontology … Datamodel”; memories and reviews belong in
  Runs, resources in process schemas. [F19–F21](sources/johannes-intent-2026-10-27-frontend.md#four-pages-several-corpora-tools-in-chats-and-prompts-memories-f19-to-f21),
  [F36 answer](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40). **Unchecked.**
  Decision records: [F19](decisions-frontend.md#f19--four-pages-documents-threads-workflows-ontology-or-datamodel), [F36](decisions-frontend.md#f36--the-library-steps-fewer-categories-and-one-way-to-open-a-step).
- **One shell:** “top bar being fixed fullwidth”; sidebars beneath it, one navigation owner, no private split inside
  a page. [F34](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F26](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F34 accepted](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40). **Unchecked.**
  The avatar has no frame and opens its profile menu; the top row keeps the title, project and both pinned-inbox badges left, existing controls right.
  Decision records: [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation), [F65](decisions-frontend.md#f65--the-top-bar-sections-that-read-as-one-centred), [F66](decisions-frontend.md#f66--the-avatar-without-a-square-frame), [F14](decisions-frontend.md#f14--avatars-generated-uploadable-shown-in-threads).
- **Tabs and docking:** “drag and drop tabs like in vs code”, several of any kind; tabs replace the earlier L/R
  scheme (“Yes done!”). [F90](sources/johannes-intent-2026-10-27-frontend.md#tabs-and-docking-like-vs-code-instead-of-the-split-view-f90),
  [proposal requested](sources/johannes-intent-2026-10-27-frontend.md#a-design-proposal-for-tabs-deployable-for-a-live-round-with-historians-f90-f93),
  [29 Oct acceptance; 30 Oct tab strip](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  ADR-0039 keeps one router per tab, one history and one docking component.
  Decision records: [F90](decisions-frontend.md#f90--tabs-and-docking-like-vs-code-instead-of-two-panes), [ADR-0039](adr/0039-work-tabs-a-router-per-tab-one-docking-component.md).
- **Tab strip:** “make the tab top bar a bit more outstanding”; accepted: slim project/inbox/help/account row,
  prominent tabs in each group, plain + for a new-tab page, + dropdown for the four areas and recently closed,
  pinned Runs inbox, kind/state marks and useful hover; titles name the actual content.
  [30 Oct 14:55–15:40](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [three identically named tabs](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct). **Unchecked.**
  The active tab joins its content; recently closed routes persist with the layout. Earlier statuses: SH-1/SH-1a built; SH-1b state marks and detailed hover follow W-22. These are the earlier map's records, not a new build check.
  Decision records: [F128](decisions-frontend.md#f128--the-tabs-become-the-top-bar-30-oct), [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct).
  Each group's + page offers New Run and the four section choices; its dropdown offers New Run, Documents, Process Schemas, Data model and Recently closed, opening in that group.
- **Sidebars belong to tabs:** “two side bars open one for each subarea” replaces the earlier one-sidebar default.
  [29 Oct 08:20–11:15](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **New builds:** “loading already live threads also does not work”; new, current-tab and live Runs must open
  successfully across app/server updates. [F89](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89). **Unchecked.**
  The earlier F89 requirement stays: the app announces a new build; the user need not discover the reload.
  Decision records: [F89](decisions-frontend.md#f89--the-servers-answer-could-not-be-read-when-opening-a-new-or-live-thread).
- **Focus and scrolling:** “tab bar, not sure if outline is enough”; each pane scrolls independently; closing a split
  keeps the active pane. [F22](sources/johannes-intent-2026-10-27-frontend.md#the-active-pane-stands-out-f22),
  [filled active tab](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F45](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45),
  [F53](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61). **Unchecked.**
  Decision records: [F22](decisions-frontend.md#f22--split-view-one-section-bar-on-top-decided-by-delegation), [F45](decisions-frontend.md#f45--split-view-each-pane-scrolls-on-its-own), [F53](decisions-frontend.md#f53--closing-the-split-keeps-the-active-pane).
- **Dialog actions:** “buttons say what they do”; × and clicking outside cancel. The old split-choice design was
  replaced by tabs. [F42](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45),
  [29 Oct settlement](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Decision records: [F42](decisions-frontend.md#f42--the-split-question-buttons-that-say-what-they-do-and--cancels).
- **Help:** “question mark submenu … left of Profile”, including reporting a problem; same theme and language,
  help in a new tab by default with a personal setting; short usable articles. [F13](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16),
  [help center](sources/johannes-intent-2026-10-26.md#the-help-center-27-oct-afternoon),
  [plain wording and Lotta's contribution](sources/johannes-intent-2026-10-27-frontend.md#a-review-of-the-vocabulary-3-nov-1616). **Unchecked.**
  Help includes the current page's help, the guide and glossary.
  Decision records: [F7](decisions-frontend.md#f7--help-inside-the-app), [F13](decisions-frontend.md#f13--report-a-problem-in-the-help-menu).
- **Help return, open:** “pressing question mark again to get ack to the original site”; keep the shared profile
  controls usable there. The precise return behaviour alongside the new-tab default is not specified here.
  [27 Oct help](sources/johannes-intent-2026-10-26.md#the-help-center-27-oct-afternoon). **Unchecked.**
- **Back navigation:** “consistant space … on the top left”; profile menu and page tabs must agree.
  [F79](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80),
  [F79 accepted](sources/johannes-intent-2026-10-27-frontend.md#f78-and-f79-accepted-the-connectors-pages-order),
  [F87](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89). **Unchecked.**
  Decision records: [F87](decisions-frontend.md#f87--no-way-back-from-the-profile-pages).

**Journeys:**
- switch sections;
- open a new tab with “+”, choose its section, and reopen a closed tab in either group;
- open the pinned Threads inbox;
- open two things side by side and drag a tab;
- go back from a profile page;
- open help for the current page;
- report a problem.

## IM-THREADS · The Runs sidebar and the Runs page

- **One inbox:** “The sidebar IS the Inbox”; New Run at its top left, categories and filtering there; no second
  overview or recently-merged list; choosing a schema keeps the Run view open.
  [reviews inside Runs](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23),
  [F107–F111](sources/johannes-intent-2026-10-27-frontend.md#the-deployed-demo-29-oct-the-threads-page-new-thread-and-the-workflow-lists-f107-to-f111),
  [29 Oct explicit answer](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  ADR-0031 D4 puts waiting reviews in Input. New Run explains unavailability (P-B); the read-only DMW core says why work cannot start there and where it can. One entry function starts Runs.
  Decision records: [F108](decisions-frontend.md#f108--the-threads-page-is-an-inbox-page-beside-the-sidebar-not-t3-codes-sidebar), [F107](decisions-frontend.md#f107--the-new-thread-button-is-gone), [F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later), [F110](decisions-frontend.md#f110--einen-workflow-wählen-leaves-the-thread-view).
- **T3 behaviour:** “settle … and snooze”, pin and sort by category; working Runs cannot snooze, work ends a snooze,
  person steps wake those asked, Woke lasts until opened; auto-settle is personal. Small row controls, renamable
  titles. [F44](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45),
  [snooze decisions](sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon),
  [three answers](sources/johannes-intent-2026-10-26.md#snooze-questions-and-the-sidebar-27-oct-late-afternoon),
  [F68](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward),
  [Close becomes settle](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72). **Unchecked.**
  Decision records: [F44](decisions-frontend.md#f44--settle-and-snooze-threads-as-in-t3-code), [F69](decisions-frontend.md#f69--the-more-menu-go-offline-agent-answers-every-message-and-close-go), [F68](decisions-frontend.md#f68--threads-list-smaller-row-buttons-and-renaming).
  The sidebar categories are pinned, active, working, snoozed and settled, with others' Runs also a sidebar category.
- **State is work state:** “done (green), needs input (blue), read (grey), woken (yellow) or failed/error (red)”.
  Accepted clarification: done stays green until opened, then grey; idle mid-process and approval waits are blue;
  connection is a small dot. “Input / Eingabe” replaces “waiting for you”.
  [F54](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [4 Nov 09:28–09:41](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Decision records: [F54](decisions-frontend.md#f54--thread-states-named-as-in-t3-code).
- **Others' Runs:** “A project's Runs are visible to all its members” accepted; label the shelf “Von anderen” rather
  than implying an explicit share. The earlier bare “Yes” to a waiting-person badge remains ambiguous on its own.
  [F109](sources/johannes-intent-2026-10-27-frontend.md#the-deployed-demo-29-oct-the-threads-page-new-thread-and-the-workflow-lists-f107-to-f111),
  [4 Nov 07:20–08:27](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Decision records: [F109](decisions-frontend.md#f109--shared-is-a-filter-it-could-be-a-sidebar-category-like-settled).
- **Offers and completion:** “notification to disappear once its accepted or declined”; completed, signed-off work
  settles. Remove stale library-update offers; human edits in-app still get reviewed.
  [F142–F144](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov),
  [4 Nov 09:13–09:28](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Decision records: [F142](decisions-frontend.md#f142--every-dmw-library-release-leaves-another-pin-the-dmw-library-waiting-2-nov), [F144](decisions-frontend.md#f144--tests-and-checks-never-touch-the-production-server-enforced-2-nov).
- **Erasure is distinct from settling:** “remove that accident of a run compeltely” and its mistaken data, not add
  another Close action. Demo cleanup excludes needed accounts and unrelated projects; later research permanence
  remains a separate rollout constraint. [3–4 Nov cleanup decisions](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**

**Journeys:**
- start a new Run from the sidebar;
- start the first Run in an empty project;
- find a Run someone shared;
- pin, snooze, settle and rename;
- answer a review waiting for you.

## IM-THREAD · The Run view: starting, steps, chat, hosting

**Starting and running**
- **One continuous Run:** “a thread is still a workflow run”; changing its steps derives its process, and the Run
  can later be saved as a schema. [30 Oct](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier reference: T3 Code's continuous Run, D18 (`sources/johannes-intent-2026-10-26.md:141`).
- **Start in the Run:** “nothing starts in a modal”; show preparation beside the source in the shared workspace,
  or in the current tab, with an autogenerated, renamable title. No private document split or duplicate start owner.
  [F31–F34](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [explicit no-modal rule](sources/johannes-intent-2026-10-27-frontend.md#no-work-starts-in-a-modal-f31-f34). **Unchecked.**
  Decision records: [F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation).
- **Context decides choices:** “only the workflow optiosn that have a Document as an input”; offer compatible first
  steps, name the types taken, preselect the supplied item and generate the form from the step's requirements.
  Inputs can be items other than documents, or collections.
  [F28](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F99](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [F123 repeat](sources/johannes-intent-2026-10-27-frontend.md#the-arbeit-starten-chooser-no-real-grouping-inputs-unclear-no-filter-by-document-f123-29-oct). **Unchecked.**
  New offers schemas producing the requested item, by agent or hand (ADR-0031 D3). Earlier F123 status: still not built on 29 Oct.
  Decision records: [F28](decisions-frontend.md#f28--starting-a-workflow-inputs-decide-what-can-start-and-the-form-follows-them), [ADR-0032](adr/0032-typed-inputs-and-outputs.md), [F123](decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct), [F37](decisions-frontend.md#f37--making-a-prompt-or-another-item-is-a-thread-by-agent-or-by-hand).
- **Carry the choice through:** “context to carry over”; Run this schema preselects it, choosing collapses the list
  and focuses its inputs. [F52](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F98](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105). **Unchecked.**
  Decision records: [F52](decisions-frontend.md#f52--run-this-workflow-carries-the-workflow-into-the-thread), [F98](decisions-frontend.md#f98--choosing-a-workflow-closes-the-list-and-moves-the-focus-to-its-inputs).
- **Inputs when needed:** “current workflow step requires”, accepted W-7 option B: ask at the step that needs them; missing
  first-step input blocks Start with a useful action, later inputs do not. Defaults are filled; upstream-produced
  values show which step will supply them and recursively expose that step's missing inputs.
  [W-7](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7),
  [F99–F101](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [recursive input decision](sources/johannes-intent-2026-10-26.md#answers-to-the-morning-decisions-27-oct-morning). **Unchecked.**
  Earlier decision: W-7 option B, accepted 27 Oct.
  Decision records: [F99](decisions-frontend.md#f99--inputs-not-always-documents-and-asked-where-the-step-needs-them), [F101](decisions-frontend.md#f101--the-step-reads-the-threads-subject-but-the-thread-binds-none-start-without-a-required-input).
- **Earlier work:** “start fresh or … preexisting already ran workflows”; show resumable steps as a tree with useful
  versions and distinct styling. [F30](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward). **Unchecked.**
  Decision records: [F30](decisions-frontend.md#f30--starting-from-a-document-that-already-has-runs-fresh-or-resume-as-a-tree).
- **Switch at any step:** “really important”; offer compatible schemas fed by outputs so far, showing those outputs
  and missing inputs clearly. [F126](sources/johannes-intent-2026-10-27-frontend.md#switching-workflow-at-any-step-with-the-outputs-so-far-as-inputs-f126-29-oct). **Unchecked.**
  Decision records: [F126](decisions-frontend.md#f126--at-any-step-of-a-thread-switch-to-another-workflow-fed-by-the-outputs-so-far-29-oct).
- **Current step first:** “focus AT the step”; generated, prefilled cards including prompts, other steps collapsed,
  Run one / Run to here / Run all like “a jupyter notebook”; the same result appears once.
  [F33](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F56](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F56 accepted](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7),
  [F100, F104](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105). **Unchecked.**
  Decision records: [F100](decisions-frontend.md#f100--the-steps-the-current-one-open-the-rest-collapsed-run-step-by-step-like-a-notebook), [F33](decisions-frontend.md#f33--the-thread-view-of-a-running-workflow-the-current-step-first), [F56](decisions-frontend.md#f56--the-current-step-generated-input-cards-prefilled).
- **Tool step details:** “looking at the code … or a small description”; make the used tool inspectable, with useful
  meaning instead of irrelevant hashes and Python-version details.
  [F67](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward). **Unchecked.**
- **Pull execution:** “user decide which step”; only its ready dependencies run automatically; missing input stops.
  “Stop before agent steps” belongs to the whole Run. This later answer replaces the earlier automatic-start proposal.
  [O4](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027),
  [toggle placement](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022). **Unchecked.**
- **All prompt parts visible:** “exactly filledi n with inputs … expand”; corpus description, guideline, labels,
  entries, examples, prompt template, tools, skills and LLM route are inspectable/changeable before running and
  visible in the Run graph; changing the step is recorded.
  [F103–F104](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [F148](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820),
  [O4 agent setup](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027). **Unchecked.**
  Decision records: [F148](decisions-frontend.md#f148--the-filled-prompt-and-its-parts-are-visible-and-changeable-before-a-step-runs), [F103](decisions-frontend.md#f103--the-thread-as-a-workflow-instance-which-inputs-it-runs-with-including-the-guideline), [F104](decisions-frontend.md#f104--the-same-annotations-twice-the-guideline-not-visible-and-nobody-tried-the-runs).
  The prompt template and filled values are direct inputs, not hidden under Technical; changing tools, skills or the LLM route records a step edit and derives the Run.
- **Project inputs and derived defaults:** “Defaults don't overrule project settings”; picked Run value, then
  project setting, then fixed schema default. A default may refer to the project setting. Saving a derived schema
  asks which inputs stay default or open, including human input at a later step.
  [3 Nov 09:06–09:40](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Earlier records: Q1 = A (3 Nov 09:06); ADR-0032 amendment 2; the guideline names its project-binding source and remains changeable per Run (ADR-0032 D4, 29 Oct practice, reversible).
- **Maintained dependencies:** “update all the parts that depend on ontology together”; tool-built guideline and
  related maintained inputs rebuild automatically in the same change set, whose merge waits for them.
  [3 Nov 09:39–09:42, 12:14](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Parallel work and progress:** “subthreads/subagents style like in t3 code”; project → Run → sub-run path, easy
  unblocking, elapsed time and document-count progress; name the regest(s) and current position in a collection.
  The live graph is accessible and clearly named.
  [F67 progress](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [F95 document position](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95),
  [30 Oct parallel and graph](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [F149](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820). **Unchecked.**
  The Run graph is distinct from the schema graph and can show earlier Runs (F131, VA-06).
  Decision records: [F130](decisions-frontend.md#f130--parallel-steps-as-sub-runs-as-t3-code-shows-subagents), [F131](decisions-frontend.md#f131--the-run-graph-and-the-workflow-graph-are-told-apart), [F149](decisions-frontend.md#f149--the-run-graph-is-found-and-named-as-the-runs).
- **Failure recovery:** “rerun it or use the results … error recovery step”; offer a fitting fix or step/schema
  edit at the cause's owner; clearly say what waits and how the person can unblock it. Long-running tools use the
  provider's supported result-handle flow, without unexplained arbitrary time limits.
  [F28 recovery](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [long-running tools](sources/johannes-intent-2026-10-26.md#competency-questions-in-modelling-tool-call-time-limits-and-the-github-keys-28-oct-morning),
  [30 Oct waiting](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [O5](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027). **Unchecked.**
  Decision records: [F133](decisions-frontend.md#f133--say-what-is-waiting-permissions-that-dont-block-a-better-permissions-page).

**Review and results**
- **Final review layout:** the two parts “outside of the main thread go to its sides”: outline left, context right,
  beside the Run at the reviewed step. **Differs from the build:** [ThreadPage.tsx:19](../frontend/src/features/threads/page/ThreadPage.tsx#L19)
  limits the Run to `max-w-4xl`; [WaitingStepView.tsx:67](../frontend/src/features/threads/page/currentStep/WaitingStepView.tsx#L67)
  nests the [three-column review](../frontend/src/features/reviews/page/ReviewWorkspace.tsx#L368) within it.
  [4 Nov 09:34](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906).
  At 11:11 he asked “when is this view done?” on a screenshot with arrows from both panes out to the page's edges:
  the margins (live since `e4e7f2b7f`) open only where each is 15rem wide, which his window does not leave; the
  column yielding width is `eabcc6070`, after noon
  ([4 Nov 11:11](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906)).
- **Final review content:** “only the very last gate … waits for a curator”; show the research intent, CQs, proposed
  ontology terms, reasoning and SHACL results, and what merges where, with clear focus. Earlier outputs still work
  when run only to that step; an optional review can be added anywhere. **Unchecked.**
  [F95](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95),
  [F95 answers](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [4 Nov 06:51–06:59](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906).
- **Results in the review:** “regest viewer … before merging anything”; “annotation view is a must with the spans,
  similar to the regest viewer”. Reuse that design for agnostic DMW outputs, including TBox and ABox results, with
  the source text present. **Built:** [HumanStepEntries.tsx:154](../frontend/src/features/threads/entries/HumanStepEntries.tsx#L154)
  uses [ABoxView.tsx:60](../frontend/src/features/knowledgeData/abox/ABoxView.tsx#L60);
  annotations use [AnnotationSetView.tsx:168](../frontend/src/features/annotation/AnnotationSetView.tsx#L168).
  Full design and TBox result coverage are **unchecked**.
  [F95](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95),
  [3 Nov 10:50–11:17](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022),
  [4 Nov 06:51, 09:31–09:37](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906).
- **Review focus:** “page overkill … hide the obvious”; show why this review exists, the actual content/change and
  what the person decides; distinct action meanings, no repeated facts or empty sections, only relevant checks.
  His questions about outline, conversation, decisions, checks and context are requests for clarity, not approval
  of the existing page. [F143](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov),
  [part-by-part review](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-an-annotation-change-sets-review-page-part-by-part-2-nov-about-1420). **Unchecked.**
  Decision records: [F143](decisions-frontend.md#f143--a-review-opens-as-a-separate-page-without-its-run-or-its-reason-2-nov), [F145](decisions-frontend.md#f145--the-review-page-content-first-one-meaning-per-word-nothing-repeated-no-empty-boxes).
  ADR-0031 D4 opens the review as its current Run step, never on a separate review page. Prüfung must not mean both review and checks.
- **Approve or talk:** “review and done … approval of the output”; Talk is optional. One reusable review class
  supplies reviewed content, comment and Talk; kinds add their own decisions.
  [O1 and shared class](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027),
  [3 Nov common review accepted](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Earlier record: O1; the E2 follow-up was recorded built on 3 Nov 09:06. Current conformity remains unchecked.
- **Work directly on results:** “select a label, or any artifact … ask about it”; selection adds context like T3;
  direct edits have Save/Discard. Talk after any review feeds manual changes and a prompt “To the same agent thread”,
  requesting an updated output with context/cache kept.
  [F96](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [F105 first feedback](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [F105 explicit answer](sources/johannes-intent-2026-10-27-frontend.md#talk-with-the-agent-after-any-review-step-f105),
  [29 Oct same-context answer](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Step isolation yields to this same-agent-thread requirement; how is the orchestrator's design.
  Decision records: [F96](decisions-frontend.md#f96--work-directly-on-what-the-agents-made-select-it-ask-about-it-or-edit-it-then-save-or-discard), [F105](decisions-frontend.md#f105--rerun-a-step-with-feedback-keeping-its-context).
- **Cannot-run checks:** “why did it not run”; offer the correct ownership-layer fix so the person is not stuck.
  The agreed design refuses a merge with no check run and keeps acknowledgment as the last, recorded way through
  a cannot-run finding. **Unchecked.** [O5](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027),
  [O5 decision in the proposal](workflow-design-proposal.md#0--as-agreed-with-every-ambiguity-resolved-dmw-grilling-2-nov-1934).

**Research process**
- **One reusable process:** “same underlying schema” for annotation and modelling; annotation is a reusable
  sub-schema, and both retrieve examples through shared parts. The accepted combined intent and design live in
  [workflow-intent.md](workflow-intent.md) and [workflow-design-proposal.md](workflow-design-proposal.md), not a
  separate implementation per demo.
  [F147](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820),
  [annotation sub-schema](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [combined design accepted](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923). **Unchecked.**
  F150 keeps old recorded Runs out of the seed.
  Decision records: [F147](decisions-frontend.md#f147--annotation-gets-few-shot-retrieval-through-the-same-example-sub-workflow-as-modelling), [F150](decisions-frontend.md#f150--the-seed-holds-no-old-recorded-runs).
- **CQs from research intent:** “Competency questions generated from the historians/experts intent and data”; feed
  unanswered questions into modelling, require reasons that the proposed TBox/ABox answers them, retain open ones
  for consolidation. The review itself consolidates/folds duplicate questions for now; CQ Manager can attach later.
  [V20](sources/johannes-intent-2026-10-27-frontend.md#ontology-generation-from-competency-questions-for-the-demo-v20),
  [28 Oct CQ reasoning](sources/johannes-intent-2026-10-26.md#competency-questions-in-modelling-tool-call-time-limits-and-the-github-keys-28-oct-morning),
  [missing initial CQ step](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  [3 Nov 12:14–13:02 consolidation](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Raw text for interpretation:** “expanded abbreviations … purely for helping the embedding model”; annotation
  and modelling read the original text, because expansion can change grammar/meaning.
  [F146 repeated](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820). **Unchecked.**
  Decision records: [F146](decisions-frontend.md#f146--expanded-abbreviations-serve-the-embedding-only).
- **Prepared bulk index:** “wouldn't trash the cpu for every entry again”; expand/embed the corpus once in bulk,
  retain derived vectors on the server and cache on each PC; corpus fetch takes the whole scope efficiently, without
  arbitrary size blockers. [2 Nov preparation](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  [cache accepted](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027),
  [3 Nov 13:12 whole-corpus input](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Relevant context through tools:** “not hard dump”; agents pull examples and ontology slices as tools/skills.
  Ontology compaction finds domain-relevant classes/properties and nearby graph terms, not just word matches;
  measure it against haiu/v1 recall and keep context small. The actual tools must be vetted for this purpose.
  [haiu goal](sources/johannes-intent-2026-10-26.md#ontology-compaction-as-a-dmw-tool-27-oct-evening),
  [nearby terms and examples](sources/johannes-intent-2026-10-26.md#the-ontology-slice-answers-and-the-modelling-step-27-oct-evening),
  [tool placement/reuse](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  [3 Nov 18:44, 22:02; 4 Nov 09:31–09:33](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Few-shot import and control:** “Only the 4 ttl files”; import the historian's examples, use the newest pinned
  ontology, replace the old extraction with the ABox-only process. Accepted results can become examples, with the
  v1 cutoff/deprecation rule; allow excluding the current demonstration so it cannot retrieve itself.
  [cutoff intent](sources/johannes-intent-2026-10-26.md#the-ontology-slice-answers-and-the-modelling-step-27-oct-evening),
  [cutoff accepted](sources/johannes-intent-2026-10-26.md#answers-to-the-open-decisions-list-27-oct-evening),
  [3 Nov F157–F158](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022). **Unchecked.**
- **User-built extensions:** “researcher can use the DMW to build exactly that themselves as a tool”; rule-based
  mapping is an extensible process/tool, not a new fixed core feature.
  [O3](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027). **Unchecked.**

**Chat and agent**
- **Agent work, not person chat:** “communicating with the agent and using the tools”; @ inserts documents,
  artifacts, tools and memories, / skills/prompts; people appear through person steps with avatars. Fixed tool
  parameters differ from parameters the agent chooses.
  [F21–F23](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23),
  [F70](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [@ clarified](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories--and-people-in-threads-v4-v7-f70),
  [F70 accepted](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76). **Unchecked.**
  Decision records: [F70](decisions-frontend.md#f70--the-chat-is-for-working-with-the-agent).
- **LLM per Run:** “Per thread and then propagated through agent steps”; starred dropdown like T3, per-step fallback
  only if necessary, preserving context/cache. Unavailable routes offer a picker. Preferred reasoning defaults:
  High for Claude agents, Extra high for Codex; personal preference and Run override where supported.
  [F106](sources/johannes-intent-2026-10-27-frontend.md#no-model-input-on-agent-steps-the-ontology-generated-input-cards-f106),
  [29 Oct per-Run correction](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3 Nov reasoning choice](sources/johannes-intent-2026-10-27-frontend.md#a-review-of-the-vocabulary-3-nov-1616). **Unchecked.**
  Decision records: [F106](decisions-frontend.md#f106--an-agent-step-shows-no-model-choice-the-ontology-generated-input-cards-dont-carry-it).
- **Own Run connects automatically:** “Runs on … Change”, last-used/only ready connector; others' work needs Take
  over with consent, or Fork if unavailable. Use GitHub's Fork icon; show a connect button when no agent is ready,
  not a passive message. Header actions are on one level, crucial actions visible.
  [F55, F58, F67](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F55 accepted](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7),
  [takeover fallback](sources/johannes-intent-2026-10-27-frontend.md#take-over-without-an-offer-f55),
  [header and connect button](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward). **Unchecked.**
  Decision records: [F67](decisions-frontend.md#f67--the-thread-view-round-3), [F55](decisions-frontend.md#f55--going-live-happens-on-its-own), [F58](decisions-frontend.md#f58--fork-with-githubs-fork-icon), [F32](decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission).
- **No unrelated controls:** “Go offline … not owned by a thread”; no duplicate Agent answers toggle or Close
  alongside settle. One result between log and step card; document inputs use the Documents search.
  [F69](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [F102, F104](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105). **Unchecked.**
  Decision records: [F102](decisions-frontend.md#f102--the-entry-picker-doesnt-find-what-documents-shows-a-second-separate-search).
- **Process changes:** “Keep as is” accepted for the MVP: ordinary agents use their tools; process edits go through
  the process assistant and review, conditional on the supplied processes being proven.
  [2 Nov 09:10–09:35](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **Native edit page:** “edit page that basically runs in the thread”; the editor occupies the Run, without an earlier
  Wie choice; record the editing step for provenance (F116, ADR-0031 D2).
  [His clarification](sources/johannes-intent-2026-10-27-frontend.md#edit-in-the-thread-filled-by-the-edit-page-widths-f116-f80-29-oct). **Unchecked.**
  Decision records: [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct).

**Journeys:**
- start a Run from a document;
- from New run, choose a Workflow;
- give a missing input at its step;
- run a step, run to here, run all;
- select an annotation and ask the agent about it;
- edit it, then save or discard;
- change the LLM;
- rerun with feedback;
- take over or fork.

## IM-WORKFLOW-LISTS · Lists and choosers of Workflows and items

- **Meaningful groups and favourites:** “proper grouping and organization”; distinguish DMW internal schemas,
  project schemas and reusable parts, with stars. One grouped chooser serves the sidebar and Run start; choosing
  collapses the list and focuses inputs. Two headings above one long list are insufficient.
  [F97–F98](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [F111](sources/johannes-intent-2026-10-27-frontend.md#the-deployed-demo-29-oct-the-threads-page-new-thread-and-the-workflow-lists-f107-to-f111),
  [F123](sources/johannes-intent-2026-10-27-frontend.md#the-arbeit-starten-chooser-no-real-grouping-inputs-unclear-no-filter-by-document-f123-29-oct),
  [priority repeated](sources/johannes-intent-2026-10-27-frontend.md#hand-f122-and-f123-on-as-a-priority-29-oct-0926). **Unchecked.**
  Decision records: [F97](decisions-frontend.md#f97--the-workflow-list-grouped-with-favourites-and-clear-about-parts-basis-and-project), [F111](decisions-frontend.md#f111--the-grouped-workflow-list-with-favourites-exists-in-one-of-two-lists), [F123](decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct).
  Earlier map status: favourites, project, DMW basis and parts exist as groups; F123 still rejects two headings above one long DMW-basis list as insufficient.
- **Resources live where used:** “overview page can go completely”; browse steps and resources within schemas,
  including pinned libraries. Project tooling lives in that project; the DMW basis is inherited.
  [F36–F38](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F36 clarified](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [F63](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72). **Unchecked.**
  Decision records: [F36](decisions-frontend.md#f36--the-library-steps-fewer-categories-and-one-way-to-open-a-step), [F63](decisions-frontend.md#f63--project-specific-tooling-lives-in-its-project-the-dmw-basis-is-inherited-and-swappable).
- **New items:** “without an agent, with a manual step” as well as by agent; both paths take and produce the same
  types, open the Run and show expected inputs/outputs. [F37](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward). **Unchecked.**
  Decision records: [F37](decisions-frontend.md#f37--making-a-prompt-or-another-item-is-a-thread-by-agent-or-by-hand).
- **Artifact search:** “good search … filter option for type”; reuse search, with semantic search only if its cost
  makes sense. The existing context-panel artifact finder is the map's earlier provisional owner.
  [F38](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward). **Unchecked.**
  Earlier provisional placement (29 Oct, corrected, reversible): the existing Find an artifact in the Workflow context panel gains the type filter; no second artifact search.
  Decision records: [F38](decisions-frontend.md#f38--artifacts-search-and-filter-by-type).
- **Clean versioned schemas:** “not just another workflow”; RG-specific schemas belong to RG, revisions replace
  their predecessors through derivation and versioning, and deprecated duplicates leave normal lists. No “(new)”
  names or flood of near-duplicates; call them Process Schemas.
  [fewer schemas, 30 Oct](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3 Nov 17:05, 21:32; 4 Nov 06:51, 09:06](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906),
  [name decision](sources/johannes-intent-2026-10-27-frontend.md#a-review-of-the-vocabulary-3-nov-1616). **Unchecked.**
- **Fitting steps:** “the most specific one first”; offer only steps whose input fits the item (F116, ADR-0032 D7,
  ADR-0038). [His words](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct). **Unchecked.**
  Decision records: [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct), [ADR-0038](adr/0038-items-are-kinds-of-items.md).

**Journeys:**
- find a Workflow in the sidebar and in the chooser, with the same groups in both;
- star one;
- open a part;
- make a new item.

## IM-WORKFLOW-EDITOR · The Workflow graph, its legend and editing

- **View first, edit the element:** “standard actions be simpler”; each graph card has Edit, opening its editing
  Run, without a second Ask/Open action doing the same job.
  [F36, F40](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F51](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61). **Unchecked.**
  Decision records: [F51](decisions-frontend.md#f51--the-workflow-graph-view-first-edit-on-every-card-opens-a-thread).
- **Two editing paths:** “Bearbeiten …” shows the native editor in the Run's place, Save in the same button position,
  with the editing step recorded for provenance; “Bearbeiten im Thread” preselects the item and offers compatible
  steps, most specific first. [F116](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct),
  [clarification](sources/johannes-intent-2026-10-27-frontend.md#edit-in-the-thread-filled-by-the-edit-page-widths-f116-f80-29-oct). **Unchecked.**
  Provenance records the edit step (ADR-0031 D2, ADR-0032 D12).
  Decision records: [F116](decisions-frontend.md#f116--edit-a-workflow-two-buttons-not-a-choice-in-a-thread-view-29-oct).
- **Native graph editing:** “adding nodes, connecting them … if their output and input types maatch”; choose nodes
  from steps, using the DMW ontology. [F113](sources/johannes-intent-2026-10-27-frontend.md#the-workflow-graph-the-legend-and-editing-f112-f113-29-oct). **Unchecked.**
  A type mismatch does not connect.
  Decision records: [F113](decisions-frontend.md#f113--edit-workflow-should-open-a-native-graph-editor-with-type-checked-connections).
- **Typed ports:** “datatype of the input”; required solid, optional dotted; the legend shows each actual mark,
  arrow and step icon once and explains its meaning.
  [F40](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F60](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F112](sources/johannes-intent-2026-10-27-frontend.md#the-workflow-graph-the-legend-and-editing-f112-f113-29-oct). **Unchecked.**
  Decision records: [F40](decisions-frontend.md#f40--the-workflow-graph-typed-ports-required-or-optional-and-a-clear-legend), [F60](decisions-frontend.md#f60--a-shorter-legend), [F112](decisions-frontend.md#f112--the-expandable-legend-is-useless-the-marks-were-never-explained-to-him).
- **Cards and groups:** “tool steps, agent steps, and person steps”, distinguished at a glance by theme-compatible
  colour and icon; reusable typed input cards, collapsible sub-schemas, optional steps visibly optional.
  [F61](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F61 accepted](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7),
  [F95 optional and kinds](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i). **Unchecked.**
  No definition prefix on cards: V4's step definition is the class label where terms are shown. Labels and fields come from the process ontology (V1, V4, V22).
  Decision records: [F61](decisions-frontend.md#f61--card-kinds-in-the-graph-three-step-kinds-one-typed-input-card), [F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen).
- **What makes a person step:** “open Input … human defined”; defaults or prior outputs can remove that stop.
  LLM involvement is a separate distinction (“With LLM / Without LLM”), with configurable system prompt and
  per-step instructions. [30–31 Oct decisions](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **Graph orientation and density:** “vertical layout” for narrow/mobile work; a view owns its layout and density,
  with personal defaults. [F59](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [F76](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76). **Unchecked.**
  The view's layout/density ownership and preferences default were settled as practice on 29 Oct, reversible.
  Decision records: [F59](decisions-frontend.md#f59--a-vertical-layout-for-workflow-graphs), [F76](decisions-frontend.md#f76--view-density-owned-by-the-view-default-in-preferences).
- **Update or derive:** “two named buttons”; editing can update the existing schema or create a derived one;
  provenance remains exact. [F33](sources/johannes-intent-2026-10-27-frontend.md#data-model-the-current-step-as-the-place-to-edit-editing-or-deriving-a-workflow-f19-f33),
  [accepted buttons](sources/johannes-intent-2026-10-27-frontend.md#update-or-derive-as-two-named-buttons-f33). **Unchecked.**
  Decision records: [F33](decisions-frontend.md#f33--the-thread-view-of-a-running-workflow-the-current-step-first).
  With either choice, the current Run continues as a branch.
- **Reviews and merge stay visible:** “review steps are jsut steps in a workflow”; human or agent reviews can save
  and loop; merge is the modelling schema's final step. A mature schema runs without human input apart from perhaps
  the last review; a completed Run means its own steps' requirements were met.
  [F95](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95),
  [F95 answers](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [29–30 Oct explicit answers](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **Schema and live graph differ:** “obvious in which you are”; the live Run graph shows filled inputs, outputs,
  changing states, parallel work and progress, can run steps, and opens beside the Run.
  [30 Oct live graph and distinction](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [2 Nov findability](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820). **Unchecked.**
  Decision records: [F131](decisions-frontend.md#f131--the-run-graph-and-the-workflow-graph-are-told-apart).

**Journeys:**
- open a Workflow and read it with the legend;
- Bearbeiten: add a step, connect two ports that fit, see a mismatch refused, save;
- Bearbeiten im Thread;
- edit one card.

## IM-DOCUMENTS · Documents, corpora, the regest, search, import

**Regest and results**
- **Regest and annotation results:** “take the existing regest viewers design”; DMW's own integrated view, with
  annotation spans and statements on their source text, reusable in results and reviews. “nobody ever wanted
  daniels page in a frame”. **Built:** Documents and ABox share
  [TextWithStatements.tsx:34](../frontend/src/features/sources/document/regest/TextWithStatements.tsx#L34) through
  [DocumentWithAdditions.tsx:167](../frontend/src/features/sources/document/added/DocumentWithAdditions.tsx#L167) and
  [ABoxView.tsx:60](../frontend/src/features/knowledgeData/abox/ABoxView.tsx#L60). Visual fit is **unchecked**.
  [initial carry-over](sources/johannes-intent-2026-10-26.md#rg-base-ontology-daniels-regest-viewer-the-upstream-hook-and-the-processor-scripts-27-oct-after-midnight),
  [own component](sources/johannes-intent-2026-10-26.md#answers-to-the-morning-decisions-27-oct-morning),
  [F64](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73),
  [F94](sources/johannes-intent-2026-10-27-frontend.md#the-regest-viewer-on-the-document-page-f94),
  [F94 answers](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i),
  [29 Oct answer](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3 Nov result review](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022),
  [4 Nov repeated requirement](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906).
  Earlier owner/level verdict (29 Oct practice, reversible): module D owns instance data, with Documents as its per-document lens and Data model as its overview lens; neither duplicates the other.
  Decision records: [F94](decisions-frontend.md#f94--the-regest-viewer-on-the-document-page-wired-as-agreed-but-not-the-intended-design), [F64](decisions-frontend.md#f64--the-regest-viewer-belongs-fully-in-the-documents-page).
- **Text and statements linked both ways:** “easy to digest, condense and nonredundant”, reusable elsewhere.
  **Built:** [PartStatements.tsx:49](../frontend/src/features/sources/document/regest/PartStatements.tsx#L49) highlights
  the statement's text on hover or selection; full usability is **unchecked**.
  [30 Oct O-1](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening).
  O-1 / F134 reopened the layout as a UI/UX critique loop on 30 Oct. Two blocks linked both ways was the starting proposal, not a settled layout decision; the code-presence status above does not approve that layout.
  Decision records: [F134](decisions-frontend.md#f134--the-regest-page-reopened-as-a-critique-loop).
- **Annotation notes:** “how would the Label alone … relate to where it is mant for”; distinguish annotator notes
  from label definitions and connect each note to its span.
  [2 Nov notes](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-notes-under-a-regests-annotations-2-nov-about-1755). **Unchecked.**
- **Overlapping spans:** “allow them”; keep overlapping annotations without undermining LLM performance.
  [O2](sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-open-discrepancy-items-o1-to-o5-3-nov-0027). **Unchecked.**
- **Term links:** “ontology besides it”; reuse the shared docking workspace, with personal Ask / Always / Never
  preference, not another split inside the document.
  [F26](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F75 clarification](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76). **Unchecked.**
  Decision records: [F26](decisions-frontend.md#f26--no-second-split-inside-the-document-use-the-split-view), [F75](decisions-frontend.md#f75--ontology-references-open-beside-the-regest-viewer).
- **Live view, export on demand:** “app internal version”; in-app regests read current data; Render the regests is
  an optional export, not an automatic run after acceptance. Whether views themselves are data is deferred for now.
  [28–29 Oct renderer and view rules](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**

**Sidebar and search**
- **Several corpora:** “all corpora at once, or a selection”; corpus choice belongs to the search tool and also
  controls the preview list. [F20 first statement](sources/johannes-intent-2026-10-27-frontend.md#four-pages-several-corpora-tools-in-chats-and-prompts-memories-f19-to-f21),
  [F20 clarified](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23). **Unchecked.**
  The section's name is Documents (F3).
  Decision records: [F3](decisions-frontend.md#f3--the-name-of-the-quellen-section), [F20](decisions-frontend.md#f20--several-corpora-on-the-documents-page).
- **Navigation in the sidebar:** “previous and next … brought back”, random too, at its very top; not repeated on
  the document. A focused segment reuses the existing actions, changes their context and offers whole-document return.
  [F35](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [sidebar only](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [F41 repeated](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45),
  [F27 segment](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28). **Unchecked.**
  Decision records: [F35](decisions-frontend.md#f35--v1s-random-previous-and-next-buttons), [F41](decisions-frontend.md#f41--previous-random-and-next-at-the-very-top-of-the-documents-sidebar), [F27](decisions-frontend.md#f27--a-focused-segment-one-set-of-buttons).
- **Overview and corpus card:** “give you action” to open the drawer; link the source repository and its update
  status, fold metadata behind a small arrow by the corpus name, permit horizontal sidebar resizing. “Leave the
  breadcrump out” for now.
  [F24](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28),
  [F25 deferred](sources/johannes-intent-2026-10-27-frontend.md#the-breadcrumb-is-left-out-for-now-f25),
  [F137–F138](sources/johannes-intent-2026-10-27-frontend.md#review-of-the-deployed-eddfbcf34-the-documents-sidebar-f135-to-f138-2-nov). **Unchecked.**
  Decision records: [F24](decisions-frontend.md#f24--the-documents-start-page-and-the-source-card), [F137](decisions-frontend.md#f137--the-corpus-card-is-too-big-metadata-folded-behind-a-small-arrow), [F138](decisions-frontend.md#f138--a-resizable-sidebar), [F25](decisions-frontend.md#f25--a-way-back-to-the-documents-overview-left-out-for-now).
- **One smart search field:** “two search fields should be one combined”; keys, references and text, with the same
  search in Run input pickers. Both 10300058 and 3/58 work; a short/long key toggle follows each corpus's declared
  formats, retrofitted to existing corpora.
  [F102 shared search](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105),
  [29 Oct key equivalence](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [F135–F136](sources/johannes-intent-2026-10-27-frontend.md#review-of-the-deployed-eddfbcf34-the-documents-sidebar-f135-to-f138-2-nov). **Unchecked.**
  Decision records: [F136](decisions-frontend.md#f136--show-keys-in-a-corpuss-short-or-long-form-with-a-toggle), [F135](decisions-frontend.md#f135--one-smart-search-field-instead-of-two).
- **Full search by default:** “use simeons version as default”; SQLite is the optional light mode. Preserve full-text,
  fuzzy/filter features and semantic search; vector search uses its own reusable sub-schema and prepared index.
  [F31 engine question](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [decision delegated](sources/johannes-intent-2026-10-27-frontend.md#the-search-engine-is-the-companions-call-f31),
  [default corrected](sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31),
  [F91](sources/johannes-intent-2026-10-27-frontend.md#the-demo-runs-the-light-search-search-with-filters-f91),
  [2 Nov vector sub-schema](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923). **Unchecked.**
  Decision records: [ADR-0034](adr/0034-one-search-mongodb-search-by-default.md), [F31](decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form), [F91](decisions-frontend.md#f91--the-demo-runs-the-light-search-the-search-should-carry-the-filters).
- **Search hits:** “full name … important”; full document key, click opens the whole document in a new tab, not
  just its head. Filters are wide enough, at least as capable as Simeon's branch, permit segment kinds and show
  label options before typing. [F139–F141](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-search-results-opening-a-hit-the-filter-f139-to-f141-2-nov). **Unchecked.**
  Decision records: [F139](decisions-frontend.md#f139--a-hit-shows-the-documents-full-key), [F140](decisions-frontend.md#f140--a-hit-opens-the-whole-document-in-a-new-tab), [F141](decisions-frontend.md#f141--the-filter-as-capable-as-simeons-a-segment-scope-and-a-label-chooser-that-shows-its-options).
- **Find processed regests:** “already annoated / ontologized”; show attached-data status and filter by annotation,
  ABox and TBox properties, as v1 and Simeon's work did, agnostic through DMW's ontology.
  [F88](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89),
  [F88/F94 answer](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i). **Unchecked.**
  Search filters retain status (raw, annotated, modelled), type and corpus (F91).
  Decision records: [F88](decisions-frontend.md#f88--the-regest-list-doesnt-show-which-regests-are-already-annotated-or-modelled).

**Import**
- **Lean import Run:** “choose the import tool”; one Local / Cloud path shows the concrete linked tool and starts
  its process, whose schema owns segmentation and inputs. No technical workspace/mount controls or useless corpus
  choice; inspect or derive the tool through DMW, with import help.
  [F11](sources/johannes-intent-2026-10-27-frontend.md#adding-members-publishing-importing-rg-and-the-data-tab-f11),
  [F16 questions](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16),
  [F16 decision](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18),
  [earlier Local/Cloud intent](sources/johannes-intent-2026-10-26-frontend.md#hosted-source-mirror-and-connection-the-target-design-f4-f6-f7). **Unchecked.**
  Earlier decision: I-4; one Importieren action, Local or Cloud.
  Decision records: [F4](decisions-frontend.md#f4--the-setup-card-on-quellen-import-local-or-cloud-workspace-elsewhere), [F16](decisions-frontend.md#f16--the-import-dialog-a-lean-form-that-runs-the-import-workflow).
- **Source identity and write-back:** “default off”; later write-back requires the connecting owner's Git read/write
  permissions. Import pins the actual source commit; a sample cannot claim the full corpus.
  [write-back](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10),
  [29 Oct MVP deferral; 1 Nov source identity](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Decision records: [F8](decisions-frontend.md#f8--writing-corrections-back-to-a-cloud-source).
- **Annotation editing:** “select a label … ask about it”; select to reference it in chat, or edit in place with Save
  or Discard (F96). [His words](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i). **Unchecked.**
  Decision records: [F96](decisions-frontend.md#f96--work-directly-on-what-the-agents-made-select-it-ask-about-it-or-edit-it-then-save-or-discard).

**Journeys:**
- open a document from the sidebar;
- step with previous, random and next;
- search with filters;
- see an annotated regest's labels;
- select an annotation and ask about it;
- open a term beside it;
- import a corpus.

## IM-DATA-MODEL · The Data model page

- **One level, like v1:** “tree that fills the page with its details beside it”; Data model / Datenmodell, no
  separate Data, Model or Regests tab, no redundant indented headings; readable release numbers.
  [F11](sources/johannes-intent-2026-10-27-frontend.md#adding-members-publishing-importing-rg-and-the-data-tab-f11),
  [name accepted](sources/johannes-intent-2026-10-27-frontend.md#data-model-the-current-step-as-the-place-to-edit-editing-or-deriving-a-workflow-f19-f33),
  [F64 wrong tab](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73),
  [F77 feedback](sources/johannes-intent-2026-10-27-frontend.md#the-data-model-page-f77-relayed-by-the-orchestrator-28-oct-about-0130-berlin),
  [F77 accepted](sources/johannes-intent-2026-10-27-frontend.md#f77-accepted-namespaces-the-m-points-his-orcid-f77-m-1-to-m-5-vr-8). **Unchecked.**
  Decision records: [F77](decisions-frontend.md#f77--the-data-model-page-one-level-v1s-layout-real-versions), [F19](decisions-frontend.md#f19--four-pages-documents-threads-workflows-ontology-or-datamodel), [F11](decisions-frontend.md#f11--no-data-tab-the-data-lives-under-the-ontology-page), [F64](decisions-frontend.md#f64--the-regest-viewer-belongs-fully-in-the-documents-page).
  V23 keeps OWL's own labels as the reference.
- **One view for ABox:** “bekannte individuum in the datamodel view”; reuse the document/regest view for individual
  results rather than add a second accepted-data overview; make accepted data findable and its target module clear.
  [28 Oct Instances question](sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night),
  [3 Nov F154–F156](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022). **Unchecked.**
  Earlier overview lens (29 Oct practice, reversible): classes, checks and instance counts link to their documents; per-document rendering stays in Documents. The orchestrator answers his checks/Instances questions directly.
- **Review the ontology slice:** “reusing the datamodel view … small data snippet”; browse the self-contained
  proposal beside the full ontology, understand its merged form, view and edit Turtle.
  [F95](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95),
  [F95 answer](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i). **Unchecked.**
  Decision records: [F95](decisions-frontend.md#f95--the-modelling-workflow-is-hard-to-follow-and-its-answers-arent-on-screen).
- **DMW develops itself:** “output of the DMW s own project”; the DMW project contains its process ontology, visible
  as structured data and Turtle, inherited by projects and updated through its update action, in sync with software.
  “DMW process ontology” is the accepted name.
  [F73](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73),
  [F73 accepted](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76),
  [V14](sources/johannes-intent-2026-10-27-frontend.md#the-published-vocabulary-is-the-output-of-dmws-own-process-v14),
  [V18](sources/johannes-intent-2026-10-27-frontend.md#is-this-not-an-ontology-v18),
  [V18–V19](sources/johannes-intent-2026-10-27-frontend.md#verification-tooling-is-fundamental-v18-v19),
  [software consistency](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  V15 replaces deprecated terms. The DMW core stays read-only for now; administrators develop it later (F107 addendum).
  Decision records: [F73](decisions-frontend.md#f73--the-dmw-project-is-realized-its-own-data-model-the-process-vocabulary), [F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later).
- **Standards and complete vocabulary:** “reuse existing vocab where adequate first”; review the whole ontology
  against established process/upper ontologies, not isolated invented terms. Cover actual DMW types, inputs,
  outputs, step uses, Runs, memories and controls; include definitions/examples and English/German labels. Labels
  reference the ontology, not copies in UI code; role display names come from bilingual library role definitions.
  [whole-file review](sources/johannes-intent-2026-10-27-frontend.md#the-vocabulary-rework-review-the-whole-file-against-the-standards-27-oct-late-evening),
  [plan/activity/parameters](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-27-oct-late-evening-the-project-list-f62-onward),
  [V1–V5](sources/johannes-intent-2026-10-27-frontend.md#fix-the-port-in-the-vocabulary-sources-of-truth-referenced-not-hardcoded-v1-to-v5),
  [V4–V8](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [Turtle and definitions](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories--and-people-in-threads-v4-v7-f70),
  [V21–V25](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6),
  [3 Nov 12:14 role labels](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Open item types:** “Workflows or steps … data too”; ontology-defined types, cardinalities and subclass fallback
  for views; a Run is also usable as data without mutating recorded provenance.
  [ADR-0032](sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning),
  [four questions](sources/johannes-intent-2026-10-26.md#adr-0032s-four-questions-transactions-github-the-connector-avatars-27-oct-afternoon),
  [specialisation accepted](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **Fix the unpublished vocabulary thoroughly:** “replace thigns in the DMW itself”; no deprecated aliases in the
  current vocabulary; upgrade the consumers together. Historical numbered release choices remain dated decisions,
  not permission to reset later published versions.
  [full upgrade](sources/johannes-intent-2026-10-27-frontend.md#release-metadata-and-the-upgrade-now-and-in-full-vr-8-v13),
  [deprecated labels](sources/johannes-intent-2026-10-27-frontend.md#veraltet-in-the-labels-an-astra-critique-v15),
  [replacement decision](sources/johannes-intent-2026-10-27-frontend.md#no-deprecated-terms-replace-everything-in-dmw-now-v15),
  [initial version intent](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6). **Unchecked.**
- **Reason before validation:** “reasoning first before shacl and CQs”; configurable OWL profile, then SHACL and CQ
  checks, including DMW's own ontology through DMW. A SHACL violation requires correcting shapes or modelling before
  merge. Use reasonable for now, keep the reasoner swappable toward NRESE/OWL 2 DL; Konclude is not an unexplained
  replacement.
  [F72](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [V12](sources/johannes-intent-2026-10-27-frontend.md#reasoning-shacl-and-cqs-on-the-vocabulary-itself-fix-it-thoroughly-v12),
  [V16–V17](sources/johannes-intent-2026-10-27-frontend.md#konclude-dmws-reasoner-and-checks-run-through-dmw-itself-v16-v17),
  [reasoner choice](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6),
  [29 Oct SHACL block](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier owner/level decision (29 Oct practice, reversible): the OWL profile is a project setting; the reasoner is swappable by configuration (V17).
  Decision records: [F72](decisions-frontend.md#f72--reasoning-before-shapes-and-competency-questions).
- **Several modules and namespaces:** “one file per module”; a project's term namespace is set at creation and fixed
  at first release; modules may use multiple owned namespaces. Replacement basis retains all software-written
  terms, adds extensions in its own namespace and passes consistency/SHACL/CQs. Pin external standards from the web;
  reject circular imports and conflicting versions rather than silently choose the nearest pin.
  [modules and replacement](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76),
  [M1–M5](sources/johannes-intent-2026-10-27-frontend.md#the-m-points-decided-m-1-to-m-5),
  [web pin confirmed](sources/johannes-intent-2026-10-27-frontend.md#the-web-pin-and-his-orcid-confirmed-m-5-vr-8),
  [imports](sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night). **Unchecked.**
  Earlier records: M-1/M-2 are project settings, M-5 pins standards from the web, M-6 keeps jointly changing modules in one project provisionally until Daniel answers.
- **Patterns:** “own namespace/own graph/own ontology module”; historian patterns originate in Daniel's ontologies,
  with OWL, CQs, shapes and examples as reusable library items; record pattern use and support relevant slices.
  One module per pattern was accepted after checking practice.
  [29–30 Oct pattern decisions](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
- **Release and export:** “release … process in the workflows”; reachable from Data model, project settings and
  process choices; separate release permission, ResearchSpace publishing and plain download. Ontology, CQs, shapes
  and check report ship together following ODK. Released/exported things are public, CC BY 4.0 by default.
  “For now nobody” except Johannes releases the process ontology;
  later DMW release tooling was explicitly requested.
  [F2–F5](sources/johannes-intent-2026-10-26-frontend.md#releases-on-the-ontology-page-the-sections-name-and-the-setup-card-f2-to-f4),
  [download](sources/johannes-intent-2026-10-26-frontend.md#the-download-beside-researchspace-and-which-permissions-are-installation-wide-f2-f10),
  [release process](sources/johannes-intent-2026-10-26.md#answers-to-the-morning-decisions-27-oct-morning),
  [release permission](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18),
  [restriction](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6),
  [later publishing route and ODK](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier release record: V14, R1 (b), 28 Oct night superseded V16's release-in-a-Run reading for then; V16's checks still run as a Run. Later publishing requests remain dated above.
  Decision records: [F2](decisions-frontend.md#f2--releasing-and-exporting-move-to-the-ontology-page), [F17](decisions-frontend.md#f17--a-permission-of-its-own-for-releases).
- **Creator credit:** “Thats entirely me”; Johannes is the process ontology's creator, his ORCID confirmed;
  publisher hisqu.de; Daniel owns/releases FCO/RGO and may contribute later.
  [release metadata](sources/johannes-intent-2026-10-27-frontend.md#release-metadata-and-the-upgrade-now-and-in-full-vr-8-v13),
  [creator](sources/johannes-intent-2026-10-27-frontend.md#the-vocabularys-creator-vr-8),
  [ORCID confirmation](sources/johannes-intent-2026-10-27-frontend.md#the-web-pin-and-his-orcid-confirmed-m-5-vr-8). **Unchecked.**
- **Open, M6:** “changes to multiple ontology modules … one project”; developing FCO/RGO through DMW and where those
  modules belong was left for Daniel (“I ll ask daniel on it tmr”). Do not turn the earlier separate-project
  suggestion into a settled owner decision.
  [M6 question](sources/johannes-intent-2026-10-27-frontend.md#developing-daniels-ontologies-further-with-dmw-m-6),
  [later clarification](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6). **Unchecked.**

**Journeys:**
- browse the tree and open a term;
- open a run's slice beside the full ontology;
- view the Turtle;
- release, as an administrator.

## IM-CONNECTORS · The connector and the Connectors page

- **Historian setup:** “downloadable installer that manages all on the PC side”; Set up my PC leads, with a working
  copied command as backup. Install/pair/start/connect automatically, guide agent setup, and offer onboarding at
  first sign-in. No console step in the main path.
  [F32](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F46](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-set-up-my-pc-first-f46),
  [F47 simplicity](sources/johannes-intent-2026-10-27-frontend.md#getting-the-connector-must-be-simple-f47),
  [installer](sources/johannes-intent-2026-10-27-frontend.md#following-the-guide-fails-a-downloadable-installer-instead-f47),
  [console stays backup](sources/johannes-intent-2026-10-27-frontend.md#f78-and-f79-accepted-the-connectors-pages-order),
  [F118 repeat](sources/johannes-intent-2026-10-27-frontend.md#after-pairing-starten-asks-for-a-console-command-that-isnt-found-f118-29-oct),
  [real path, no workaround](sources/johannes-intent-2026-10-27-frontend.md#no-workarounds-the-real-setup-has-to-work-f117-f118-29-oct). **Unchecked.**
  Earlier principle: P-F; Tailscale is the bar to beat, even simpler than that.
  Decision records: [F47](decisions-frontend.md#f47--getting-the-connector-as-simple-as-possible), [F32](decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission), [F118](decisions-frontend.md#f118--after-pairing-the-connector-doesnt-start-and-the-console-backup-isnt-found-29-oct).
- **One card per provider:** “like in T3 code, simple, condensed”; real product names, this PC first, only real other
  PCs thereafter, truthful live readiness, no Clickpath/test names or misleading “Ready”.
  [F49](sources/johannes-intent-2026-10-27-frontend.md#one-card-per-provider-as-in-t3-code-f49),
  [F78](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80),
  [F86](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-in-the-new-demo-claude-ready-laptop-and-desk-pc-f86). **Unchecked.**
  Decision records: [F49](decisions-frontend.md#f49--connectors-shown-per-provider-as-in-t3-code), [F78](decisions-frontend.md#f78--the-connectors-page-text-written-for-developers-test-names-a-pc-list-he-doesnt-need), [F86](decisions-frontend.md#f86--the-new-demos-connectors-page-two-pcs-he-doesnt-have-and-ready-for-an-agent-that-isnt).
- **Setup acts on the live connection:** “clickign … still doesnt work”; Set up this PC performs the available
  action, otherwise Get the connector; explanations belong in help, not a large redundant box.
  [F46](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-set-up-my-pc-first-f46),
  [F85](sources/johannes-intent-2026-10-27-frontend.md#set-up-on-this-pc-does-nothing-f85),
  [live-choice accepted](sources/johannes-intent-2026-10-26.md#page-widths-and-the-ui-taste-questions-28-oct-night). **Unchecked.**
  Decision records: [F46](decisions-frontend.md#f46--the-connectors-page-leads-with-set-up-my-pc), [F85](decisions-frontend.md#f85--set-up-on-this-pc-does-nothing-a-fundamental-flaw-in-the-connect-design).
- **Detect installed agents:** “offer to connect … not … downloading it again”; Claude Code, Codex and other
  supported agents are optional downloads with sensible defaults, not bundled duplicates.
  [installer choices](sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon),
  [detect and opt out](sources/johannes-intent-2026-10-26.md#roadmap-storage-agent-download-decision-register-vocabulary-27-oct-late-evening),
  [F117](sources/johannes-intent-2026-10-27-frontend.md#the-connector-offers-to-download-claude-code-he-already-has-f117-29-oct). **Unchecked.**
  Decision records: [F117](decisions-frontend.md#f117--the-connector-offers-to-download-claude-code-he-already-has-29-oct).
- **Tray and control:** “tray icon … keep the user in control”; recognisable DMW logo with state colour; pairing
  writes configuration and starts the connector, without asking the user to copy TOML.
  [F50](sources/johannes-intent-2026-10-27-frontend.md#keep-the-signing-route-a-tray-icon-for-the-connector-f47-f50),
  [F57 broken pairing](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61),
  [logo](sources/johannes-intent-2026-10-26.md#adr-0032s-four-questions-transactions-github-the-connector-avatars-27-oct-afternoon),
  [Tauri accepted](sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon). **Unchecked.**
  Decision records: [F57](decisions-frontend.md#f57--the-connector-flow-and-the-demos-revoked-connectors), [F50](decisions-frontend.md#f50--the-connector-in-the-tray-always-visible-in-the-users-control).
- **Fewer pairing clicks:** “why not do it directly”; avoid repeated connect confirmations and the unnecessary
  intermediate PC page; agent-auth completion updates DMW immediately.
  [F122](sources/johannes-intent-2026-10-27-frontend.md#pairing-on-khaleesi-with-011-and-the-extra-page-before-signing-in-f122-29-oct),
  [priority](sources/johannes-intent-2026-10-27-frontend.md#hand-f122-and-f123-on-as-a-priority-29-oct-0926),
  [3 Nov auth refresh](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022). **Unchecked.**
  Earlier F122 observation: seven clicks, three confirming the same pairing; direct sign-in remained open.
  Decision records: [F122](decisions-frontend.md#f122--auf-khaleesi-anmelden-opens-the-pcs-own-page-first-why-not-sign-in-directly-29-oct).
- **Tool approval here:** “in app setting … autoapprove”; the user's provider-compatible permission level controls
  tool use, and approval occurs in the current DMW session, never a browser page on an unattended remote PC.
  [28 Oct setting](sources/johannes-intent-2026-10-26.md#review-of-the-overnight-decisions-28-oct-morning),
  [29 Oct demo failure](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3 Nov 18:47, 21:32](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Tool-agnostic connector:** “agnostic for any tooling”; it provides agent/LLM access and sandbox execution;
  installing a library tool does not require a new connector. The server supplies tool files/dependencies as needed.
  [3 Nov 09:02, 12:14, 13:03](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Updates:** “as good update behaviour as t3 code”; simple in-app update for connector and providers, no repeated
  manual setup. Tray shows its version; DMW shows server version/deploy date; stale connectors offer Update.
  [27 Oct updater](sources/johannes-intent-2026-10-26.md#connector-updates-mac-signing-daniels-papers-27-oct-late-afternoon),
  [simple button](sources/johannes-intent-2026-10-26.md#follow-ups-on-the-open-list-27-oct-evening),
  [3 Nov F159–F160](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022). **Unchecked.**
- **Signing and platforms:** “Unsigned” for now on Windows/macOS; retain university/DFN signing route, self-signing
  if needed for seamless updates. Linux/macOS setup must work too; macOS release builds may use explicitly started
  GitHub CI, not continuous waste.
  [unsigned](sources/johannes-intent-2026-10-27-frontend.md#code-signing-unsigned-for-now-f47),
  [saved route](sources/johannes-intent-2026-10-27-frontend.md#keep-the-signing-route-a-tray-icon-for-the-connector-f47-f50),
  [Mac unsigned](sources/johannes-intent-2026-10-26.md#connector-updates-mac-signing-daniels-papers-27-oct-late-afternoon),
  [update signing](sources/johannes-intent-2026-10-27-frontend.md#grilling-round-on-the-deploy-candidate-3-nov-from-1022),
  [4 Nov macOS](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Agent capabilities:** “Can't it be fetched?”; provider facts live with LLM routes. Unknown context size can be
  entered where the LLM is picked; a disconnected picker offers Connect. Cloud/server-key routes require admin
  permission for the designated project group.
  [F39](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [fallback input accepted](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [server-key group](sources/johannes-intent-2026-10-26.md#review-of-the-overnight-decisions-28-oct-morning). **Unchecked.**
  Decision records: [F39](decisions-frontend.md#f39--model-capabilities-fetched-kept-with-the-models-and-a-connect-button).
- **Server keys:** “ability to monitor … not … set that in our app”; show spend/budget with clear setup help.
  Route-name formats, call/token limits and errors must be understandable; GTA must actually start.
  [monitoring](sources/johannes-intent-2026-10-26.md#server-key-monitoring-the-v1-github-app-issue-reporting-and-the-regest-viewer-28-oct-morning),
  [F124–F125](sources/johannes-intent-2026-10-27-frontend.md#the-server-key-fails-gta-could-not-be-started-f124-f125-29-oct). **Unchecked.**
  Earlier F124 observation: route names rejected spaces with only the browser's format message; the required format remained open.
  Decision records: [F124](decisions-frontend.md#f124--adding-a-server-key-routenname-refuses-spaces-without-saying-which-format-29-oct).
- **PC concurrency setting:** “limited or unlimited … 5 or so by default”; visible connector setting rather than
  unexplained hard agent slots. [30 Oct](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**

**Journeys:**
- first sign-in, install, pair; your own Claude Code and Codex are found; first agent turn;
- see which PC you are on.

## IM-ACCOUNT · Profile, preferences, memories

- **Profile menu and return:** “opened and closed by clicking on it”; avatar menu and profile tabs agree in names,
  with one consistent top-left way back.
  [F14 menu](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18),
  [menu A accepted](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23),
  [F79](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80),
  [F79 accepted](sources/johannes-intent-2026-10-27-frontend.md#f78-and-f79-accepted-the-connectors-pages-order),
  [F87](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89). **Unchecked.**
  Decision records: [F79](decisions-frontend.md#f79--the-profile-area-the-menu-and-the-page-tabs-disagree-and-memories-sit-there-unexplained), [F87](decisions-frontend.md#f87--no-way-back-from-the-profile-pages).
- **Avatar:** “random generated upon account creation”, unique flowing pattern fallback, or upload/crop up to 2 MB;
  user messages on the right and shared Runs show it, without a square frame. Later accepted seed is account ID only, replacing
  the earlier username+ID suggestion. Picture upload must work on the server.
  [F14](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16),
  [seed correction](sources/johannes-intent-2026-10-26.md#adr-0032s-four-questions-transactions-github-the-connector-avatars-27-oct-afternoon),
  [F66 frame](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward),
  [F114 upload](sources/johannes-intent-2026-10-27-frontend.md#administrator-the-profile-picture-and-the-missing-rg-project-f114-f115-29-oct). **Unchecked.**
  Decision records: [F14](decisions-frontend.md#f14--avatars-generated-uploadable-shown-in-threads), [F66](decisions-frontend.md#f66--the-avatar-without-a-square-frame), [F114](decisions-frontend.md#f114--setting-a-profile-picture-fails-on-the-server-for-any-picture).
- **Preferences:** “very short easy and intuitive … option cards”, like language/theme, with details on hover.
  Personal defaults cover sidebar layout, language, theme, auto-settle, opening terms beside documents, graph
  orientation and density; each view owns its current layout/density. Help opens in a new tab by default.
  [F34 settings](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward),
  [F71](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [F75–F76](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76),
  [F81](sources/johannes-intent-2026-10-27-frontend.md#preferences-and-the-account-page-dead-displays-and-too-much-space-f81-f82),
  [help preference](sources/johannes-intent-2026-10-26.md#the-help-center-27-oct-afternoon). **Unchecked.**
  Decision records: [F71](decisions-frontend.md#f71--user-settings-as-short-option-cards), [F81](decisions-frontend.md#f81--personal-preferences-as-compact-option-cards-not-radio-lists-with-paragraphs), [F34](decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation), [F69](decisions-frontend.md#f69--the-more-menu-go-offline-agent-answers-every-message-and-close-go), [F75](decisions-frontend.md#f75--ontology-references-open-beside-the-regest-viewer), [F76](decisions-frontend.md#f76--view-density-owned-by-the-view-default-in-preferences), [F59](decisions-frontend.md#f59--a-vertical-layout-for-workflow-graphs).
- **Account order and actions:** “actionable items not just dead displays”; account, then preferences higher up,
  connections condensed at the bottom, one service/action per line.
  [F82](sources/johannes-intent-2026-10-27-frontend.md#preferences-and-the-account-page-dead-displays-and-too-much-space-f81-f82),
  [F119](sources/johannes-intent-2026-10-27-frontend.md#the-account-page-preferences-higher-connections-condensed-at-the-bottom-f119-29-oct). **Unchecked.**
  Decision records: [F82](decisions-frontend.md#f82--the-account-page-actions-instead-of-dead-displays), [F119](decisions-frontend.md#f119--the-account-page-preferences-higher-connections-condensed-at-the-bottom-29-oct).
- **Personal memories only:** “sharing memories is jsut off the table”; the later answer withdraws project/shared
  memories. People fully manage/delete their own; former-member/bulk cleanup is administrative. Creation and edits
  use supplied DMW processes/skills, accessible from their Runs, not a separate work-area page.
  [initial process](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23),
  [initial shared idea, withdrawn](sources/johannes-intent-2026-10-27-frontend.md#memories-as-project-data-beside-skills-and-tools-f83),
  [later withdrawal](sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night),
  [29 Oct J01 and cleanup](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  J-01 (a), 29 Oct: no project-wide memories; project knowledge goes into reviewed items, skills or artifacts. Offer existing project memories to their authors. Administrator Clean up memories handles only former members and bulk cleanup.
  Decision records: [F83](decisions-frontend.md#f83--memories-as-project-data-beside-skills-and-tools-and-shareable-withdrawn-28-oct).
- **Saving memories:** “also a switch in the personal settings”; one three-valued personal permission for agent
  saving, not repeated controls. [30 Oct D4](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier records: F132, D-4 (30 Oct), one personal setting with three values.
  Decision records: [F132](decisions-frontend.md#f132--saving-memories-one-personal-setting-and-a-switch-for-it).
- **Git connections:** “personal now; project-owned … once … owners agree”, accepted; reuse the existing GitHub
  setup where possible and explain it in help. [connection ownership](sources/johannes-intent-2026-10-26.md#adr-0032s-four-questions-transactions-github-the-connector-avatars-27-oct-afternoon),
  [help accepted](sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon),
  [existing setup](sources/johannes-intent-2026-10-26.md#server-key-monitoring-the-v1-github-app-issue-reporting-and-the-regest-viewer-28-oct-morning). **Unchecked.**

**Journeys:**
- set a picture;
- change the language, theme and auto-settle time;
- find my memories;
- go back.

## IM-PROJECTS · Projects, settings, members, permissions

- **Project menu and settings:** “like linear or vercel”; managing/creating projects is in the project dropdown;
  settings have their own page, including permissions. [F1](sources/johannes-intent-2026-10-26-frontend.md#projects-page-and-the-grid-icon-f1),
  [settings accepted](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10). **Unchecked.**
  Decision records: [F1](decisions-frontend.md#f1--where-manage-projects-lives).
- **Protected DMW core:** “greyed out and only for admins”; visibly protected basis, read-only for now, later
  administrators develop it inside DMW. Authoring its own core and publishing draft PRs was accepted separately;
  software releases remain the distribution route.
  [F62](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward),
  [read-only now](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct),
  [later authoring agreement](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier protection record: ADR-0037 D5.
  Decision records: [F62](decisions-frontend.md#f62--the-dmw-core-project-is-protected-greyed-out-and-for-administrators), [ADR-0037](adr/0037-the-dmw-library-is-part-of-dmw.md), [F107 addendum](decisions-frontend.md#f107-addendum--the-dmw-core-read-only-for-now-editable-by-administrators-later).
- **Project owns its tooling:** “tooling within their project”; no separate RG library. The default inherited DMW
  basis is shown, updateable and replaceable; only genuinely shared items need a separate library. Ontology-only
  basis updates apply automatically with a project announcement; human changes in-app remain reviewed.
  [F63 first correction](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward),
  [F63 accepted](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72),
  [F120 repeated](sources/johannes-intent-2026-10-27-frontend.md#rg-library-on-the-server-f63-isnt-built-f120-29-oct),
  [automatic deploy update](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov),
  [3 Nov 09:06](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Earlier historical status: built 29 Oct at `e3c404cb`, live with the morning update's fresh RG load (F120); current deployment remains unchecked.
  Decision records: [F63](decisions-frontend.md#f63--project-specific-tooling-lives-in-its-project-the-dmw-basis-is-inherited-and-swappable), [F120](decisions-frontend.md#f120--rg-library-on-the-server-f63-built-tonight-not-yet-deployed-29-oct).
- **Permission scopes:** “multiple levels of groups per isntallation … certain projects”; installation defaults and
  limits, project choices within them, each person controls their own PC. Release is a separate permission; paid
  server tokens need membership in the allowed project group.
  [F10](sources/johannes-intent-2026-10-26-frontend.md#the-download-beside-researchspace-and-which-permissions-are-installation-wide-f2-f10),
  [F17–F18](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18),
  [groups accepted](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
  [server routes](sources/johannes-intent-2026-10-26.md#review-of-the-overnight-decisions-28-oct-morning). **Unchecked.**
  Installation-level groups receive access to projects like GitHub organisation teams on repositories (29 Oct practice, reversible).
  Decision records: [F10](decisions-frontend.md#f10--permissions-on-screen), [F17](decisions-frontend.md#f17--a-permission-of-its-own-for-releases), [F18](decisions-frontend.md#f18--permission-groups).
- **Group permission sets:** “at least as gooed as discords … preferably better than teamspeaks”; ordered groups,
  clear priority, tidy grouping, combined choices, fewest actions. A project can inherit, enable or disable each
  included installation-group permission. The one access-request mechanism has one feature switch.
  [30 Oct F133; 1 Nov revision 3](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  The groups are permission sets ordered in one list per scope (permissions revision 3, accepted 1 Nov; accounts.md, Groups as permission sets).
- **Unblock and invite:** “communicate clearly what things are waiting for”; easy curator assignment, new-user default
  group, invite from a permission/group context so invitees already have the role and need no extra approval.
  [30 Oct F133; 1 Nov invitation correction](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  The permissions page has an implementer↔critic UI/UX loop; project permissions decide who may take over a waiting request.
  Decision records: [F133](decisions-frontend.md#f133--say-what-is-waiting-permissions-that-dont-block-a-better-permissions-page).
- **Membership:** “one field”, searchable suggestions; last administrator cannot demote/remove themselves, controls
  disabled with the reason. Administrators can add existing people and set groups from a person's card; project
  settings must expose the relevant installation groups.
  [F11 member search](sources/johannes-intent-2026-10-27-frontend.md#adding-members-publishing-importing-rg-and-the-data-tab-f11),
  [first last-admin concern](sources/johannes-intent-2026-10-27-frontend.md#the-last-project-administrator),
  [F12](sources/johannes-intent-2026-10-27-frontend.md#greying-out-the-last-administrators-controls-f12),
  [F12 repeated and one field accepted](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16),
  [F127](sources/johannes-intent-2026-10-27-frontend.md#other-users-arent-in-rg-add-them-or-a-screen-to-add-them-f127-29-oct),
  [4 Nov 07:26–08:08](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Decision records: [F127](decisions-frontend.md#f127--the-servers-other-accounts-arent-members-of-rg-29-oct), [F12](decisions-frontend.md#f12--the-last-project-administrators-controls-are-greyed-out), [F15](decisions-frontend.md#f15--adding-members-one-field-with-suggestions).
- **Account administration:** “administer accounts as head admin … remove permissions”; reachable from the account
  menu. Accepted: deactivate now; before rollout, GitLab-style deletion removes personal data while preserving
  contributions under a deleted-account placeholder. Demo-only imported test accounts may be deactivated.
  [4 Nov 08:01–08:19](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Delete a project:** “danger zone … red … type the porjects name once more”; administrators only, protected core
  cannot be deleted. Restore remains possible after the 30 days until purge starts, with admin restore/purge.
  [F121](sources/johannes-intent-2026-10-27-frontend.md#deleting-a-project-a-danger-zone-for-administrators-f121-29-oct),
  [later restore choices](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Decision records: [F121](decisions-frontend.md#f121--deleting-a-project-a-danger-zone-for-administrators-29-oct).
- **ResearchSpace:** “one … not more than one”; installation owns it and its seamless lifecycle; project setting
  enables publishing. Show ResearchSpace, not backend names QLever/NRESE, to the researcher.
  [F5](sources/johannes-intent-2026-10-26-frontend.md#releasing-to-a-connected-researchspace-f2-f5),
  [lifecycle and one instance](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10),
  [scope accepted](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10). **Unchecked.**
  Decision records: [F5](decisions-frontend.md#f5--a-researchspace-for-the-project-started-from-its-settings).
- **Checkpoint and backup:** “Download only” for MVP: anyone who can read downloads the whole project's Git as one
  bundle, Settings → General → Export → The whole project. Automatic push mirror to the owner's private account
  and source write-back are later; project Git/checkpointing itself is built in.
  [earlier mirror intent](sources/johannes-intent-2026-10-26-frontend.md#hosted-source-mirror-and-connection-the-target-design-f4-f6-f7),
  [initial deferral](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10),
  [29 Oct J02; 2 Nov final choice](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier record: J-02 (a), 29 Oct; the 2 Nov download-only choice narrows it as recorded above.
  Decision records: [F6](decisions-frontend.md#f6--backing-up-a-project-to-the-owners-git-account), [F8](decisions-frontend.md#f8--writing-corrections-back-to-a-cloud-source).
- **Namespace settings:** “multiple namespaces”; term namespace and modular ontology ownership are covered in
  [IM-DATA-MODEL](#im-data-model--the-data-model-page), not a second project-specific implementation.
  [M1–M5](sources/johannes-intent-2026-10-27-frontend.md#the-m-points-decided-m-1-to-m-5). **Unchecked.**
  M-1/M-2 belong to project settings. Earlier M-6 provisional reading: the one FCO/RGO project is RG; it waits for Daniel's answer (asked on 29 Oct), not a newly decided conflict.

**Journeys:**
- switch projects;
- open the project settings;
- add a member;
- give a group a role;
- open the DMW core as an administrator and see why nothing can start there.

## IM-DEPLOY · The demo and the deployed server

- **Usable full demo:** “a build that works”; full RG corpus and search, real DMW and RG projects, own connectors
  installable by historians, no fictional PCs masquerading as live connections. v1 accounts carry over; v1 Runs and
  annotations do not. A deploy includes the data-loading step (D-7), not just software.
  [working build](sources/johannes-intent-2026-10-26.md#a-working-demo-build-27-oct-morning),
  [F86](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-in-the-new-demo-claude-ready-laptop-and-desk-pc-f86),
  [F91](sources/johannes-intent-2026-10-27-frontend.md#the-demo-runs-the-light-search-search-with-filters-f91),
  [F92–F93](sources/johannes-intent-2026-10-27-frontend.md#only-361-documents-a-full-demo-on-the-server-tomorrow-f92-f93),
  [historians' deployment](sources/johannes-intent-2026-10-27-frontend.md#a-design-proposal-for-tabs-deployable-for-a-live-round-with-historians-f90-f93),
  [F115](sources/johannes-intent-2026-10-27-frontend.md#administrator-the-profile-picture-and-the-missing-rg-project-f114-f115-29-oct),
  [preinstalled RG repeated](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct),
  [29 Oct migration decisions](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier records: P-J; loading the projects is runbook D-7.
  Decision records: [F86](decisions-frontend.md#f86--the-new-demos-connectors-page-two-pcs-he-doesnt-have-and-ready-for-an-agent-that-isnt), [F91](decisions-frontend.md#f91--the-demo-runs-the-light-search-the-search-should-carry-the-filters), [F92](decisions-frontend.md#f92--the-demos-rg-holds-361-documents-not-the-corpus-its-version-is-a-raw-id), [F115](decisions-frontend.md#f115--the-server-has-only-the-dmw-project-rg-was-never-loaded), [F93](decisions-frontend.md#f93--a-full-demo-on-the-server-tomorrow-how-to-set-it-up).
- **End-to-end acceptance:** “whole research workflow and datamodel flow”; inspect the connected journey, design,
  outputs and live build constraints (including picture upload), not only local pieces. Use guided sandbox walks;
  clean their fixtures afterwards.
  [F84](sources/johannes-intent-2026-10-27-frontend.md#wait-for-the-next-demo-an-end-to-end-design-pass-first-f84),
  [stable historian workflow](sources/johannes-intent-2026-10-27-frontend.md#the-review-closes-a-stable-demo-for-historians-with-a-working-connector),
  [F114](sources/johannes-intent-2026-10-27-frontend.md#administrator-the-profile-picture-and-the-missing-rg-project-f114-f115-29-oct),
  [29–31 Oct acceptance loops](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening). **Unchecked.**
  Earlier acceptance (orchestrator, 29 Oct): checks run on the deployed build including CSP; walk its journeys. Every feature's required service must run, including GTA for server keys (F125).
  Decision records: [F114](decisions-frontend.md#f114--setting-a-profile-picture-fails-on-the-server-for-any-picture), [F125](decisions-frontend.md#f125--adding-a-server-key-fails-the-servers-gta-could-not-be-started-29-oct).
- **Production isolation:** “don't actuallyconnect to the productio ndatabase or clutter anything”, enforced.
  Demo purge permissions were narrow later exceptions, not a standing grant for tests or live access.
  [F144](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov),
  [4 Nov bounded purge](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
  Decision records: [F144](decisions-frontend.md#f144--tests-and-checks-never-touch-the-production-server-enforced-2-nov).
- **Clean seed and demo:** “seed should not have failed old runs”; fresh outputs, no stale runs/annotation sets or
  review history counted as approval. Superseded schemas fold into versioned lineage; accounts and still-needed data
  remain. Completed embeddings/search survive settling the producing Run.
  [F43](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45),
  [F150](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-modelling-workflow-the-run-graph-expanded-abbreviations-prompts-and-inputs-seeded-runs-2-nov-about-1820),
  [seed proposal accepted](sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  [1–2 Nov fresh start](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  [3–4 Nov exact cleanup decisions](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Workshop demos:** “tbox creation on a new regesta” and “abox creation”, vetted tools and inputs, CQs, shapes,
  historian reference ontology and one final curator merge review; realistic RG 3/57 research intent, then another
  ABox regest. Regest/annotation views must exist before the demo Run, with optional reviews still usable earlier.
  [3 Nov 21:41–22:02; 4 Nov 06:51–06:59, 09:31](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Demo setup approval:** “no second approval for all the demo setup”; on 4 Nov he treats the seed's renderer-tool
  update as approved, rather than leave it waiting for another curator. This is a dated demo exception.
  [4 Nov 09:28](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**
- **Workshop deployment window:** “noon is the absolut latest” on 4 Nov, following the 10:00 agreement and
  planned 10:45 hand-over; future workshop avoidance is on his word.
  [4 Nov 07:01, 09:05](sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906). **Unchecked.**

**Journeys:**
- sign in on the server as a fictional user;
- open RG;
- walk every section's journeys above;
- set a picture.
