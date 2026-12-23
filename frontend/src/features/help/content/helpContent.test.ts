import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { SUPPORTED_LANGUAGES } from "../../../i18n";
import { HELP_ARTICLES } from "../helpArticles";
import HelpArticle from "../view/HelpArticle";
import { helpContent, helpMarkdown, parseHelpPage } from "./helpContent";
import { HELP_PAGE_IDS } from "./helpPages";
import { searchHelp } from "./helpSearch";

const sectionIds = (language: (typeof SUPPORTED_LANGUAGES)[number]) =>
  // The glossary sorts by each language's words, so only the set of sections must match.
  new Map([...helpContent(language)].map(([id, page]) => [id, page.sections.map((section) => section.id).sort()]));

// Spec: web-app.md WA-6: one help center in every app language, whose links never lead nowhere.
describe("the help's pages", () => {
  it("exist in every language, with the same sections, so a link to a section works in either", () => {
    for (const language of SUPPORTED_LANGUAGES) {
      for (const page of HELP_PAGE_IDS) expect(helpMarkdown(language, page), `${language}/${page}.md`).not.toBeNull();
    }
    expect(sectionIds("de")).toEqual(sectionIds("en"));
  });

  it("refuse a heading without its section id", () => {
    expect(() => parseHelpPage("start", "# Title\n\n## A section\n")).toThrow(/section id/);
    expect(parseHelpPage("start", "# Title\n\n```\n## not a heading\n```\n").sections).toEqual([]);
  });

  it("are where the app's help links point, and where their own links point", () => {
    const places = Object.values(HELP_ARTICLES);
    for (const language of SUPPORTED_LANGUAGES) {
      const pages = helpContent(language);
      for (const page of pages.values()) {
        for (const [, linkedPage, section] of page.markdown.matchAll(/\]\(\/help\/([a-z-]+)(?:#([a-z0-9-]+))?\)/g)) {
          places.push({ page: linkedPage as (typeof HELP_PAGE_IDS)[number], section: section ?? null });
        }
      }
      for (const { page, section } of places) {
        const target = pages.get(page);
        expect(target, `${language}: page ${page}`).toBeDefined();
        if (section !== null)
          expect(
            target?.sections.map((candidate) => candidate.id),
            `${language}: ${page}#${section}`,
          ).toContain(section);
      }
    }
  });

  it("give every callout a title, in the page's language", () => {
    for (const language of SUPPORTED_LANGUAGES) {
      for (const page of helpContent(language).values()) {
        for (const [marker] of page.markdown.matchAll(/\[!\w+[^\]]*\]/g))
          expect(marker, `${language}/${page.id}`).toMatch(/^\[!(NOTE|TIP|WARNING)\/.+\]$/);
      }
    }
  });

  it("render each section with its id, and a callout with its title", () => {
    const page = helpContent("de").get("import");
    if (page === undefined) throw new Error("Missing the import page");
    const html = renderToStaticMarkup(
      createElement(MemoryRouter, null, createElement(HelpArticle, { markdown: page.markdown })),
    );
    for (const section of page.sections) expect(html).toContain(`id="${section.id}"`);
    expect(html).not.toContain("{#");
    expect(html).toMatch(
      /class="markdown-alert markdown-alert-note"[^>]*>\s*<p class="markdown-alert-title"[^>]*>.*Private Repositorys/s,
    );
    // A heading's own link stays on the page.
    expect(html).toContain('<a href="#folder">');
  });
});

describe("search within the help", () => {
  it("finds sections in the reader's language, by the beginning of a word and despite a typo", () => {
    expect(searchHelp("de", "Unterord Formte")[0]).toMatchObject({ page: "import", section: "folder" });
    expect(searchHelp("en", "duplic")[0]).toMatchObject({ page: "reviews", section: "duplicates" });
    expect(searchHelp("en", "   ")).toEqual([]);
  });
});
