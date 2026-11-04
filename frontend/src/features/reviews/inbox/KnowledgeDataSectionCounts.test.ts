import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import i18n from "../../../i18n";
import type * as Workspace from "../../../shell/workspace";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import KnowledgeDataSection from "./KnowledgeDataSection";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/access/accessApi", () => ({ listProjectPeople: () => Promise.resolve([]) }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
vi.mock("../../../shell/workspace", async (original) => ({ ...(await original<typeof Workspace>()), useWorkspace: () => ({ open: vi.fn() }) }));

const entry = (statements: number, newer: number): KnowledgeInboxEntry =>
  ({ source: `fictional-run/${statements}-${newer}`, document: "Fictional letter", by: "ada", recordedAt: new Date().toISOString(), statements, newerPendingCount: newer }) as unknown as KnowledgeInboxEntry;

const shown = (entries: readonly KnowledgeInboxEntry[]) =>
  renderToStaticMarkup(createElement(MemoryRouter, null, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(KnowledgeDataSection, { projectId: "p", entries })))).replace(/<[^>]+>/gu, " ");

// Spec: the orchestrator's item of 3 Nov: the knowledge data inbox read "1 neuere Vorschläge"; each count agrees with
// its words, in German and English.
it.each([
  ["de", "1 Aussage", "1 neuerer Vorschlag", "3 Aussagen", "0 neuere Vorschläge"],
  ["en", "1 statement", "1 newer proposal", "3 statements", "0 newer proposals"],
])("says each count of an inbox entry in its number (%s)", async (language, oneStatement, oneNewer, statements, noNewer) => {
  await i18n.changeLanguage(language);
  const text = shown([entry(1, 1), entry(3, 0)]);
  // Whole words: "1 statement" must not pass as the start of "1 statements".
  for (const words of [oneStatement, oneNewer, statements, noNewer]) expect(text).toMatch(new RegExp(`(?<![\\p{L}\\d])${words}(?![\\p{L}])`, "u"));
  await i18n.changeLanguage("en");
});
