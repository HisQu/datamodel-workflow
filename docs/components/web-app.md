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
  (`useStoredOpen`). The left sidebar uses it (`dmw.sidebarOpen`), and so does every
  collapsible column of a page (`dmw.columns.<page>.<column>`). State is per page kind,
  not per record: closing the Reviews context column closes it on every review.
- One component draws a page column (`CollapsibleColumn`). Open, it shows the column with a
  collapse button in its corner. Closed, it leaves a narrow rail with an expand button and
  the column's name, so the column is never lost. Both buttons are real buttons with
  `aria-expanded` and `aria-controls`; their labels are in English and German.
- The Reviews page uses it for the outline (left) and the context (right). The keys `[`
  and `]` toggle them, beside the other review keys (CU-8). The focus pane takes the room.
- No other page has a side column today. The Thread page's "beside" pane (`?beside=`) is a
  resizable split of its own and stays as it is.

## WA-2 · Split view: a second page beside the first

```
┌ top bar: sections · project · [split view] [swap] ───────────────────────────────┐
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
The connector then refuses the turn with `tool_consent_required`; the step's block in the
Thread used to show only the generic "HTTP 403" text. Now it says:

- which tool and version (the tool item and its version, from the step's request);
- that the PC owner approves it once, on that PC: on the connector's approval page (**Approve on this PC**) or in a terminal;
- the commands, as in [Morning approvals](../demo/rg/README.md#morning-approvals):
  `just connector-approve-tool`, or `node connector/dist/cli/main.js tools approve --server
  <origin> --config <config>`, with each copied by one click;
- a **Retry step** button for whoever may run steps in a live Thread with no turn open.
  It requests the step again; it never approves anything. Approval stays on the PC.

## WA-4 · Tool calls, condensed per agent turn

Status: built provisionally, awaiting acceptance (2026-10-21).

Johannes: tool calls and the data passed through should be condensed and accessible in the
Thread view, "similar to how T3 Code does it … more condensed options, maybe a setting for
the user if they don't want to see any tool calls, like the usual". A modelling turn used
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
- **Opening another project's settings does not switch the project.** The settings page
  names its project in its heading.
- **All projects** (`/projects`) lists the projects one can see, with a link to each one's
  settings, and **New project…**. It no longer shows members, invitations or history.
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
  it. It shows whose account it is (avatar, name, email), then **Profile and account**,
  **Personal preferences** (the profile page's section, `#preferences`), **Connectors**,
  **Administration** for administrators, and **Sign out**. Language and theme left the top
  bar for Personal preferences; a lost connection stays on the bar. The avatar is the
  person's initials (`ui/avatars/`) until the generated and uploaded avatars are decided.
- A **?** button in the top bar, left of the avatar, opens a short menu (the same
  `MenuButton`): **Help on this page**, **Guide**, **Glossary**. Each opens the guide in its
  own window, as the guide link did, so it can be read beside the page.
- **Report a problem…** (F13, 27 Oct) ends the menu and opens the one report dialog
  (`frontend/src/features/issueReports/`); the profile page no longer has its own. An error
  box's request reference is a link to the same dialog, with the reference filled in, as
  Sentry's and GitHub's error pages do. Outside the working app (sign-in, setup) the box
  still asks the user to quote the reference.
- **Help on this page** opens the article for the current page. Each route names its
  article in its `handle` (`frontend/src/app/appRoutes.tsx`), so there is one route table;
  `frontend/src/features/help/helpArticles.ts` says where each article is. An article is
  either written (a page and anchor in `frontend/public/guide/`) or missing.
  A missing one opens `guide/missing.html`, which names the missing article and points to
  the guide and the glossary. Nothing links to a page that does not exist.
- **Help at a field.** A form can link its own article next to the field that needs it,
  with the shared `FieldHelpLink` (`frontend/src/ui/forms/`), a small "?" link with a
  question as its text ("What must the file look like?"). It opens the article the same way.
- The wiki itself (one general set of articles on how DMW works) is a separate package; the
  table names each article it still needs.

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

## WA-9 · One Importieren button on Dokumente (F4)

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
- **Field help** is WA-6's: `HelpArticleLink` names the `localImport` article, written in
  the guide's `import.html#folder-layout`, and shows it with the shared `FieldHelpLink`.
