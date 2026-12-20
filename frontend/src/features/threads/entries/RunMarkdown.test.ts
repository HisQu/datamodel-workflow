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
const card: TermCard = {
  iri: `${NS}Person`,
  kind: "class",
  labels: [{ text: "Fictional person", language: "en" }],
  definitions: [],
  parents: [],
  domain: [],
  range: [],
  module: "core@a",
  deprecated: false,
  replacedBy: [],
};
const founding: TermCard = { ...card, iri: `${NS}Gründung`, labels: [{ text: "Fictional founding", language: "en" }] };
/** What the term-card lookup gives for the Run's version: its cards, `null` where they can't be read, absent while loading. */
const lookup: { state: "loaded" | "loading" | "failed" } = vi.hoisted(() => ({ state: "loaded" }));
vi.mock("../../ontology", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTermCardsByCommit: () =>
    lookup.state === "loading"
      ? new Map()
      : new Map([
          [
            COMMIT,
            lookup.state === "failed"
              ? null
              : new Map([
                  [card.iri, card],
                  [founding.iri, founding],
                ]),
          ],
        ]),
  // The namespaces the model's modules declare: a project's own extension with no term yet, written two ways.
  declaredNamespaces: () =>
    new Set(["https://example.invalid/unregistered-extension#", "http://www.example.invalid/unregistered-extension#"]),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, title }: { children: unknown; title?: string }) =>
    createElement("a", { "data-workspace-link": "", title }, children as never),
}));

beforeEach(async () => {
  lookup.state = "loaded";
  await i18n.changeLanguage("en");
});

const thread = {
  overview: { projectId: "fictional-project", bindings: { content_version: `content@${COMMIT}` } },
} as unknown as ThreadContextValue;
const render = (content: string) =>
  renderToStaticMarkup(
    createElement(
      MemoryRouter,
      null,
      createElement(ThreadContext.Provider, { value: thread }, createElement(RunMarkdown, { content })),
    ),
  );

// Spec: Johannes, 4 Nov 15:59/16:00, the grilling's recommendation: "DMW stops showing addresses that lead nowhere as
// clickable links". A term the model knows opens DMW's own term card; one it doesn't is plain, copyable text; an
// ordinary web page stays a link.
it("links a known term to DMW's term card, by its name", () => {
  const markup = render(`See ${NS}Person.`);
  expect(markup).toContain("data-workspace-link");
  expect(markup).toContain("Fictional person");
  expect(markup).not.toContain(`href="${NS}Person"`);
  // links a known term with a non-ASCII name to its card.
  {
    const markup = render(`See ${NS}Gründung.`);
    expect(markup).toContain("data-workspace-link");
    expect(markup).toContain("Fictional founding");
  }
});

it("shows a term DMW doesn't know as plain text, not a link", () => {
  const markup = render(`Proposed: ${NS}ProposedTerm`);
  expect(markup).toContain(`${NS}ProposedTerm`);
  expect(markup).not.toMatch(/<a[^>]*ProposedTerm/u);
  // The orchestrator's b89 decision (19:10): Johannes's case is a project's own extension namespace with no term yet;
  // once the model declares it, an address there that isn't a known term is plain text, as the agent wrote it.
  // shows an unknown address in a declared namespace with no term yet as plain text.
  {
    const markup = render("Proposed: https://example.invalid/unregistered-extension#ProposedTerm");
    expect(markup).toContain("https://example.invalid/unregistered-extension#ProposedTerm");
    expect(markup).not.toMatch(/<a[^>]*unregistered-extension/u);
  }
});

// Sol round 2 (S5): the Markdown parser rewrites a bare address (non-ASCII percent-encoded, `www.` given `http://`);
// it is still the address the agent wrote, read in the namespace it was written in, and shown as written.
it.each([
  ["a non-ASCII address", "https://example.invalid/unregistered-extension#Gründung", "Gründung"],
  ["a www address", "www.example.invalid/unregistered-extension#Proposed", "www.example.invalid"],
  // Sol round 3: both rewrites at once.
  ["a www address with a non-ASCII name", "www.example.invalid/unregistered-extension#Gründung", "Gründung"],
])("shows %s in a declared namespace as plain text", (_, address, shown) => {
  const markup = render(`Proposed: ${address}`);
  expect(markup).toContain(shown);
  expect(markup).not.toMatch(/<a[^>]*example\.invalid/u);
});

// The relaxation's point: a bare address outside the model's namespaces is a link again, a mail address too.
const modellingGuide = /href="https:\/\/example\.invalid\/docs\/modelling-guide"/u;
it.each([
  ["Write to https://example.invalid/another-site#section.", /<a[^>]*example\.invalid/u],
  ["Write to nobody@example.invalid.", /<a[^>]*example\.invalid/u],
  // A web page, bare or written with its own words.
  ["Read [the modelling guide](https://example.invalid/docs/modelling-guide) first.", modellingGuide],
  ["Read https://example.invalid/docs/modelling-guide first.", modellingGuide],
])("keeps a link in %j a link", (markdown, link) => {
  expect(render(markdown)).toMatch(link);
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
it.each(["loading", "failed"] as const)(
  "shows no live link while the model is %s, but keeps a heading's anchor",
  (state) => {
    lookup.state = state;
    const markup = render(`## Terms\n\nSee ${NS}Person and https://example.invalid/docs/modelling-guide.`);
    expect(markup).not.toMatch(/<a[^>]*example\.invalid/u);
    expect(markup).toContain(`${NS}Person`);
    expect(markup).toContain('href="#terms"');
  },
);
