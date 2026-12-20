// @vitest-environment happy-dom
/* global document, Element, HTMLElement, Range */
// DMW's real reader on RG's upgraded seed (the reader fixture's project, RG data, outside the core's sources): RGO 0.17
// puts a regest's date and Fundstellen on its source citation (rule 2.9), and RG's view profile names the way there.
import fs from "node:fs";
import path from "node:path";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { servedRegest, text, TYPE } from "../../src/vendor/regest-view/testing/servedRegest";
import i18n from "../../src/i18n";
import TextWithStatements from "../../src/features/sources/document/regest/TextWithStatements";

const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../src/projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../src/api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../src/api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../src/shell/workspace", () => ({
  WorkspaceLink: ({ children }) => createElement("a", null, children),
  useWorkspace: () => ({ open: vi.fn() }),
}));
vi.mock("../../src/features/chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }) => children,
  AskInChatButton: () => null,
}));

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(() => []);
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

// RG's view profile and Daniel's migrated vitae as the targeted seed rg-stack-upgrade moves them, read from the seed.
const SEED = path.resolve(import.meta.dirname, "../../../server/seed/rg/rg-derived/rg-stack-upgrade/items");
const PROFILE = JSON.parse(fs.readFileSync(path.join(SEED, "artifacts/abox-view.json"), "utf8"));
const RGO = "https://hisqu.de/rgo#";
const TERMS = { [`${RGO}Regest`]: { label: "regest", parents: [`${RGO}RGStructuralElement`] } };

/**
 * Each regest of a vita with what its head reads, as DMW records a part (tests/seed/rg_worked_examples.py): the
 * regest's own triples and those of what it reaches, here its source citations, their date records and Fundstellen.
 * Read from the vita's Turtle block by block: the blocks it takes are plain `subject predicate object, … ; … .`.
 */
const regestsOf = (vita) => {
  const turtle = JSON.parse(fs.readFileSync(path.join(SEED, `few-shot-examples/${vita}.json`), "utf8")).output_turtle;
  const prefixes = Object.fromEntries(
    [...turtle.matchAll(/^@prefix (\w*): <([^>]+)> \.$/gm)].map(([, name, iri]) => [name, iri]),
  );
  const iriOf = (token) =>
    token === "a"
      ? TYPE
      : token.startsWith("<")
        ? token.slice(1, -1)
        : `${prefixes[token.slice(0, token.indexOf(":"))]}${token.slice(token.indexOf(":") + 1)}`;
  const blocks = new Map(
    turtle
      .split(/\n\s*\n/)
      .map((block) => block.trim())
      .filter((block) => /^[\w-]*:\S+\s/.test(block))
      .map((block) => [iriOf(block.split(/\s/)[0]), block]),
  );
  const said = (subject) => {
    const tokens = blocks.get(subject)?.match(/"(?:[^"\\]|\\.)*"(?:@[\w-]+|\^\^\S+)?|[^\s,;]+|[,;]/g) ?? [];
    const found = [];
    let predicate = null;
    for (const token of tokens.slice(1, tokens.at(-1) === "." ? -1 : undefined)) {
      if (token === ";") predicate = null;
      else if (token === ",") continue;
      else if (predicate === null) predicate = iriOf(token);
      else if (token.startsWith('"'))
        found.push([
          subject,
          predicate,
          text(JSON.parse(token.slice(0, token.lastIndexOf('"') + 1)), token.match(/"@([\w-]+)$/)?.[1]),
        ]);
      else found.push([subject, predicate, iriOf(token)]);
    }
    return found;
  };
  const objects = (triples, property) =>
    triples.filter(([, predicate]) => predicate === `${RGO}${property}`).map(([, , object]) => object);
  return [...blocks.keys()]
    .filter((subject) => said(subject).some(([, predicate, object]) => predicate === TYPE && object === `${RGO}Regest`))
    .sort()
    .map((regest) => {
      const citations = objects(said(regest), "hasSourceCitation");
      const reached = citations.flatMap((citation) => [
        ...objects(said(citation), "hasLocationInArchive"),
        ...said(citation)
          .filter(([, predicate]) => predicate === "https://hisqu.de/fcx#dateRecord")
          .map(([, , date]) => date),
      ]);
      return [regest, ...citations, ...reached].flatMap(said);
    });
};

// What each regest's head shows (Daniel's viewer on the same files): "29 iul. 1413 L 174 277 v", "21 (26) iul. 1414 IE II
// 84, 215" (two days on one citation) and "12. oct. 1454 S 475 38rs".
const VITAE = {
  "III 01482": {
    file: "rg-iii-01482-johannes-zadelman",
    heads: [
      ["29 Jul 1413", "Reg. Lat. 174, fol. 277v"],
      ["21 Jul 1414 or 26 Jul 1414", "IE II 84, IE II 215"],
    ],
  },
  "VI 02029": { file: "rg-vi-02029-henricus-sculteti", heads: [["12 Oct 1454", "Reg. Suppl. 475, fol. 38rs"]] },
};

it.each(Object.entries(VITAE))(
  "heads each regest of Daniel's migrated RG %s with the date and Fundstellen of its source citation",
  async (vita, { file, heads }) => {
    // Spec: Daniel's viewer, the bar (4 Nov; render_source): a text's head carries its date and its archive reference;
    // the regest-header-citation brief (9 Dec): after RGO 0.17's rule 2.9 the header follows RG's profile to the source
    // citation, so these regests head with both again.
    await i18n.changeLanguage("en");
    readRole.mockImplementation(() =>
      Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: PROFILE.content } }),
    );
    const parts = regestsOf(file);
    expect(parts).toHaveLength(heads.length);
    const texts = parts.map((_part, index) => `Regest ${String(index + 1)}.`);
    const segments = texts.map((part, index) => ({
      segmentPath: `paragraph.${String(index + 1)}`,
      segmentType: "paragraph",
      start: index * 11,
      end: index * 11 + part.length,
      text: part,
    }));
    const statements = parts.map((says, index) => ({
      number: index + 1,
      says,
      words: [{ start: index * 11, end: index * 11 + 10, quote: texts[index] }],
    }));
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await act(async () => {
        root.render(
          createElement(
            MemoryRouter,
            null,
            createElement(TextWithStatements, {
              document: {
                ref: { documentId: "document", version: "version" },
                fullText: texts.join(" "),
                segments,
                metadata: {},
              },
              project: "project",
              regest: servedRegest([{ source: "result", statements }], { terms: TERMS }),
              accepted: true,
              annotations: null,
              askInProject: undefined,
              askWith: null,
            }),
          ),
        );
        await Promise.resolve();
      });
      await act(async () => {
        await Promise.resolve();
        await Promise.resolve();
      });
      heads.forEach((shown, index) => {
        const head =
          container.querySelector(`section[aria-label="RG ${vita}/${String(index + 1)}"] p`)?.textContent ?? "";
        for (const each of shown) expect(head).toContain(each);
      });
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
    }
  },
);
