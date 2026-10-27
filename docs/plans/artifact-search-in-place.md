# Finding artifacts where they are used (F38, point 4 of 27 Oct)

**His words (27 Oct):** "We need to be able to access them where they would be used in threads and
workflows, propose a design that follows industry standard rules and feels intuitive and build that,
we can critique or change that after"
([source](../sources/johannes-intent-2026-10-26.md#answers-to-the-morning-decisions-27-oct-morning)).

**Today.** P6 built artifact search (DMW's query syntax plus a filter by content type) for the
Library's Artifacts tab. F36 removed the Library page, so the search shows nowhere. The server's
library search (`GET /projects/{id}/content/library/search`) already searches every item kind; it reads
`main` only. Where artifacts are chosen today, the step form offers one flat `<select>` of all items,
the composer's `@` list leaves artifacts out, and an unfilled `item` input of a step only says
"missing".

## What leading tools do

- **Inline mention while writing.** Notion: type `@` and a page title, and "a menu pop[s] up that'll
  search for that page in real-time" ([Notion](https://www.notion.com/help/comments-mentions-and-reminders)).
  Linear: `@` mentions users, issues, projects and documents, and documents come in the lowest
  section of the results ([Linear](https://linear.app/docs/editor)). VS Code Copilot Chat: `#` lists
  context items while typing ([VS Code](https://code.visualstudio.com/docs/copilot/chat/copilot-chat-context)).
- **A button that opens a picker, beside the field.** Copilot Chat's "Add Context" (`+`) opens a
  context picker with groups such as files and symbols (same source). GitHub's SelectPanel is "a
  dialog that allows users to quickly navigate and select one or multiple items from a list", with a
  filter input, groups and footer actions; anchored panels apply on close
  ([Primer](https://primer.style/components/select-panel)). VS Code's quick pick uses labelled
  separators for groups and offers to create a new item where that applies
  ([VS Code UX](https://code.visualstudio.com/api/ux-guidelines/quick-picks)).
- **A browse panel next to the work.** Figma's Assets panel searches the file's and the libraries'
  components and inserts by drag; Quick insert's Resources modal shows the same set
  ([Figma](https://help.figma.com/hc/en-us/articles/360039150173-Create-and-insert-component-instances)).
- **Accessibility.** The list popup follows the WAI-ARIA combobox pattern: focus stays in the field,
  `aria-activedescendant` names the active option, Up and Down move, Enter takes, Escape closes
  ([W3C APG](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)).

The shared rule: you find a thing **where you put it**, by typing its name if you know it, or through
a filterable list that opens from the field if you don't. One search sits behind every entry point.

## Option A · One picker, opened in place, plus `@` while writing (recommended)

- **`LibraryPicker`** (`features/search/picker/`): a button where an item is chosen opens an anchored
  panel (SelectPanel style, not a modal form, F31). It holds DMW's query field with its syntax help, a
  type filter (item kind, and an artifact's content type), and the results grouped by kind with their
  snippet. Up, Down, Enter and Escape as in the APG pattern. It calls the server's library search and
  nothing else.
- **Mounted where items are used:**
  - **Thread composer:** `@` also suggests artifacts by name (as it does tools and memories), and an
    **Add…** button beside Send opens the picker and inserts the reference at the caret
    (Copilot's "Add Context").
  - **Current step (and so the Thread view right after Start):** an `item` input that nothing fills gets
    **Choose…**; the pick is this run's value (ADR-0032 D4/D7 run values), shown as "Changed for this
    run" with Reset. The web app sends the reference; the server reads the item it names. Since
    batch 7 the picker sits in the step plan's input cards (`stepPlans/PlannedInputsList.tsx`), and
    module B's `picked_reference` decides, for the plan and the run alike, that such a reference is
    given rather than an invalid value.
  - **Step form (a card's Edit…):** a selector's item, such as the artifact a step reads, is chosen
    with the picker instead of the flat `<select>`; pinned or floating stays as it is.
  - **Workflow view, resources panel:** a **Find an artifact** picker at the top; a pick says which of
    this Workflow's steps read it and links to its page (Figma's browse panel, read only here).
- **Cost:** mostly front end. The library search, its syntax and its type filter are reused. Two small
  server fixes at their owners: the library search takes any item kind it is asked for (an item selector
  may read any), and a step run reads an `item` value given as a reference.

## Option B · One global palette (Ctrl+K) that inserts into the focused place

A VS Code / Linear style command palette searches everything and inserts into whatever field has the
focus. It is fast for experts, but it needs a notion of "the current insertion target", hides the
type filter behind a mode, is harder to discover, and opens over the work as a modal. It is a good
later complement to A, built on the same `LibraryPicker` list.

## Recommendation

Option A. It matches what Notion, Linear, GitHub and VS Code do at the place of use, keeps one search
(the server's library search) behind every entry point, needs no new page, and leaves B open.

## Limits, and who owns them

- **Preparation view:** a start now takes input values (defaults-wiring), but it checks them without
  reading items, so its input cards offer no picker. The Thread view opens at its first step right
  after Start, and its item inputs take the picker there.
- **Main only:** the search reads `main`, so the user's proposed artifacts are not found; the picker
  says so (unchanged from P6).
- **Type options** come from the first 100 artifacts (P6, unchanged).
- **Tool steps:** since defaults-wiring, tool steps take run values too, and their item inputs read
  a picked reference the same way; person steps take none.
- **Two kinds of matching, on purpose:** `@` completes a name as you type it (a word of the name starts
  with what you typed), as Notion and Linear do; the picker runs DMW's search syntax, which has no prefix
  search, so it can't complete a half-typed word. `@` filters a list the composer already loads; it is not a
  second search of the library. Sol flagged the difference; Johannes may prefer `@` to call the server.
- **Pinned libraries:** the library search covers the project's own items; F36's "items from the
  libraries it pins" applies to it too and is the content module's follow-up.
