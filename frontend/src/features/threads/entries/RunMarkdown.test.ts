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
const founding: TermCard = { ...card, iri: `${NS}Gründung`, labels: [{ text: "Fictional founding", language: "en" }] };
/** What the term-card lookup gives for the Run's version: its cards, `null` where they can't be read, absent while loading. */
const lookup: { state: "loaded" | "loading" | "failed" } = vi.hoisted(() => ({ state: "loaded" }));
vi.mock("../../ontology", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTermCardsByCommit: () => (lookup.state === "loading" ? new Map() : new Map([[COMMIT, lookup.state === "failed" ? null : new Map([[card.iri, card], [founding.iri, founding]])]])),
}));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children, title }: { children: unknown; title?: string }) => createElement("a", { "data-workspace-link": "", title }, children as never) }));

beforeEach(async () => {
  lookup.state = "loaded";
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

// The orchestrator's decision of 4 Nov 16:21 (option 2, built provisionally): Johannes's case is an extension
// namespace no model data declares; an address the agent wrote bare that isn't a known term is plain text.
it("shows a bare address that isn't a known term as plain text, in an undeclared namespace too", () => {
  const markup = render("Proposed: https://example.invalid/unregistered-extension#ProposedTerm");
  expect(markup).toContain("https://example.invalid/unregistered-extension#ProposedTerm");
  expect(markup).not.toMatch(/<a[^>]*unregistered-extension/u);
});

// Sol round 2 (S5): the Markdown parser rewrites a bare address (non-ASCII percent-encoded, `www.` given `http://`, a
// mail address `mailto:`); it is still the address the agent wrote bare, and a known term is still known.
it.each([
  ["a non-ASCII address", "https://example.invalid/unregistered-extension#Gründung", "Gründung"],
  ["a www address", "www.example.invalid/unregistered-extension#Proposed", "www.example.invalid"],
  ["a mail address", "nobody@example.invalid", "nobody@example.invalid"],
  // Sol round 3: both rewrites at once.
  ["a www address with a non-ASCII name", "www.example.invalid/unregistered-extension#Gründung", "Gründung"],
])("shows %s written bare as plain text", (_, address, shown) => {
  const markup = render(`Proposed: ${address}`);
  expect(markup).toContain(shown);
  expect(markup).not.toMatch(/<a[^>]*example\.invalid/u);
});

it("links a known term with a non-ASCII name to its card", () => {
  const markup = render(`See ${NS}Gründung.`);
  expect(markup).toContain("data-workspace-link");
  expect(markup).toContain("Fictional founding");
});

// The named cost of option 2: a bare docs address loses its click; written with its own words, a page stays a link.
it("keeps a web page written with its own words a link, and a bare one as text", () => {
  expect(render("Read [the modelling guide](https://example.invalid/docs/modelling-guide) first.")).toContain('href="https://example.invalid/docs/modelling-guide"');
  expect(render("Read https://example.invalid/docs/modelling-guide first.")).not.toMatch(/<a[^>]*modelling-guide/u);
});

// Sol round 1 (S3): the words a link was written with stay, around DMW's own term card.
it("keeps the words a link to a known term was written with", () => {
  const markup = render(`[a fictional **mention**](${NS}Person)`);
  expect(markup).toContain("data-workspace-link");
  expect(markup).toContain("<strong>mention</strong>");
});

// Sol round 1 (S4): a link to an address DMW can't vouch for keeps its words, and the address stays there to copy.
it("keeps the words and the address of a link DMW can't vouch for, neither as a link", () => {
  const markup = render(`[proposed category](${NS}ProposedTerm)`);
  expect(markup).toContain("proposed category");
  expect(markup).toContain(`${NS}ProposedTerm`);
  expect(markup).not.toMatch(/<a[^>]*ProposedTerm/u);
});

// Sol round 1 (S2): no address becomes a live link before the model says what it is, or when it can't be read; a
// heading's own anchor stays.
it.each(["loading", "failed"] as const)("shows no live link while the model is %s, but keeps a heading's anchor", (state) => {
  lookup.state = state;
  const markup = render(`## Terms\n\nSee ${NS}Person and https://example.invalid/docs/modelling-guide.`);
  expect(markup).not.toMatch(/<a[^>]*example\.invalid/u);
  expect(markup).toContain(`${NS}Person`);
  expect(markup).toContain('href="#terms"');
});
