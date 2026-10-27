import type { TFunction } from "i18next";

/**
 * The help articles (web-app.md WA-6): each a page and anchor of the guide in
 * `public/guide/`, or `null` while it is not written; a missing one opens the guide's
 * placeholder, which names it. The wiki package writes the missing ones. Which page shows
 * which article is a route's `handle` (`app/appRoutes.tsx`).
 */
export type HelpArticleId =
  | "threads"
  | "workflows"
  | "batches"
  | "documents"
  | "localImport"
  | "importCorpus"
  | "ontology"
  | "reviews"
  | "data"
  | "memories"
  | "projects"
  | "projectSettings"
  | "profile"
  | "connectors"
  | "administration"
  | "executableItems";

const HELP_ARTICLE_PAGES: Readonly<Record<HelpArticleId, string | null>> = {
  threads: "lesson-1.html#s1-6",
  workflows: "lesson-3.html#s3-1",
  batches: "lesson-3.html#s3-6",
  documents: "lesson-1.html#s1-3",
  localImport: "import.html#folder-layout",
  importCorpus: "import.html",
  ontology: "lesson-2.html#s2-11",
  reviews: "lesson-2.html#s2-4",
  data: "lesson-3.html#s3-7",
  memories: null,
  projects: "lesson-1.html#s1-2",
  projectSettings: null,
  profile: null,
  connectors: "lesson-1.html#s1-5",
  administration: null,
  executableItems: "glossary.html#tool",
};

const GUIDE_FOLDER = "/guide/";
/** The file name is explicit: Vite's development server answers a bare `/guide/` with the app itself. */
export const GUIDE_START = `${GUIDE_FOLDER}index.html`;
export const GLOSSARY = `${GUIDE_FOLDER}glossary.html`;

/** Where an article opens; a missing one opens the placeholder that names it. */
export function helpArticleHref(article: HelpArticleId, t: TFunction): string {
  const page = HELP_ARTICLE_PAGES[article];
  return page === null
    ? `${GUIDE_FOLDER}missing.html?${new URLSearchParams({ article: t(`help.articles.${article}.title`) }).toString()}`
    : `${GUIDE_FOLDER}${page}`;
}

/** A route's `handle`: the help article of its page. */
export interface HelpHandle {
  readonly help: HelpArticleId;
}

export function helpHandle(help: HelpArticleId): HelpHandle {
  return { help };
}

/** The article of the deepest matched route that names one, or `null`. */
export function helpArticleOfMatches(matches: readonly { readonly handle: unknown }[]): HelpArticleId | null {
  for (const match of [...matches].reverse()) {
    const handle = match.handle;
    if (typeof handle === "object" && handle !== null && "help" in handle) {
      return (handle as HelpHandle).help;
    }
  }
  return null;
}
