# Frontend review checklist

1. Pages and containers orchestrate data and state; dense markup sits in presentational
   components built from the primitives in [ui-primitives.md](ui-primitives.md).
2. Data comes from a typed function in `src/api/`; responses are decoded, not cast.
3. Every failure reaches the user through `ErrorNotice` or is logged; nothing is swallowed.
   No message text is matched; problem codes are.
4. A feature the server does not serve yet shows `ComingInMilestone`, never sample data.
5. Status changes go through a state machine; illegal transitions throw.
6. New user-facing text is in both locales (`npm test` checks parity).
7. Links use `appPaths`; item addresses are in the path, view state in the query.
8. `npm run check` passes: types, lint, tests, file size (500 lines) and build.
