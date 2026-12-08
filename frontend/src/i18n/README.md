# i18n/

The i18next setup and the English and German texts, one JSON file per area.

DMW's copy rules for every text people read (no bare #n, no ID for a name, German shows German, no PC on a
Run without one) are checked once, over these catalogues and the connector's, by `frontend/scripts/copyRules.mjs`
(`npm run check:screen-wording`).
