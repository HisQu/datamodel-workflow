# locales/

The connector's language selection and its English and German texts: `tray.json` for the tray and its prompts,
`page.json` for the PC's own page. TypeScript imports the JSON; the Rust tray embeds `tray.json`. Each surface
picks the PC's language. DMW's copy check (`frontend/scripts/check-screen-wording.mjs`) reads both catalogues.
