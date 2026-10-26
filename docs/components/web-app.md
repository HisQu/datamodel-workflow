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

## WA-5 · One Importieren button on Dokumente (F4)

Decided by Johannes on 26 Oct 2026 ([F4](../decisions-frontend.md#f4--the-setup-card-on-quellen-import-local-or-cloud-workspace-elsewhere),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)).
The server side is [content.md D-18](content.md#d-18--one-way-in-for-documents-the-workspace-with-the-project-files-per-run-f4).

- **One button.** **Importieren** sits above the document list, for whoever may propose
  changes. It opens one dialog with two choices, **Lokal** and **Cloud**, as Label Studio
  and Vercel do. The card "Quellen und Arbeitsbereich einrichten" with its three forms, and
  the page `/sources/import`, are gone; that address opens Dokumente with the dialog open.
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
- **Field help** is `ui/forms/FieldHelpLink`: a small link beside a field's label that
  opens an article of the guide in a new tab.
