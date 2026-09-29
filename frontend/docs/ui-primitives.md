# UI Primitives Map

Use this file as the single lookup point for shared UI building blocks.

For a grouped "which component is used for which feature" overview, see:
- `frontend/docs/frontend-component-guide.md`

## Location

- Barrel: `src/components/ui/index.ts`
- Implementations: `src/components/ui/*.tsx`

## Primitives

1. `AppButton`: semantic button variants (`primary`, `secondary`, `danger`, `dangerSolid`, `ghost`) and sizes.
2. `IconButton`: close/action icon buttons with consistent hover/disabled behavior.
3. `DialogHeader` and `DialogFooter`: common dialog chrome.
4. `ModalShell`: standard modal container, size and footer support.
5. `StatusMessage`: standardized success/error/warning/info blocks.
6. `LoadingIndicator`: standardized inline loading indicator with optional text.
7. `VersionSelector`: labeled version dropdown with loading/error/hint text.
8. `EntityTable`: read-only entity table; `src/components/ner/AnnotationTextEditor.tsx` owns span editing.
9. `ExpandableSection`: collapsible section wrapper.
10. `ActionBar`: inline action grouping.
11. `formStyles`: shared Tailwind class tokens for labels/inputs/selects/help/error text.

## Theme Source Of Truth

- Theme provider: `src/theme/ThemeContext.tsx`
- Theme config sheets (single source per style):
  - `src/theme/themes/light.css`
  - `src/theme/themes/dark.css`
  - `src/theme/themes/retro.css`
- Semantic theme layer used by components/primitives:
  - `src/theme/theme.css`

All component-level color/spacing choices should go through semantic classes/tokens (`app-*` classes, `AppButton`, `StatusMessage`, `formStyles`) instead of hardcoded color utility stacks.

## Rule of thumb

If a new UI pattern repeats in 2+ places, extract it into `src/components/ui` and export it in `src/components/ui/index.ts`.
