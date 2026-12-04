# errors/

The app's error model (`UiError`), the text that describes each error, and the `ErrorNotice` component. What a notice reads from the working app (a project's or PC's name, opening "Report a problem") comes through its ports, `noticeParts.ts` and `issueReportContext.ts`, which `app/WorkingAppRemedies.tsx` and the issue reports feature fill.
