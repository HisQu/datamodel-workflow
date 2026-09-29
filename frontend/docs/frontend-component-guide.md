# Frontend Component Guide

Quick lookup for "which component should I use?" and where theme customization lives.

## Start Here

1. Build pages/flows from feature components in `src/components/*`.
2. Build UI blocks inside those features from `src/components/ui/*`.
3. Do not introduce new color/spacing utility stacks if an `app-*` class or existing primitive already exists.

## Component Groups

### App Shell & Navigation

- `Drawer`: main left navigation shell and selected regest context.
- `drawer/DrawerTopBar`: top actions (profile/language/theme/navigation controls).
- `drawer/DrawerSidebarControls`: search/filter/random controls in sidebar.
- `drawer/RegestList`: list rendering and selected/hover states.
- `MainContent`: container deciding which feature panel to show.

### Auth & Entry

- `LandingPage`: product/entry landing screen.
- `LoginForm`: login/register/reset entry form.
- `AuthCubeShell`: landing/login composition with animated switch.
- `ui/AuthPageSwitcher`: shared switch trigger/control.

### Annotation Flow

- `AnnotationField`: main annotation panel for selected regest.
- `NerDialog`: historical annotation copy and review entry.
- `AnnotationReviewDialog`: review/accept/reject generated annotations.
- `ner/AnnotationTextEditor`: span editing for historical review and inline thread drafts.

### Ontology Flow

- `OntologyField`: historical ontology display and entry to a record-prefilled datamodel thread.
- `threads/ThreadComposer`, `threads/ModelGenerationPanel`: inline request, preview, and run controls for new models.
- `OntologyReviewDialog`: historical ontology merge/reject review.
- `ontology/review/OntologyReviewPanel`: presentational review UI.
- `ontology/OntologyImportDialog`: historical ontology import utility.

### Batch / Export / Utility Screens

- `threads/ThreadBatchPanel`: annotation batch submission and durable results.
  `navigation/appViews` owns explicit batch entry; the server owns scheduling.
- `RegestExportDialog`: export selected regests.
- `Profile`, `Filter`, `CQ`, `TextField`, `CurrationInfo`: feature-specific panels.

## UI Primitives (Use These First)

Source: `src/components/ui/index.ts`

- Buttons/actions: `AppButton`, `IconButton`, `TopbarControl`, `ActionBar`
- Dialog shell: `ModalShell`, `DialogHeader`, `DialogFooter`
- Feedback/progress: `StatusMessage`, `LoadingIndicator`, `SpinnerIcon`
- Structured controls: `ExpandableSection`, read-only `EntityTable`, `VersionSelector`; `ner/AnnotationTextEditor` edits spans.
- Dropdown/overlay: `DropdownChevron`, `DropdownPopover`, `HoverTooltip`
- Text/markdown: `MarkdownRenderer`, `DefinitionListItem`
- Form class tokens: `formStyles`

## Button Decision Rules

- Use `AppButton` for normal actions.
  - `variant="primary"`: main confirm/submit action.
  - `variant="secondary"`: neutral action.
  - `variant="danger"`: destructive but less prominent.
  - `variant="dangerSolid"`: strongest destructive action.
  - `variant="ghost"`: low-emphasis action.
- Use `IconButton` for icon-only actions (must set `label` for a11y).
- Use `TopbarControl` for topbar controls (button or link mode) so height/alignment stay consistent.

## Theme Customization (Single Source of Truth)

- Theme state and switching: `src/theme/ThemeContext.tsx`, `src/theme/themeTypes.ts`
- Theme imports: `src/theme/theme.css`
- Theme variants:
  - `src/theme/themes/light.css`
  - `src/theme/themes/dark.css`
  - `src/theme/themes/retro.css`
  - `src/theme/themes/neon.css`
- Shared semantic layers:
  - Tokens: `src/theme/base/tokens.css`
  - Controls/buttons/modals/dropdowns: `src/theme/base/controls.css`
  - Surfaces/tables/cards/navigation: `src/theme/base/components.css`
  - Layout: `src/theme/base/layout.css`
  - Markdown + scrollbar: `src/theme/base/markdown-scrollbar.css`
  - Auth transitions/page switch: `src/theme/base/auth-transitions.css`, `src/theme/base/page-switcher.css`
  - Menu symbols: `src/theme/symbols.css`

If visual behavior repeats, add or adjust one semantic class in theme base files instead of duplicating per-component utility classes.

