Code another repository owns, pinned here at one commit and never edited by hand: change it in its
repository, then move the pin. Each folder has a pin file beside it (`<folder>.pin.toml`) that
records the repository, the commit and the folder's Git tree ID, and the gate fails when the folder
differs from it. Code here imports only itself and the npm packages `layers.json` lists for it
(`selfContained`); DMW hands it everything else through the folder's own seam.

- `regest-view/`: the regest view, from HisQu's viewer repository (`dmw-view/src`), M4 P7.
  `just regest-view pin <commit>` moves it. DMW hosts it from `app/regestHost.tsx`, registered as
  the app starts; each page reads its data (`features/sources/document/regest/TextWithStatements.tsx`).
