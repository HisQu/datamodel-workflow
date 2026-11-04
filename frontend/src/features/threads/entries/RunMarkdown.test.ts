import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import RunMarkdown from "./RunMarkdown";

const NS = "https://example.invalid/fictional-model#";
const COMMIT = "c".repeat(40);
const card: TermCard = { iri: `${NS}Person`, kind: "class", labels: [{ text: "Fictional person", language: "en" }], definition: null, parents: [], domain: [], range: [], module: "core@a" };
vi.mock("../../ontology", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTermCardsByCommit: () => new Map([[COMMIT, new Map([[card.iri, card]])]]),
}));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children, title }: { children: unknown; title?: string }) => createElement("a", { "data-workspace-link": "", title }, children as never) }));

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

const thread = { overview: { projectId: "fictional-project", bindings: { content_version: `content@${COMMIT}` } } } as unknown as ThreadContextValue;
const render = (content: string) =>
  renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: thread }, createElement(RunMarkdown, { content }))));

// Spec: Johannes, 4 Nov 15:59/16:00, the grilling's recommendation: "DMW stops showing addresses that lead nowhere as
// clickable links". A term the model knows opens DMW's own term card; one it doesn't is plain, copyable text; an
// ordinary web page stays a link.
it("links a known term to DMW's term card, by its name", () => {
  const markup = render(`See ${NS}Person.`);
  expect(markup).toContain("data-workspace-link");
  expect(markup).toContain("Fictional person");
  expect(markup).not.toContain(`href="${NS}Person"`);
});

it("shows a term DMW doesn't know as plain text, not a link", () => {
  const markup = render(`Proposed: ${NS}ProposedTerm`);
  expect(markup).toContain(`${NS}ProposedTerm`);
  expect(markup).not.toMatch(/<a[^>]*ProposedTerm/u);
});

it("keeps an ordinary web page a link", () => {
  expect(render("Read https://example.invalid/docs/modelling-guide first.")).toContain('href="https://example.invalid/docs/modelling-guide"');
});
