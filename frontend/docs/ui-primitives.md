# UI primitives and theme

The one place to look up shared UI building blocks. Use them before writing new markup.

## Primitives (`src/ui/`)

| Folder | Primitives |
|---|---|
| `buttons/` | `AppButton` (variants `primary`, `secondary`, `danger`, `dangerSolid`, `ghost`; sizes `xs`, `sm`, `md`), `IconButton` (icon only, needs `label`), `TopbarControl` (top bar button or link) |
| `feedback/` | `StatusMessage` (success, error, warning, info), `Chip` (a state or kind; tones, sizes `compact`, `small`, `regular`), `LoadStatus` (a pane's loading and failure), `EmptyState`, `LoadingIndicator`, `ProgressBar`, `SpinnerIcon` |
| `overlays/` | `ModalShell` (focus in, kept in and given back; nested dialogs stack, only the topmost handles Tab and Escape), `ConfirmAction` (in place of native confirms), `DialogHeader`, `DropdownPopover`, `DropdownChevron`, `AnchoredTooltip` with `useAnchoredTooltip` (on hover and focus, in a portal; the element names or describes the same text for screen readers) |
| `layout/` | `ActionBar`, `CollapsibleColumn`, `DefinitionListItem`, `ExpandableSection`, `ResizableSplitPane` |
| `content/` | `MarkdownRenderer` (no raw HTML), `EntityTable`, `CopyReference` (copy an ID in place of showing it), `CopyButton`, `ReferenceDisplay`, `ChangeRow` and `ChangeMark` (one look for added, removed and changed) |
| `content/source/` | `SourceView` (source text shown or edited: `inline` light block with copy and "open full view", or `full` editor; `error` for an editable view's validation) and `SourceDiff` (comparison), on one lazily loaded Monaco |
| `forms/` | `Field` (a labelled control with hint and error), `FieldGroup` (a named group; `legendHidden` where the place already names it), `OptionLabel`, `ChoiceCard`, `Section`, `MarkdownField` |
| `navigation/` | `Tabs` (views of one thing; a panel with nothing to focus takes focus), `SegmentedControl` (choosing a value or a filter) |
| `controls/` | `LanguageThemeControls`, `VersionSelector` |
| `styles/` | `classNames`, `formStyles` (class tokens for labels, inputs, selects, help and error text), `chipStyles`, `changeStyles`, `switcherStyles`, `buttonStyles` |

Which job each one owns, and the lint check that keeps hand-built copies out, is in
`shared-components.json` (rule `dmw-ui/shared-components`).

Errors are shown with `ErrorNotice` (`src/errors/`), never with a hand-made `StatusMessage`.
Views that arrive later use `ComingInMilestone` (`src/milestones/`).

## Button rules

- `AppButton` for normal actions: `primary` for the main action, `secondary` for neutral
  ones, `danger` and `dangerSolid` for destructive ones, `ghost` for low emphasis.
- `IconButton` for icon-only actions; its `label` is the accessible name.
- `TopbarControl` in the top bar, so heights and alignment stay the same.

## Theme

- Theme state: `src/theme/ThemeProvider.tsx`, `src/theme/themeContext.ts`, `src/theme/themeTypes.ts`.
- Imports, in cascade order: `src/theme/theme.css`.
- Themes: `src/theme/themes/light.css`, `dark.css`, `retro.css`, `neon.css`.
- Semantic layers in `src/theme/base/`: `tokens.css`; `layout.css` (shell, top bar, sidebar,
  connection dot); `buttons.css` (chips, buttons); `overlays.css` (dropdowns, modals);
  `controls.css` (status blocks, labels, inputs, language and theme controls);
  `components.css` (surfaces, cards, tables, navigation); `auth-transitions.css`,
  `page-switcher.css`, `markdown-scrollbar.css`; menu symbols in `src/theme/symbols.css`.

Colours and spacing go through tokens and `app-*` classes, not raw colour utilities. If a
pattern repeats in two or more places, add one semantic class or primitive instead.
