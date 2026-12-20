import MiniSearch from "minisearch";
import type { HelpLanguage } from "./helpLanguage";
import { helpContent } from "./helpContent";
import type { HelpPageId } from "./helpPages";

/**
 * Search within the help (WA-6): every page's lead and sections, in the reader's language,
 * found by words, their beginnings and small typos (MiniSearch, as VitePress's local search).
 */
export interface HelpSearchHit {
  readonly page: HelpPageId;
  /** The section, or `null` for the page's lead. */
  readonly section: string | null;
  readonly pageTitle: string;
  readonly heading: string | null;
  readonly excerpt: string;
}

interface SearchDocument extends HelpSearchHit {
  readonly id: string;
  readonly text: string;
}

const EXCERPT_LENGTH = 140;

/** Markdown as plain words: no marks, link targets, callout markers or table rules. */
export function plainText(markdown: string): string {
  return markdown
    .replace(/\[!\w+(?:\/([^\]]*))?\]/g, "$1")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/^\s*(?:[-*]|\d+\.)\s+/gm, "")
    .replace(/[`*_>#|]+/g, " ")
    .replace(/-{3,}/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function excerptOf(text: string): string {
  return text.length <= EXCERPT_LENGTH ? text : `${text.slice(0, EXCERPT_LENGTH).replace(/\s\S*$/, "")} …`;
}

function documentsOf(language: HelpLanguage): SearchDocument[] {
  return [...helpContent(language).values()].flatMap((page) => [
    {
      id: page.id,
      page: page.id,
      section: null,
      pageTitle: page.title,
      heading: null,
      text: plainText(page.lead),
      excerpt: excerptOf(plainText(page.lead)),
    },
    ...page.sections.map((section) => {
      const text = plainText(section.body);
      return {
        id: `${page.id}#${section.id}`,
        page: page.id,
        section: section.id,
        pageTitle: page.title,
        heading: section.heading,
        text,
        excerpt: excerptOf(text),
      };
    }),
  ]);
}

interface HelpIndex {
  readonly search: MiniSearch<SearchDocument>;
  readonly documents: ReadonlyMap<string, SearchDocument>;
}

const indexes = new Map<HelpLanguage, HelpIndex>();

function indexOf(language: HelpLanguage): HelpIndex {
  let index = indexes.get(language);
  if (index === undefined) {
    const documents = documentsOf(language);
    const search = new MiniSearch<SearchDocument>({
      fields: ["pageTitle", "heading", "text"],
      searchOptions: { boost: { pageTitle: 3, heading: 2 }, prefix: true, fuzzy: 0.2, combineWith: "AND" },
    });
    search.addAll(documents);
    index = { search, documents: new Map(documents.map((document) => [document.id, document])) };
    indexes.set(language, index);
  }
  return index;
}

const MAXIMUM_HITS = 8;

/** The best matches for `query`, best first; none for a blank query. */
export function searchHelp(language: HelpLanguage, query: string): HelpSearchHit[] {
  if (query.trim() === "") return [];
  const { search, documents } = indexOf(language);
  return search
    .search(query)
    .slice(0, MAXIMUM_HITS)
    .flatMap((result) => {
      const document = documents.get(String(result.id));
      return document === undefined
        ? []
        : [
            {
              page: document.page,
              section: document.section,
              pageTitle: document.pageTitle,
              heading: document.heading,
              excerpt: document.excerpt,
            },
          ];
    });
}
