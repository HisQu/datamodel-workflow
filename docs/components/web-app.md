# Web app shell: side columns and split view

Status: built provisionally, awaiting acceptance (2026-10-21) · Owner: web app
(`frontend/src/shell/`, `frontend/src/ui/layout/`) · Satisfies FR-UI-2 ("views …
combinable and linked to each other"), NFR-1

Johannes, on the curation page
([verbatim](../sources/johannes-intent-2026-10-21.md#verbatim)): "I would like the right
column as well as the left column be collapsable just like the left column on all the
other pages -> and we need to be able to split view on all pages to have two pages at once
by our choice so we can see for example the source or the ontology side by side with the
decisions".

This section covers the shell only. The pages keep their own layouts; the Reviews page's
three panes are [curation-ui.md CU-1](curation-ui.md#cu-1--one-page-three-panes-outline-focus-context).

## WA-1 · One collapsible-column mechanism

- One hook keeps a column's open state in local storage under a stable key
  (`useStoredOpen`). Every collapsible column of a page uses it
  (`dmw.columns.<page>.<column>`); a tab's sidebar is kept by its tab (WA-10). State is per page kind,
  not per record: closing the Reviews context column closes it on every review.
- One component draws a page column (`CollapsibleColumn`). Open, it shows the column with a
  collapse button in its corner. Closed, it leaves a narrow rail with an expand button and
  the column's name, so the column is never lost. Both buttons are real buttons with
  `aria-expanded` and `aria-controls`; their labels are in English and German.
- The Reviews page uses it for the outline (left) and the context (right). The keys `[`
  and `]` toggle them, beside the other review keys (CU-8). The focus pane takes the room.
- No other page has a side column today. The Thread page's "beside" pane (`?beside=`) is a
  resizable split of its own and stays as it is. *Superseded by
  [WA-10](#wa-10--the-workspace-owner-places-every-page) (accepted 2026-10-27, F34): the beside pane goes,
  and the split view does its job.*

## WA-2 · Split view: a second page beside the first

*Superseded by [WA-10](#wa-10--the-workspace-owner-places-every-page) (accepted 2026-10-27, F34):
one owner, one top bar, and no second section bar in the side pane.*

```
┌ top bar: project ········ sections | [split view] [swap] ········ ? · avatar ────┐
├ sidebar ┬──────── main page (the route) ─────────┬┬──── side page (a route) ──────┤
│         │ e.g. /reviews/<change set>?unit=…       ││ sections · own sidebar          │
│         │                                         ││ e.g. /sources/<document>        │
└─────────┴─────────────────────────────────────────┴┴────────────────────────────────┘
                                               divider: drag or arrow keys
```

- **Address.** The main page is the address as before. The side page is the query parameter
  `split`, holding a path of the app (`/reviews/abc?unit=t1&split=%2Fsources%2Fdoc1`). So
  a split layout can be linked, bookmarked and survives reload. Only same-app paths are
  accepted (`/…`, never `//…` or a scheme); a `split` inside `split` is dropped.
- **Two real routes.** The side page is the same app in a same-origin frame, opened on that
  path. It has its own navigation (the sections and its own sidebar) and its own back
  history; pages, their keys, dialogs and unsaved-draft guards behave exactly as in a tab
  of their own. The frame has no project picker, language, theme or profile controls: it
  follows the main page's project, language and theme.
- **Keeping the address current.** The side page tells the main page its path with
  `postMessage` (same origin only, checked on both ends); the main page writes it into
  `split` without a new history entry. Pages that rewrite their own query (the Reviews
  unit, for example) drop `split`; the shell puts it back.
- **Controls.** The top bar's split button opens the side page (Sources; Ontology when the
  main page is Sources) and closes it again. The side page's own sections choose what it
  shows. Swap exchanges the two pages. The divider is the shared resizable divider: drag it
  or use the arrow keys, Home and End; its position is kept in local storage.
- **Layout by pane width.** Each page's pane is a size container. A page that has columns
  lays them out by the room its pane has (`pane-md:` from 640 px, `pane-lg:` from 960 px),
  not by the window's width. The Reviews page does so; other pages still use the window's
  width and can move over when they need it. The side page's sidebar starts closed.
- **Narrow screens.** Below 1024 px only the main page shows, and the split controls hide.
  The address keeps `split`, so a wider window shows the side page again.
- **Framing.** The built app's headers allow framing by its own origin only
  (`frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN`); other sites still cannot frame
  it. The API keeps `DENY`.

**Why a frame and not a second router in the same page.** React Router has one router per
page; a second needs its internal contexts reset, and fixed overlays, window-wide keys
(the Reviews page listens on `window`) and full-height layouts would leak between the
panes. A frame isolates all of that with standard browser behaviour. It costs a second
copy of the app in memory and a second live connection while the split is open.

## WA-3 · A tool that needs the PC owner's approval

A tool version runs on a PC only after its owner approves it there (security review H-1).
The connector then refuses the turn with `tool_consent_required`, as a wait (TR-B1-01, 29 Oct):
the server keeps the turn queued and sends it again, and the step runs once approved. The
Thread shows **Pending approval**, the current step **Waiting for approval**, and its notice says:

- for the host, where that PC takes answers from the web app (connector.md TA-6, 29 Oct; built provisionally,
  awaiting acceptance), in the current step or, for a tool run an agent asked for, in that run's block: "‹tool› wants to run on ‹PC›", who wrote and reviewed it, **Approve** and **Decline**,
  the details on demand, and "Runs on ‹PC›, not on this PC" when this browser is known to be on another PC.
  The answer goes through the server to that PC's connector, which decides; its answer shows beside the
  buttons. Otherwise one sentence, that only the owner of the hosting PC allows this new version, once, on that
  PC's approval page;
- for the host, **Open the approvals on ‹PC›**, which opens that page on the PC through the server (F85), the
  second place to answer; the first answer wins;
- folded under **Use a command instead** (F47: the console is only the backup; DR-C-01, 29 Oct): the tool
  and its version, and one command, copied by one click, `dmw-connector tools approve --server <origin>` in
  a terminal on that PC. Developer variants (`--config`, `just connector-approve-tool`) stay in the
  connector's docs;
- that it waits for the approval on ‹PC› and runs by itself once approved, so there is nothing
  to retry. The Thread's header says "Runs on: ‹PC›, not this PC" in the same case.

## WA-4 · Tool calls, condensed per agent turn

Status: built provisionally, awaiting acceptance (2026-10-21).

Johannes: tool calls and the data passed through should be condensed and accessible in the
Thread view, "similar to how T3 Code does it … more condensed options, maybe a setting for
the user if they don't want to see any tool calls, like the usual". A data-modelling turn used
to show 20 to 40 rows of "Tool search_corpus: ok, 63 ms".

- **One block per turn.** Consecutive `tool_call` entries of one turn fold into one block:
  "Worked 2 min · 23 tool calls", with "· 2 failed" when some failed. It is collapsed by
  default. The agent's answer, step outputs and tool steps stay outside it, as before. Log
  order holds ([threads.md T-1](threads.md#t-1--one-append-only-gap-free-log-per-thread)):
  anything between two calls ends the block. An agent's saved memory stays its own card.
- **One line per call.** Opened, the block lists each call as one plain line, what it did
  and what came back: "Searched the corpus for "vac." → 12 passages". A failure shows in
  the danger colour with its reason (the recorded problem detail, LRG-4). Opening a line
  shows the recorded input and result summary, the references read as chips, and links for
  the change set, output entry or memory a call names.
- **The tool owns its line.** Each MCP tool declares its line next to its name, in English
  and German (`call_line`, [mcp-endpoint.md](mcp-endpoint.md#what-is-recorded)). The
  endpoint stores it on the `tool_call` entry as `summary`. Failed calls and entries without
  one show a generic line ("Called search_corpus"). The web app has no per-tool cases. A
  saved run recorded before tools had lines gets them when it is imported.
- **Setting.** Profile → Thread view → Tool calls: **Hidden** (only messages and step
  results; a small "23 tool calls" note stays clickable), **Condensed** (default),
  **Detailed** (every block and line open). There are no server-side user preferences
  yet, so it is kept in local storage per browser, like the theme. The Thread header has a
  quick override for that Thread only, not kept.
- **Not covered:** built-in tool steps already show as one block each (P-1); their own
  line is a follow-up. The live progress card keeps its short list of running calls.

## WA-5 · The project menu and the project's settings page

Status: decided by Johannes on 26 Oct (F1, F10), built against this section. Johannes:
"yes i take the recommendation on that the one like linear or vercel"; "Yes settings are
useful to have at its own page - so yes industry standard handeling where possible for
components that should be standard"
([his words](../sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10),
[F1](../decisions-frontend.md#f1--where-manage-projects-lives)).

```
┌ DMW  [RG_test ▾] ···· sections ···· [?] [Profile] ┐
         ├ RG_test                     (current)
         │   Einstellungen
         ├ Valdoria letters        ⚙  (on hover or focus)
         ├ Test corpus             ⚙
         ├ Alle Projekte…
         └ Neues Projekt…
```

- **One menu, no icon beside it.** The project switch in the top bar is a menu button
  showing the chosen project's name. The grid icon beside it is gone. The menu holds, in
  this order: the current project's name with **Settings** under it; the other projects,
  each with a gear that opens that project's settings (shown on hover or focus); then
  **All projects…** and **New project…** (the latter only where the session permits
  `create_project`). There are no flyout submenus. Without a chosen project the button reads
  "Choose a project…" and the first group is left out.
- **Accessible as a menu button** (WAI-ARIA APG "Menu Button"). Enter, Space and the arrow
  keys open it; Up and Down, Home and End move; Escape closes it and returns focus to the
  button; Tab or a click outside closes it. Each gear is its own menu item named "Settings
  of <project>", so keyboard and screen-reader users reach it in order. The menu is the
  shared `MenuButton` (`frontend/src/ui/overlays/`), which the Thread page's action menu
  also uses.
- **Opening another project's settings switches to that project** (batch-5 demo, 27 Oct;
  as Slack and Linear do), so the menu names the project whose settings show. The settings
  page names its project in its heading too.
- **All projects** (`/projects`) lists the projects one can see, with a link to each one's
  settings, and **New project…**. It no longer shows members, invitations or history.
  The DMW core is greyed out and marked **Protected basis**; only administrators choose it,
  here or in the project menu (F62). Every other project shows **Inherits the DMW basis**
  (F63); its pinned version, swapping it and adding another basis come with F73.
- **New project…** opens a dialog (name only). Once created, the project becomes the
  chosen one and the app opens its **Documents** (proposal: his words lean that way, F1's
  "not decided yet").
- **Project settings** (`/projects/<project id>/settings`) hold what belongs to one project:
  - *Members and roles*: one table, a row per member with their role and what they curate.
    Who may manage members changes a role in place and removes a member (with a
    confirmation). For the last project administrator, **Remove** and the other roles are
    greyed out, with the hint "Make someone else project administrator first"; the server
    refuses it too (F12). Below, one field adds people (F15): typing a name or a whole
    email suggests accounts of the installation, with a masked email to tell namesakes
    apart; choosing one adds it with the chosen role. When no account matches, the same
    field invites the typed email, and the invitation link shows once.
  - *Curators*: per member, the kinds they curate, readable ("every item of 14 kinds",
    or the kinds by name), with adding and removing a kind-wide assignment for those who
    may manage curators.
  - *Rules*: the role new members join with, who may merge their own change per kind of
    change and role (ADR-0028), and personal skills in shared Threads, with who changed
    each last, when and why ([accounts.md ST-1](accounts.md#st-1--settings-are-records-with-a-reason)).
    "Edit…" turns them editable; saving needs a reason. Publishing to ResearchSpace (K-13)
    sits here; write-back (F8) is listed, greyed out, until F6.
  - *What the installation sets*: who may create projects, how many, and whether a creator
    curates, read-only.
  - *Permission history*, for those who may manage members (see ST-3 for how it reads).
  Readers and contributors see members, roles, curators, rules and defaults read-only.
- **Inviting someone to DMW** is an installation job: Administration → Accounts (WA-8). The
  project settings keep inviting someone into the project.

## WA-6 · Help: the "?" menu and help at a field

Status: decided by Johannes on 26 Oct (F7), built against this section
([F7](../decisions-frontend.md#f7--help-inside-the-app),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)).

- **The account menu** (F14, option A, decided 27 Oct; `.local/ux-review/profile-menu/report.md`
  PM-3, PM-6, PM-8). The top bar ends with the person's avatar, a menu button (`MenuButton`)
  that opens and closes on click or tap, never on hover; Escape and a click outside close
  it. It shows whose account it is (avatar, name, email), then the person's own pages as the
  profile tabs name them, from one list (`features/profile/profilePages.ts`, F79): **Account**,
  **Personal preferences** (`/profile/preferences`), **Connect this PC**, **My memories**; then
  **Administration** for administrators, and **Sign out**. Language and theme left the top
  bar for Personal preferences; a lost connection stays on the bar. The avatar is the
  person's initials (`ui/avatars/`) until the generated and uploaded avatars are decided.
- A **?** button in the top bar, left of the avatar, opens a short menu (the same
  `MenuButton`): **Help on this page**, **Guide** (the help's start), **Glossary**. Each
  opens the help center as Personal preferences say (below).
- **Report a problem…** (F13, 27 Oct) ends the menu and opens the one report dialog
  (`frontend/src/features/issueReports/`); the profile page no longer has its own. An error
  box offers the same dialog for a fault of DMW's own only: an exception in the web app, an
  answer it cannot read, or a server error (status 500 or more), the errors the web app logs
  (PRV-182, `isFaultOfDmw`). It fills in the request's reference where the server gave one, as
  Sentry's and GitHub's error pages do. Outside the working app (sign-in, setup) the box
  asks the user to quote the reference. A refusal or a value to correct shows no reference.
- **Help on this page** opens the article for the current page. Each route names its
  article in its `handle` (`frontend/src/app/appRoutes.tsx`), so there is one route table;
  `frontend/src/features/help/helpArticles.ts` maps each article to a help page and,
  optionally, a section. Every article is written; a test checks that each points to a page
  and section that exist in every language.
- **Help at a field.** A form can link its own article next to the field that needs it,
  with the shared `FieldHelpLink` (`frontend/src/ui/forms/`), a small "?" link with a
  question as its text ("What must the folder look like?"). It opens the article the same way.

### The help center (Johannes, 27 Oct)

[His words](../sources/johannes-intent-2026-10-26.md#the-help-center-27-oct-afternoon) (recorded on v2 after this branch began) asked for an industry-standard
design, the app's theming, theme and language kept in step with the app, the account menu in
the help, "?" again to go back, and a user setting, on by default, for opening help in a new tab.

- **Part of the app.** The help is the route `/help/<page>#<section>`
  (`frontend/src/features/help/`), loaded only when opened and reachable without signing in,
  so the landing page links it too. It shares the app's tokens, four themes, fonts, language
  and session; there is no second stylesheet world. A separately built docs site (Starlight,
  VitePress, Docusaurus) was the alternative; it would have needed the four themes, the
  language, the session and the account menu again, behind a second build. The old static
  guide (`public/guide/`) is gone; its addresses redirect to the matching help page.
- **Layout,** as Starlight, VitePress, Docusaurus, GitHub Docs and Stripe Docs share it: the
  app's top bar with search, **?** and the account menu (before sign-in, the language and
  theme choices instead); the topics on the left, grouped (Get started, Documents, Working
  in DMW, Data model, Settings and administration, Reference); the page in a readable
  column with breadcrumbs and previous and next; "On this page" on the right, marking the
  section being read. Below 1024 px the topics fold into a button; below 1280 px "On this
  page" hides.
- **Content.** One Markdown file per page and language
  (`features/help/content/<language>/<page>.md`), German in "Sie". Every `##` and `###`
  heading names its section id as `{#id}` (Docusaurus's syntax), the same in each language,
  so a link to a section survives a language change. Callouts are GitHub's alerts with a
  title, `> [!NOTE/Title]`, `[!TIP/…]`, `[!WARNING/…]` (`remark-github-blockquote-alert`).
  The text renders through the app's `MarkdownRenderer`; links to other help pages stay in
  the help, other links open their own tab. Screenshots were dropped: the old cut-outs showed
  an earlier top bar and English only.
- **Search** within the help, in the reader's language: MiniSearch over each page's lead and
  sections, by words, their beginnings and small typos, as VitePress's local search. **/**
  jumps to it; the arrows and Enter choose a result.
- **Theme and language stay in step.** The theme's owner (`theme/ThemeProvider.tsx`) and the
  language's owner (`i18n/index.ts`) each follow a change of their stored value from
  another tab, so help beside the app, and any second tab of the app, changes with it. The
  page declares its language (`<html lang>`).
- **Opening and closing** (`features/help/opening/helpOpening.ts`). Personal preferences ›
  Help › **Open help in a new tab**, on by default, is kept with the account
  (`open_help_in_new_tab`, [accounts.md](accounts.md) "each user's view settings"); before
  sign-in the default holds. On: help opens in one named tab, `dmw-help`, so a second "?"
  reuses it. Off: help takes the place of the page and remembers it. In the help, **?** is
  shown pressed and leaves help: a help tab the app opened closes and the app's tab gets
  focus; otherwise, and where the browser refuses to close the tab, help goes back to the
  page it was opened from, or to the app's start when it was opened by its address.
- **The account menu** in the help is the app's own (`shell/AccountMenu.tsx`), unchanged:
  its Personal preferences change the theme and language for the app and the help alike.

## WA-7 · The Documents section

Status: decided by Johannes on 26 Oct (F3)
([F3](../decisions-frontend.md#f3--the-name-of-the-quellen-section),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)).

- The section with the corpus's documents is called **Documents** / **Dokumente** in the
  navigation, headings and texts. Its routes are `/documents`, `/documents/import` and
  `/documents/<document reference>`. The old `/sources…` addresses redirect there, keeping
  the rest of the path, the query and the fragment, so saved links keep working.
- "Source" keeps its other meanings where they are meant: a hosted Git repository in the
  import dialog's Cloud choice (WA-9), a source segment, a source version. Internal code
  names (`features/sources/`, `sources.*` text keys) stay; they are not shown.

## WA-8 · Administration

Status: decided by Johannes on 26 Oct (F10's split)
([F10](../decisions-frontend.md#f10--permissions-on-screen)).

- Administrators reach **Administration** from the account menu (`/administration/…`), as GitHub's
  and GitLab's admin areas. It holds what the installation sets: **Accounts** (inviting
  someone to DMW, registrations waiting for approval), **Server keys** (ADR-0023) and
  **Installation** (who may create projects and how many, whether a creator curates, and
  the rules new projects start with, with the list of changes and their reasons;
  [accounts.md ST-1](accounts.md#st-1--settings-are-records-with-a-reason)). The
  ResearchSpace connection (K-13) joins it as its own page.
- The profile keeps what is the user's own: the account, connectors and personal memories,
  and one line pointing to where tool approval and the connector's permission profile are
  set, on the user's PC.
- Settings that change only with a reason use one form (`ui/forms/ReasonedChangeForm`):
  read-only until "Edit…", then the fields, a required reason, Save or Cancel. The project's
  rules and the installation's defaults for new projects share one set of fields
  (`ProjectRulesFields`).
- Every text area is `ui/forms/TextArea` (IM-RULES, "A field fits what is typed into it",
  19 Nov): it opens at its rows and grows with its text up to most of the window, then
  scrolls. CSS `field-sizing` sizes it where the browser has it; elsewhere (Firefox, Safari
  before 26.2) TextArea sets its height when the text or the field's width changes (a
  narrower pane, a field shown from a closed disclosure); it starts no taller than its cap. `singleLine` makes it one logical line, for what an input field held before
  (reasons, descriptions, the version change line): it wraps on screen, holds no line
  break, and Enter presses the form's default button. A recorded change's reason is
  `ui/forms/ReasonField`. A step input's control comes from its types
  (`stepPlans/valueControl.ts`): a string starts on one line, grows and keeps line breaks;
  its card takes the full row when the value it opens with is empty, long or has a line
  break, and stays compact for a short code, whatever is typed later; a type with no view is one logical line; numbers stay
  number fields. The `text-area` check in `shared-components.json` keeps raw text areas
  out.

## WA-9 · One Importieren button on Dokumente (F4)

*Its dialog is superseded by [WA-12](#wa-12--import-runs-as-a-prepared-thread) (accepted
2026-10-27, F34): import runs as a prepared Thread.*

Decided by Johannes on 26 Oct 2026 ([F4](../decisions-frontend.md#f4--the-setup-card-on-quellen-import-local-or-cloud-workspace-elsewhere),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)).
The server side is [content.md D-18](content.md#d-18--one-way-in-for-documents-the-workspace-with-the-project-files-per-run-f4).

- **One button.** **Importieren** sits above the document list, for whoever may propose
  changes. It opens one dialog with two choices, **Lokal** and **Cloud**, as Label Studio
  and Vercel do. The card "Quellen und Arbeitsbereich einrichten" with its three forms, and
  the import page, are gone; `/documents/import` (WA-7) opens Dokumente with the dialog open.
- **Lokal.** One drop zone takes a file or a folder (click, or drop; a second button picks
  a folder), as v1's import dialog did (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyImportDialog.tsx`).
  What was chosen shows as one line with its file count and a remove button. A `.jsonl`
  file is imported directly (the import of content.md D-7, with the corpus, a new corpus's
  name and segmentation, and the mode); anything else goes to the corpus's upload source
  and is converted in a Thread by the update Workflow. A help link at the field, "Wie muss
  der Ordner aussehen?", opens the guide's article on the folder layout.
- **Cloud.** One form: the repository's URL, the target corpus, and **automatisch** or
  **auf Anfrage**. Under **Erweitert**: the branch (`main`), how often DMW looks for new
  commits (daily; an automatic connection that is only fetched when asked would fetch once
  and then never again) and the update Workflow (the first that reads a source version). One action creates the source, its mirror and the
  connection together, then fetches once.
- **What stays on the page:** the connected sources with their state and **Jetzt
  aktualisieren**, now also on an up-to-date row: it fetches a followed repository first
  (content.md D-18). No workspace, no mounts.
- **After an import** the dialog says what happened: the new corpus version for a JSON Lines
  file; for an upload or a first fetch, the commit that arrived and that its update Thread
  appears in the list of connected sources, which links to it.
- **Field help** is WA-6's: `HelpArticleLink` names the `localImport` article, the help's
  `import#folder`, and shows it with the shared `FieldHelpLink`.

## Accepted (F34): one workspace owner, WA-10 to WA-13

Status: accepted by Johannes, 2026-10-27, morning ("Yes and the redundant navigations are removed so we can use that top navigation and the new/edit workflows"); proposed 2026-10-27, night. Johannes accepted the contract in his words (F34): "Yes we
have that common fucntionality, its easier to maintain and overall more robust"; and "nothing
starts in a modal it all starts in the thread view"
([his words](../sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40),
[and](../sources/johannes-intent-2026-10-27-frontend.md#no-work-starts-in-a-modal-f31-f34)).
This text awaits his read. It is built provisionally (plan: `docs/plans/frontend-f19-f40.md`).
It replaces WA-1's last bullet, WA-2 and WA-9's dialog. It also replaces
[threads.md](threads.md#as-built-segment-subjects-2026-10-20)'s segment start action, and the
authoring entry points of [AU-2 and AU-7](../mvp2/authoring-ui.md#au-2--the-agent-path-and-its-entry-points).
Evidence: the split-brain audit, SB-01 to SB-22 (`.local/ux-review/split-brain/report.md`).

### WA-10 · The workspace owner places every page

- **One owner.** `frontend/src/shell/workspace/` owns the pane routes, the active pane, the
  divider, pane histories and the persisted layout. Features import only its public module:
  - `useWorkspace()` gives `open(route, { placement: "active" | "beside" })`, `split.open(route)`,
    `split.close()`, `split.swap()` and `activePane`;
  - `usePaneQuery()` lets a page change its own query. The owner merges it with the layout in one
    step, which replaces WA-2's drop-and-restore of `split`.

  A route is an app path built by `appPaths`, so it carries exact versions, segment references
  and entry anchors. The address codec, the frame bridge and the width rules stay private.
- **One top bar, full width, fixed.** Sidebars start under it; in split view each pane has its
  own sidebar. The section bar follows F22: both open sections are filled. The active pane's
  section has an outline and a brighter fill, and a small "L" or "R" sits in the corner of each
  filled section. When both panes show the same section, its button shows both letters. A click
  on a section replaces the pane last worked in; a click or keyboard focus in a pane makes it
  active. A divider in the bar's own colours bounds each section, and the sections sit with
  the split controls in the middle of the bar (F65). The avatar is round, with no square
  behind it (F66).
- **Sections:** Documents, Threads, Workflows, Data model (F19). `/ontology…` redirects to
  `/data-model…`, keeping the rest of the path, the query and the fragment, as WA-7 did.
  Internal names stay `ontology`. Reviews, Memories and Data leave the bar once their jobs have
  moved: reviews and memories into Threads (ADR-0031), the data into the Data model page (F11).
- **The Data model page** has one navigation level, as v1's (F77): its header names the page
  and the model version once, by release number (its date before it has one, never a commit
  message), and opens **Checks** of that version, **Instances** and **Releases** beside
  **Release…**; a page it opens shows "Data model › …" with the way back. Below, the term kinds
  are the one row, each with a one-line hint, and the tree fills the page beside the chosen
  term's details, in v1's resizable split, without a root row. A version without an ontology
  module says so. The regests keep their address until the regest viewer moves to Documents
  (F64, F75); the modules are where a later package groups the DMW basis, pinned ontologies and
  the project's own.
- **As built (dmw-project-module, 28 Oct; design pass section 9, D-08, H-09).** The header's
  links went. After the version comes one chip, the version's checks, with the hint "Reasoning,
  consistency, shapes and competency questions, run on this version". In every project it says
  "Checks: all pass", or whose checks fail or could not run: "Data model checks: 2 fail",
  "Process checks: 1 fails", or both, the data model's first and the process graph's counted
  apart. Within one kind a failure comes before a check that could not run, as in the server's
  aggregate (`overall_status`); the panel lists both. The data model's own status gives the tone, so a process failure alone is a warning
  (27 Dec, PRV-193). The chip opens a panel beside the terms with the shared `CheckResultList`,
  the data model's checks, then the process graph's, each under its heading. A term a failing check names
  as its focus carries a warning sign in its tree. At the right, **Releases** opens the
  project's releases as a list (count, newest first), and **Release…** shows only with the
  release permission (F17). The Checks page and the Releases page went; their addresses open
  the Data model. Instances keeps its page until documents-and-lenses removes it (H-21). The
  page reads the pinned closure's whole view (`ClosureView.WHOLE`): the module list shows the
  project's own modules first, where "All" means them, then each pinned library's as a group,
  the one holding the version's DMW process ontology (the closure's core, as the server marks
  it) named **DMW basis**, read-only: an edit goes into one of the project's own modules,
  statement by statement, so what only an inherited module holds offers none.
  Beside the modules stand the reference vocabularies the project binds at that version
  (checks.md TA-1), each with its number of terms and a link to its artifact's page, which holds
  its whole Turtle; one that cannot be read says so and why. The page searches no vocabulary's
  terms: finding one means find in text on the artifact's page.
  A term picked in the search opens in the inherited module that declares it. A project
  without a module of its own says so and still lists what it inherits.
- **Address.** The main pane is the address. The second pane is `split`, as in WA-2, written
  only by the owner. Old `?beside=` links are translated once, in `shell/workspace/legacyLinks.ts`,
  into a pair of routes, keeping the pinned version, segment and entry anchor.
- **The frame may stay.** The second pane can remain a same-origin frame, for WA-2's reasons
  (one router per page, window-wide keys, overlays). It renders no top bar of its own. It reports
  its route and focus to the outer owner and receives commands through the bridge; project,
  language and theme come through the bridge too, not through storage events.
- **No private splits.** A feature never renders another app route beside its own, and never
  writes layout state. `ResizableSplitPane` is for named local inspectors, such as the ontology's
  term tree and detail. The document's beside pane (SB-01), the Thread's Document and Ontology
  buttons with their pane (SB-02), and "Open ontology beside" (F26) go.
- **Opening beside** replaces the other pane, or opens one. When the split is closed, an action
  that opens beside asks once: "Open in split view?" with two buttons named for what they do,
  "Open beside" and "Open here"; ×, Escape and a click outside cancel the action (F42, which
  supersedes F31's "× opens here"). Only an unsaved draft in the replaced pane asks again,
  through the existing draft guard.
- **Scrolling** (F45). Each pane's page and sidebar scroll on their own; the window never
  scrolls, and nothing can be scrolled out of view. The shell owns this, not each page: the
  shell's containers clip, and while the workspace shows, the body clips every overlay placed
  in it, so nothing makes the document taller than the window.
- **Narrow screens.** Below 1024 px one pane shows, with a toggle between the two that keeps
  both positions.
- **Preferences.** Profile › Preferences holds the sidebar layout, language and theme (F34, F14
  option A). The sidebar layout choice is "a sidebar in each pane" (default) or "only the active
  pane's sidebar". This is an interpretation, listed in the plan.

**As built (P1, 28 Oct, built provisionally, awaiting acceptance).**
- `frontend/src/shell/workspace/` holds the owner; `index.ts` is its public module. `useWorkspace()`
  also gives `pane`, the pane the caller renders in. The split is an explicit state machine
  (`splitState.ts`): the owner's state leads, and the address follows. A link inside the main pane
  names only that pane's path, and the owner adds `split` back. Only closing closes the split:
  the owner's closing navigation carries the close, so a draft guard that stops it leaves the
  split as it was. The top bar's split button keeps the active pane and closes the other (F53);
  a page's own "close this pane" in the second pane keeps the main pane.
- The split question follows F42: "Open beside" opens the split, "Open here" opens the route in
  the single view, and ×, Escape or a click outside cancels. "Only an unsaved draft in the replaced pane asks again" is our
  addition, not his words. The draft guard no longer asks when only the other pane changes.
- The second pane is still the frame. It renders a sidebar and the page, without a top bar.
  Replacing it sends the frame where to go, so its own history and draft guard work.
- The sidebar layout is kept in the browser, like language and theme. The account's settings on
  the server don't hold it yet.
- On narrow screens, an L/R toggle in the top bar chooses the pane; the other stays loaded.
- With a segment in focus, the document header's start action reads "… with this segment"
  and starts on it. The segment card offers "Whole document" (F27).
- Data left the bar once the Data model's Instances page held its content (P8, F11); `/data…`
  redirects there. Reviews and Memories stay in the bar until P3 moves them into Threads.
- `/ontology…` redirects to `/data-model…` (I-10). The server's dataset IRIs still point to
  `/ontology/releases/…` and reach the page through that redirect.
- WA-13's `beside-state` matches `beside` as a query key, a URL parameter, or a storage key or
  scope, as defined above. The `placement: "beside"` value is not a finding.

**As built (F90, 28 Oct): work tabs in groups replace the two panes.** Johannes approved Design
B and its defaults on 28 Oct ([his words](../sources/johannes-intent-2026-10-26.md), "I think
your design is already that so just get it done yes"; the proposal:
`.local/ux-review/f90-tabs-docking/proposal.md`). Built provisionally, awaiting acceptance; it
supersedes this section's bullets on the split, the frame, the L/R marks (F22), "Open in split
view?" (F42), the narrow toggle and the sidebar-layout preference (I-6). The owner stays
`frontend/src/shell/workspace/`, and features still import only its `index.ts`.
- **Tabs and groups.** Every page is a tab; tabs sit in groups, side by side or stacked, in any
  split. One pinned component draws them: FlexLayout (`flexlayout-react` 0.11.1, MIT, no
  dependencies), themed with DMW's tokens (`theme/base/workspace-tabs.css`). Its model is the one
  owner of the groups, their order and selection; DMW keeps in each tab only its route, when it
  opened and the page's title. `shell/workspace/tabs/tabLayout.ts` and `TabLayoutView.tsx` are
  the only code that knows the library. Tabs drag between groups and to a group's edges; a tab
  keeps its page, and its unsaved draft, when it moves.
- **A router per tab.** While the workspace shows, the window has no router; each mounted tab
  has a memory router over the tab routes (`TAB_ROUTES`), so pages keep `useParams`, `Link` and
  `useNavigate`. The window's own pages (signing in, setup, help) keep the window's router.
- **`useWorkspace()`** gives `tab`, `isActive`, `open(route, { placement })` with `active`
  (this tab, as a link), `newTab` (a tab in this group) or `beside` (the neighbouring group,
  created to the right if none; a tab there already on the route is focused; the caller's tab
  stays the one worked in), `close()`, and `setTitle()` through `useTabTitle(title)`.
  `usePaneQuery()` and `usePaneRedirect()` keep their names and act on the calling tab.
- **Address and Back (F87).** The address is the active tab's route; a copied link points to one
  page. Every navigation in a tab and every change of tab is one entry in the window's history,
  so Back and Forward return to exactly the previous place, in its tab; a closed tab opens again.
  A link opened from outside opens as a tab in the restored layout, or focuses the tab already
  on it. A detour page's own Back and Escape take the same one step as the browser's Back
  (`Workspace.back`), so a nested detour (Connectors, then pairing) returns to Connectors by all
  three (TR-A1-03); with nothing of DMW before it, a detour goes to its `returnTo`. Old `?split=` and `?beside=` links open their second page beside, once
  (`legacyLinks.ts`).
- **Links (Q2).** A plain click stays in its tab. Ctrl+click or a middle click opens a new tab,
  Alt+click opens beside; the same in the top bar and the sidebar.
- **Top bar and sidebar.** The section bar fills a section with an open tab, the active tab's
  brighter. A click on a section focuses the newest tab of that section, or opens one; Ctrl+click
  always opens a new one (Q3). The top bar's menus act on the active tab. The sidebar belongs to
  the tab: each tab's frame draws its section's sidebar at the left of its pane, so two groups
  side by side show two sidebars, and its links act on its own tab. Each tab keeps its sidebar
  open or closed in its saved place. A batch's page has the Runs sidebar, though its tab belongs to
  no section. This replaces Q4's one sidebar for the window (Johannes,
  29 Oct: "the sidebar alwys belongs to the tab view and we can have two side bars open one for
  each subarea").
- **Closing.** A tab's ×, Ctrl+Delete on a focused tab, or its menu (right click or Shift+F10:
  Move to the side, Close, Close others). Each close asks that tab's draft guard; a kept draft
  stops the rest. Esc closes no tab. Closing the tab worked in shows the one worked in before it,
  in whichever group that is (#263); the order is the window's own, so a reload starts it anew.
  Personal preferences › **After closing a tab** can choose the neighbouring tab instead, the
  library's own choice; it is kept with the account (`closing_returns_to_last_tab`).
  Closing the last tab opens the Threads inbox. Signing out asks every tab's draft guard in turn.
- **Window-wide keys** answer only in the active tab (`isActive`): the review's keys, a
  candidate's number keys, F87's Escape.
- **Saved per person.** The layout is kept per account in this browser and restored on start;
  one that can't be read starts fresh and never blocks the app.
- **Narrow screens.** Below 1024 px the active group fills the width; the top bar lists every
  open tab, each with its ×. Wider screens always show every group, so a tab can always be
  dragged to an edge: the library's own maximize is off, since a double-click on a tab hid the
  other groups and no drag could split (29 Oct).
- **One app.** All tabs share one live socket and one set of caches. Measured with fictional
  fixtures (headless Chromium, JS heap after collection): one page 5.7 MB and the old split view
  7.4 MB, against one tab 6.4 MB, two groups 6.7 MB and eight tabs 9.7 MB.

### WA-11 · Starting work: the Thread view in preparation

- **One entry.** `threads.prepare(intent)` in `features/threads/prepare/`. Its intent is one of
  `run`, `author`, `edit`, `import`, `batch`, `fork` and `memory`. It carries the project, exact
  versions, subject or entries, a draft or prepared message, and where to return. Features
  supply context; they don't choose Workflows, store first messages or create Threads.
- **It opens the Thread view beside the context** through WA-10. Opening it calls no LLM and
  creates nothing on the server. Start, and only Start, calls the idempotent commands
  (`startThread`, `forkThread`, the batch start), and only this module calls them.
- **What the view shows.** The header; the context (the document, or the focused segment, F27);
  the current step as setup:
  - the Workflows that can start from this context, from the server's `prepare` (ADR-0032 D7);
  - fresh, continue or branch from an earlier run (F30);
  - the inputs, generated from the declarations, each showing where its value comes from;
  - one document search field for a document set, using the one search (F31); one document can
    be narrowed there to one of the units its corpus declares, such as a vita's regest, read
    with its head (#258).

  The title is generated, and the Thread can be renamed afterwards.
- **It replaces** the start dialog (SB-08), "Ask the agent" and "New … with the agent" (SB-10,
  SB-11), "Write with the agent" (SB-12), the second Thread creator (SB-13), the segment's own
  start button (SB-09: the header's start action binds the focused segment), Open, Edit and Ask
  as three surfaces (SB-16, ADR-0031 D2), the fork dialog (SB-22), Keep as memory (SB-18) and
  Import (WA-12) and "Run on many documents" (SB-21): a batch is a switch in the Run's preparation.
- **Modals that stay** are short decisions: confirming a destructive action, an unsaved draft,
  attaching a connector, handing off, WA-10's split question, and New project (name only,
  WA-5). Full-size readers of a text (`SourceView`, `SourceDiff`) start no work.
- **Report a problem** (F13) is no modal. It opens beside the page it is about, through WA-10,
  at `/report-a-problem`, with an error's reference in `?reference=`, so the error stays in view.
  No section bar or navigation lists it; the **?** menu and an error's reference link open it.
  This is DMW Grilling's interpretation of his words ("get rid of as many popups as possible"),
  recorded under F13 for his review.

### WA-12 · Import runs as a prepared Thread

Replaces WA-9's dialog. WA-9's other points stay: one Importieren button, Local or Cloud, and the
connected sources with **Jetzt aktualisieren**.

- **Importieren** opens `threads.prepare({ kind: "import" })`. The view names the concrete import
  Workflow and its tool, with a button that opens the tool (F16). Local or Cloud is the import's
  first input. Batch 4's form fields (drop zone, URL, target corpus, update policy, Advanced)
  become that step's input view, until ADR-0032 generates them.
- **Start** uploads or connects through module B's operations, as batch 4 does. Then the view
  turns into the server-created update Thread (threads.md, "As built: source updates"). It never
  creates a second Thread for the same update request. A JSON Lines file still imports
  directly; its new corpus version shows as the step's result until an explicit import Workflow
  represents it.
- `/documents/import` opens Documents with the import preparation beside it. The help link at
  the field stays (WA-6).

### WA-13 · The workspace check

It extends the existing one-owner check (`scripts/check_one_owner.py`, `just check-one-owner`)
instead of adding a second checker. Today's sites go in `scripts/one_owner_baseline.toml`, each
with a reason. A listed file may not gain sites, and the list only shrinks
(`rule:ratchet-baselines`). Each error names the replacement API.

| Rule | A site is | Owners (allowed) | Fix named in the error |
|---|---|---|---|
| `pane-layout` | an import of `ResizableSplitPane` under `frontend/src/` | `ui/layout/`; named local inspectors: `features/ontology/viewer/OntologyViewer.tsx` | "Open the route beside with `workspace.open(route, { placement: "beside" })` (WA-10, F90). A local inspector needs an owner entry with its reason." |
| `beside-state` | `beside` as a query key, a URL parameter (`?beside=`, `&beside=`), or a storage key or scope, an import from a folder named `beside/`, or any file in one; not another option's value, such as WA-10's `placement: "beside"` | `shell/workspace/legacyLinks.ts` | "Layout belongs to the workspace owner (WA-10); old links are translated in legacyLinks.ts." |
| `split-address` | the string `split` used as a query key | `shell/workspace/` | "Use `usePaneQuery()`; only the workspace owner writes `split`." |
| `work-start-modal` | an import of `ModalShell` | `ui/overlays/`, `shell/workspace/`; short decisions and readers: `UnsavedDraftGuard`, `AttachConnectorDialog`, `HandOffDialog`, `NewProjectDialog`, `ui/content/source/SourceView`, `SourceDiff` | "Work starts in the Thread view: `threads.prepare(intent)` (WA-11). A short decision needs an owner entry with its reason." |
| `thread-start` | a call of `startThread(`, `forkThread(` or the batch start | `features/threads/prepare/` | "Start work through `threads.prepare(intent)` (WA-11)." |
| `view-lookup` | in `frontend/src/features/`: `document.getElementById(`, `document.querySelector(` or `querySelectorAll(`, or a `getSelection(` call. Work tabs show several views in one document (ADR-0039), so a lookup across it can find another view's element or selection | none in `features/`; the selection's owner is `shared/selection/` (`selectedRangeIn`, `clearSelection`) | "Find it in the view's own element (a ref, then `element.querySelector`), and read the selection with `selectedRangeIn` from `shared/selection` (WA-10, ADR-0039): another tab may show the same view." |

**Baseline.** Today's sites are in `scripts/one_owner_baseline.toml`, one row per file and rule, each
with its count, its reason and the package that removes it. That file is the only list: this
section doesn't copy it. P0 counted the rows at `efc2c245`; each package deletes its own rows when it
removes the sites, and the check fails on a row that is clean.

**Behaviour checks,** at their owners:
- opening beside from either pane replaces the other pane, and no third route appears;
- Back, reload, swap and a page's own query edits keep the pair of routes;
- old document and Thread links keep their pinned context;
- the one bar follows focus in either pane;
- every start path opens the preparation view and submits once;
- a focused segment stays the subject;
- an import opens the existing update Thread.

## WA-14 · The Run log follows its end only while you are at the end

Status: built on 13 Nov to Johannes's reference, 12 Nov 13:56-14:08: "so what i meant by not scrolled to the end:
same behaviour as t3 code!" (HisQu/datamodel-workflow#204). The reference is T3 Code's chat (pingdotgg/t3code
9b5d9979, `apps/web/src/components/`); each behaviour below names its place there. Owner: the log
(`frontend/src/features/threads/entries/EntryLog.tsx`, its state in `logFollow.ts`). Its browser check is
`just check-run-follow`, which every full gate runs in its visible-ids lane; the hand check is step AR2a of the
[acceptance walk](../demo/acceptance-walk.md).

| # | T3 Code | The Run view |
|---|---|---|
| T1 | Following or released; released remembers whether still at the end (`chat/timelineViewport.ts:243-283`). | Same. |
| T2 | While following, new data and growing rows keep the end in view (`chat/MessagesTimeline.tsx:195-209, 1449-1458`). | Same: new entries and the running turn's output. The end is the scroll pane's, below the steps. |
| T3 | Only the reader's gesture releases, heard as it happens: wheel or key up, a scrollbar press, a touch away from the end, a jump (`chat/timelineViewport.ts:86-126, 215-241`). | Same for wheel and Up, PageUp, Home. A scrollbar drag, a touch, a jump or a key the page hears elsewhere release when their move up shows, at the latest before new output follows. |
| T4 | Growth never releases; a wheel inside a box that still scrolls doesn't count (`chat/timelineViewport.ts:215-220`, `chat/timelineScrollTarget.ts`). | Same. |
| T5 | The app's own scrolling isn't read as the reader's (`chat/timelineViewport.ts:186-194`). | Same: content that shrinks or the log's own scroll is not a move up. |
| T6 | Back within 40 px of the end after leaving it, "Scroll to end", or sending resumes (`chat/MessagesTimeline.logic.ts:325-337`). | Same 40 px and the jump button. Sending: as T9. |
| T7 | A nudge up that stays at the end stays released until it leaves and returns (`chat/timelineViewport.ts:270-277`). | Same. |
| T8 | While released nothing moves; "Scroll to end" shows, naming what waits (`chat/TimelineOverlays.tsx:22-55`). | Nothing moves. The existing "New entries ↓" shows once output arrives while away: different on purpose, #204 names it. |
| T9 | Your own new message re-arms and anchors near the top (`chat/useTimelineFollow.ts:525-531`). | Built 26 Nov (Bärbel's session: the question vanished and its answer could not be found): the log hears its viewer's own new message and follows again. While a person step waits, it holds the view (T12), until the viewer asks the agent something after the step asked; the question and the answer then stay in view just above the message box, with the step below (`logFollowPlace`). A step that asks anew holds the view again. The Run then also opens there, not at the step (T12). |
| T10 | Streamed output follows only while following (`chat/MessagesTimeline.tsx:1449-1458`). | Same. |
| T11 | An error shows in a banner pinned above the timeline; nothing scrolls (`chat/ChatBannerLane.tsx:14-17`). | Provisional (#209 4.2): a following reader is brought to a recorded problem's explanation, not scrolled past it; a reader elsewhere is not moved, and the button reads "What went wrong" and leads to it. |
| T12 | A thread opens at its end, or where it was left (`chat/useTimelineFollow.ts:181-192`). | Opens at its end, unless an address or a step waiting for you leads; no remembered spot. |

## WA-15 · What the window believes about each project

Status: as built. Owner: `frontend/src/projects/` (`ProjectProvider.tsx`, `projectBelief.ts`, `readOrder.ts`,
`reachQuestion.ts`); the question's pace is `shared/loading/pacedRead.ts`.

The server decides who can open a project. The window keeps the server's newest answer about each project, and every
tab, title, chooser and menu follows it. Two reads say it: the list of projects (listed: open; not listed: refused)
and a project's overview. A refusal stands from the moment it arrives, and only a read sent after that opens the project
again: of two reads on their way together, the server may have judged either last. If such a pair contradicts each
other, the window asks for its projects again (PRV-194).

After a refused answer to any other request, the window asks the server for its projects again:

- The HTTP client tells the window of every failed answer of the signed-in session, also of one its caller drops or
  joins with others (`api/http/refusedRequests.ts`). It decides nothing.
- The live connection tells the same way: every refused subscription, of a project or a Run, also one nobody follows
  any more, and the close code 4403, which names nothing (`features/threads/live/threadLiveClient.ts`).
- **A refusal is a reason to ask, never a verdict.** It doesn't name the project it is about, and a Run or a
  result in a project one can't open answers "not found", as one that doesn't exist does. Only the list's answer, or an overview's, changes what the window believes. So a
  proxy's passing refusal closes no project. The page that itself read it may still show the refusal in place of its
  content (`shared/loading/useLoad.ts`); every other page keeps its content and what is typed there.
- What asks: a refusal, unless it names another permission than View; "not found", unless it says that the project has
  no content yet; a 401 or 403 without the server's own body; a 4403. What doesn't: a value to correct, a server
  error, no answer, and an ended session, which signs out.
- **At most one question every 15 seconds**, 30 after one that failed, however many answers are refused. A question
  has 15 seconds; a hidden window waits until it is shown; focus and coming back online shorten the 30 to 15.
- Only a list sent after the last refusal answers the question. One the question itself sent and that fails leaves it
  open and changes nothing on screen.

The inboxes that name more than one project follow too: requests to grant (`features/access/requests/requestsWaiting.ts`)
and host offers (`features/threads/hosting/incomingHostOffers.ts`), on the Runs sidebar's cards and in the top bar's
count. What such a read says of a project leaves once an answer refuses the project. Only a read sent after that answer
arrived shows the project again, since the person may have been put into it after the list. The review inbox is one project's: while the
project is refused it is empty and not read.

This is no access control: the server checks every request. The window only stops showing what the server no longer
gives.

## As built: work in Threads, the web side (ADR-0031 D2, D4, D5; memories-threads, 2026-10-27)

Johannes accepted ADR-0031 and WA-10 to WA-13 on 27 Oct. The top bar keeps F19's four pages:
Documents, Threads, Workflows and Data model.

- **Reviews (D4).** A waiting `review_change_set` step's view is the change set's review
  (`features/reviews/page/ReviewWorkspace.tsx`, the former page, unchanged inside). Module B's
  decide and merge routes answer through that step (P3), so the decision is the step's answer.
  `/reviews/<id>`, where the inbox's rows lead too, hands an open change set with an owning step
  over to `/threads/<id>?step=<key>` where that Run asks the viewer about it. It stays there
  whole, with the decisions the server allows them, where the Run can't show it to them
  (`threads/page/reviewInRun.ts`): they may not read the Run, or it shows another step, asks about
  another change set or takes no answer from them. A decided one, or one made outside any Workflow, is shown at its
  address with no navigation entry. That second case is transitional: it goes once ensured
  review Threads cover the API, companion apps and imports. The Threads page is the inbox,
  CU-10's sections with "Waiting for you" first. The sidebar repeats "Waiting for you", and the
  inbox badge sits on Threads. The Reviews page, its sidebar and `/reviews` go.
  While any review waits in a Run an agent answers in, the review has the room (Daniel, 28 Nov,
  #255): the message box starts collapsed to its chevron. It comes back for that review when the
  reader scrolls to the Run's end by their own hand (the page's own scrolling never opens it),
  presses the chevron, or asks about something ("Ask a question", with the cursor in it), and
  while the chat holds something asked about. "Request a correction" opens it too; the cursor
  stays in the review's own talk, where the correction is written. A review that asks anew
  starts collapsed again. The person can also collapse it by the chevron at its top left, for
  more room for the Run (Johannes, 30 Nov 10:20). The choice is this browser's (local storage,
  `threads/preferences/composerChoice.ts`; without storage the box starts open) and holds in
  every Run until they open it by the chevron; a collapse closes the box in every Run of the
  window. Scrolling to the end leaves it collapsed; asking about something opens it while the
  chat holds it, a correction while the Run stays at that step. A Run no agent answers in has no chevron. One owner decides both causes:
  `threads/page/currentStep/reviewComposer.ts`.
- **Edits (D2).** Edit's "by hand" starts a Thread of the Workflow the library marks
  `purpose: edit_item`, and asks its first step with the item's `VersionRef`. The step's view
  is the item's form (`ItemEditForm`, shared with the item's edit page). `AddToChangeSet`
  answers the step with the change set it saved, through a small context
  (`processAuthoring/draft/changeSetStep.ts`). There is no other way: every project pins the
  DMW library, which ships the Workflow, so the bare form outside a Thread is gone (ADR-0037
  D6, E-1); where the pinned version lists none, "by hand" isn't offered and the view says
  why, with the agent chosen and the waiting DMW basis update linked (audit E3: a recovery,
  not a dead end).
  "By hand" is offered for the kinds with a hand editor: a Workflow in its graph editor, and
  the forms of steps, artifacts, label lists, capability overrides and tools. A tool is
  written as its stored file, header and code, in the shared code view; module B reads the
  text (`POST …/content/tool-files/read`) and a new tool starts from its starter file. Terms,
  prompts and skills don't have their step view yet.
- **New items (D3, F37).** "New …" offers the agent, "by hand" and the Workflows that make the
  kind. The agent is chosen first where its Workflow can propose the kind; where it can't, "by
  hand" is, and the view says why, with the waiting DMW basis update linked. By hand shows the
  item's form in the preparation (`NewItemForm`, shared with the `/workflows/new/…` pages; a
  Workflow's graph editor). Its save opens a change set and links the review; it makes no Run
  yet. A prompt has no form of its own. A form's draft brought to the agent stays with the
  agent, and "by hand" goes back to that form.
- **Library items (audit E3).** A change to an item the project doesn't hold, such as a DMW
  library item, becomes the project's own copy and the editor names the project: a step or
  Workflow by `derive`, which module B records and continues on the copy's version a later save
  names (`based_on`, D-17); another kind as a new item, whose later saves change that copy. The source and every other pin stay as they are. From DMW's own
  project, read-only, the same change moves to a project the person names, at the version
  that project pins.
- **Memories (D5).** "Keep as memory" prepares "Keep a memory" beside its Thread (WA-11, no
  modal). Start makes the memory's own Thread and asks its keep step with `passages` (JSON text,
  `features/memories/keep/passageInput.ts`, a seam until ADR-0032's open types) and `origin`.
  The keep form and the memory review (Confirm or Discard, also for approvers who are not the
  host) are step views. A passage that is not available is one plain line; Confirm then waits for it,
  while the wording, the comment and Discard stay. A Thread lists the memories kept from it, editable in place, each
  linked to its own Thread. The Memories page goes; "My memories" stays in the profile (WA-8).
  The person's own memory policy is in the profile; who may keep, edit and approve project
  memories, and the project-memory policy, are in the project's settings (built
  provisionally, awaiting acceptance).
- **Not yet:** the Threads list's filter by kind; the Workflow view's "memories its runs
  used" (no server data); a Thread's sub-inbox beyond its current step (a Workflow has one
  waiting step at a time).
