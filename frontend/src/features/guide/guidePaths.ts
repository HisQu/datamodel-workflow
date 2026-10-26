/**
 * The guide: static pages in `public/guide/`, served beside the app. File names are explicit:
 * Vite's development server answers a bare `/guide/` with the app itself.
 */
export const GUIDE_PATH = "/guide/index.html";

/** The guide's articles that forms link at the field that needs them (web-app.md WA-5). */
export const GUIDE_ARTICLES = {
  importFolderLayout: "/guide/import.html#folder-layout",
} as const;
