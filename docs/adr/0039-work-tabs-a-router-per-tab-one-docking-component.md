# ADR-0039: Work tabs: a router per tab, one pinned docking component behind the workspace owner

- Status: Accepted by Johannes, 28 Oct (night), with decision 5: "2. yes use those react modules, i
  accept recommendation"
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  `:1306`). Earlier he approved the design it records, Design B of F90 with its defaults: "For F90 i just
  don't want a bunch of super complex code added it would be best if we had a component we can
  reuse and make our own and rely on it with little to no maintainance", then "I think your
  design is already that so just get it done yes"
  ([verbatim](../sources/johannes-intent-2026-10-26.md)).
- Date: 2026-10-28
- Decider: Johannes
- Amends: WA-10 in [web-app.md](../components/web-app.md#wa-10--the-workspace-owner-places-every-page)
  (its two panes, the frame, F22's L/R marks, F42's question and I-6's sidebar setting go).
  Works with F87 (Back) and F104 (the guideline beside its Thread).

## Context

WA-10 placed every page through one owner, in one or two panes. The second pane was this app
again, in a same-origin frame: a second set of providers, caches and its own live socket, held in
step by a message bridge. F90 asks for "a full tab based internal design where you can jsut drag
and drop tabs like in vs code and have multiple open of each kind at the same time", from a
component "easy to integrate and also jump off of again". React Router refuses a router inside
another, so a router per panel works only if the window around the panels has none.

## Decision

1. **A router per tab.** While the workspace shows, the window has no router. Each mounted tab
   has a memory router over the tab routes; pages keep `useParams`, `Link` and `useNavigate`.
   The window's own pages (signing in, setup, help) keep the window's browser router, which
   also holds the window's history.
2. **One history for the window.** The address is the active tab's route. Every navigation in
   a tab and every change of tab is one history entry that names its tab, so Back returns to
   the previous place across tabs.
3. **One pinned docking component, behind the owner.** FlexLayout (`flexlayout-react`, MIT, no
   dependencies) draws tab strips, drop zones, dividers, keyboard and ARIA behaviour. Its model
   is the one owner of groups, order and selection, and its JSON is the saved layout. DMW keeps
   per tab only its route, when it opened and its title. Two files under
   `shell/workspace/tabs/` know the library; features import the owner's `index.ts` only.
4. **Providers above the tabs.** One live socket and one set of caches serve every tab.
5. **Each view finds things only inside itself.** Two tabs may show the same view, so the
   whole document is never searched. A view finds its elements in its own element (a ref) and
   reads a selection through `shared/selection/`. The workspace check will enforce it as a
   ratchet: rule `view-lookup` of `scripts/check_one_owner.py` (WA-13), with today's sites in
   `scripts/one_owner_baseline.toml`, being built by the select-and-edit package
   (`wt/view-lookups`).

## Consequences

- The frame, its bridge, the split state machine and the split question go. About 1,500 lines
  in, 1,490 out at the first commit; the library adds 49.6 KB gzip of script and 3.8 KB of CSS.
- Changing library means rewriting the two adapter files and the theme, and saved layouts start
  fresh once. The owner's contract (`useWorkspace`) stays.
- FlexLayout is 0.x: a minor version may change its API. It stays pinned exactly, and an update
  is a reviewed change.
- Window-wide key listeners must ask `isActive`; a hidden tab stays mounted once shown.

## Alternatives

- **A frame per tab** (Design A): no change to pages, but one app, socket and cache per tab, and
  a bridge that grows with every shared setting. Rejected for memory (`native-low-memory`).
- **dockview**: closest to VS Code's grid, but open core since July 2026, with keyboard docking
  paid. The fallback if FlexLayout had failed its trial; it didn't.
- **DMW's own groups on a split-view library** (Design C): DMW would own drag and drop, the ARIA
  tabs pattern and touch. Kept as the exit: only the adapter would change.
