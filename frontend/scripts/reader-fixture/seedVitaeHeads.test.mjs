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
import { LABEL, servedRegest, text, TYPE } from "../../src/vendor/regest-view/testing/servedRegest";
import i18n from "../../src/i18n";
import TextWithStatements from "../../src/features/sources/document/regest/TextWithStatements";

const { readRole } = vi.hoisted(() => ({ readRole: vi.fn() }));
vi.mock("../../src/projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../src/api/content/itemsApi", () => ({ getRoleItem: readRole }));
vi.mock("../../src/api/content/ontologyApi", async (original) => ({ ...await original(), listOntologyTerms: () => Promise.resolve({ terms: [] }) }));
vi.mock("../../src/shell/workspace", () => ({ WorkspaceLink: ({ children }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../src/features/chatReferences", async (original) => ({ ...await original(), SelectionToChat: ({ children }) => children, AskInChatButton: () => null }));

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(() => []);
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

// RG's view profile as the targeted seed rg-stack-upgrade moves it, read from the seed.
const PROFILE = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../server/seed/rg/rg-derived/rg-stack-upgrade/items/artifacts/abox-view.json"), "utf8"));
const RGO = "https://hisqu.de/rgo#";
const FCX = "https://hisqu.de/fcx#";
const TIME = "http://www.w3.org/2006/time#";
const RGI = "https://hisqu.de/rgi#";
const TERMS = {
  [`${RGO}Regest`]: { label: "regest", parents: [`${RGO}RGStructuralElement`] },
  [`${FCX}julianCalendar`]: { label: "Julian calendar" },
  [`${RGO}terminal-date`]: {},
};

/** One regest's head facts as Daniel's migrated vita writes them: the regest, its citation, its dates and Fundstellen. */
const regest = (name, dates, places) => {
  const key = `${RGI}Regest_${name}`;
  const citation = `${RGI}Cit_${name}`;
  return [
    [key, TYPE, `${RGO}Regest`], [key, LABEL, text(name.replace(/^RG_(\w+)_(\d+)_(\d+)$/, "RG $1 $2/$3"), "de")], [key, `${RGO}hasSourceCitation`, citation],
    [citation, TYPE, `${RGO}SourceCitation`],
    ...dates.flatMap(([day, month, year, words], index) => {
      const date = `${RGI}Date_${name}_${String(index)}`;
      return [[citation, `${FCX}dateRecord`, date], [date, TYPE, `${TIME}GeneralDateTimeDescription`], [date, `${TIME}day`, text(day)], [date, `${TIME}month`, text(month)], [date, `${TIME}year`, text(year)],
        [date, `${TIME}hasTRS`, `${FCX}julianCalendar`], [date, `${FCX}dateRole`, `${RGO}terminal-date`], [date, `${FCX}originalExpression`, text(words)]];
    }),
    ...places.flatMap(([unit, label]) => [[citation, `${RGO}hasLocationInArchive`, `${RGI}${unit}`], [`${RGI}${unit}`, TYPE, `${RGO}CurialUnitOfTransmission`], [`${RGI}${unit}`, LABEL, text(label, "de")]]),
  ];
};

const VITAE = {
  // rgi_RG_III_01482.ttl: "29 iul. 1413 L 174 277 v" and "21 (26) iul. 1414 IE II 84, 215", two days on one citation.
  "III 01482": [
    { says: regest("RG_III_01482_1", [["---29", "--07", "1413", "29 iul. 1413"]], [["RegLat_174_f277v", "Reg. Lat. 174, fol. 277v"]]), head: ["29 Jul 1413", "Reg. Lat. 174, fol. 277v"] },
    { says: regest("RG_III_01482_2", [["---21", "--07", "1414", "21 (26) iul. 1414"], ["---26", "--07", "1414", "21 (26) iul. 1414"]], [["IE_II_215", "IE II 215"], ["IE_II_84", "IE II 84"]]), head: ["21 Jul 1414", "26 Jul 1414", "IE II 84, IE II 215"] },
  ],
  // rgi_RG_VI_02029.ttl: "12. oct. 1454 S 475 38rs".
  "VI 02029": [
    { says: regest("RG_VI_02029_1", [["---12", "--10", "1454", "12. oct. 1454"]], [["RegSuppl_475_f38rs", "Reg. Suppl. 475, fol. 38rs"]]), head: ["12 Oct 1454", "Reg. Suppl. 475, fol. 38rs"] },
  ],
};

it.each(Object.entries(VITAE))("heads each regest of Daniel's migrated RG %s with the date and Fundstellen of its source citation", async (vita, parts) => {
  // Spec: Daniel's viewer, the bar (4 Nov; render_source): a text's head carries its date and its archive reference;
  // the regest-header-citation brief (9 Dec): after RGO 0.17's rule 2.9 the header follows RG's profile to the source
  // citation, so these regests head with both again.
  await i18n.changeLanguage("en");
  readRole.mockImplementation(() => Promise.resolve({ definition: { schema: "dmw-abox-view/1", content: PROFILE.content } }));
  const texts = parts.map((_part, index) => `Regest ${String(index + 1)}.`);
  const segments = texts.map((part, index) => ({ segmentPath: `paragraph.${String(index + 1)}`, segmentType: "paragraph", start: index * 11, end: index * 11 + part.length, text: part }));
  const statements = parts.map((part, index) => ({ number: index + 1, says: part.says, words: [{ start: index * 11, end: index * 11 + 10, quote: texts[index] }] }));
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(TextWithStatements, {
        document: { ref: { documentId: "document", version: "version" }, fullText: texts.join(" "), segments, metadata: {} }, project: "project",
        regest: servedRegest([{ source: "result", statements }], { terms: TERMS }), accepted: true, annotations: null, askInProject: undefined, askWith: null,
      })));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    parts.forEach((part, index) => {
      const head = container.querySelector(`section[aria-label="RG ${vita}/${String(index + 1)}"] p`)?.textContent ?? "";
      for (const shown of part.head) expect(head).toContain(shown);
    });
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
