# Frontend Refactor Review Checklist

Use this checklist in code review for UI debt-oriented changes.

1. Containers only orchestrate data/state/actions; dense JSX is delegated to presentational components.
2. New or updated dialog UIs use shared primitives where appropriate:
   - `ActionBar`
   - `AppButton` / `IconButton`
   - `DialogHeader` / `DialogFooter`
   - `ExpandableSection`
   - `EntityTable`
   - `StatusMessage` / `LoadingIndicator`
   - `VersionSelector`
3. Large components remain below warning threshold:
   - Run `npm run check:component-size`
4. Repeated class/markup patterns are reviewed:
   - Run `npm run check:duplicate-patterns`
5. i18n keys are used for user-facing strings; avoid adding hardcoded UI text.
6. Dialog open/close transitions do not trigger rogue catalog/tag reload loops.
7. Verify target flows manually:
   - Annotation generation + review
   - Ontology generation + review
   - Batch E2E run + export
