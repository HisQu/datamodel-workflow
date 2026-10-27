# shell/

The app shell: the one top bar, the sections and each pane's sidebar. `workspace/` is the workspace owner (web-app.md WA-10): it places every page, holds the split view and is the only code that writes layout state. Features import it through `workspace/index.ts`. Layout primitives for pages are in `ui/layout/`.
