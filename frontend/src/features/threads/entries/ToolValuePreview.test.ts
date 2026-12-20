import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";
import type { ToolValueOutput } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ToolValuePreview } from "./ToolTurnEntries";

vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({ threadId: "fictional-run", overview: { bindings: { content_version: "project@model" } } }),
}));
const documentName = vi.hoisted((): { value: string | null } => ({ value: "Charter 7" }));
vi.mock("../../sources/document/useSourceDocument", () => ({ useDocumentName: () => documentName.value }));

beforeEach(async () => {
  await i18n.changeLanguage("en");
});
const shown = (value_kind: ToolValueOutput["value_kind"], value: unknown) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ToolValuePreview, {
          output: { output_kind: "value", value_kind, value, digest: "fictional" },
        }),
      ),
    ),
  )
    .replace(/<[^>]+>/gu, " ")
    .replace(/\s+/gu, " ");

// Spec: RL-4: prepared text units name the document, retaining their text and segment, without raw references.
it.each(["Charter 7", null])(
  "names the prepared entry while its document name is %s instead of prefixing it with its ID",
  (name) => {
    documentName.value = name;
    const text = shown("text_units", [
      {
        unit: "0d0c0000-0000-4000-8000-000000000001@0123456789012345678901234567890123456789#body.1",
        text: "Fictional entry expanded",
      },
    ]);
    expect(text).toContain(name ?? "Document");
    expect(text).toContain("Fictional entry expanded");
    expect(text).not.toContain("0d0c0000");
    expect(text).not.toContain("@012345");
  },
);

// Spec: Johannes, 4 Nov 11:56, on a slice tool's output: "Some parts like these would be better collapsable because
// they seem a buit convoluted". A long text output folds to its first line, the rest one click away; a short one stays open.
const markupOf = (value: string) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ToolValuePreview, {
          output: { output_kind: "value", value_kind: "text", value, digest: "fictional" },
        }),
      ),
    ),
  );

it("folds a long text output to its first line", () => {
  const slice = [
    "Ontology slice: 53 terms, about 3197 tokens.",
    "Anchors: what the entry names",
    "Fictional Role · class",
    "Fictional Event · class",
    "Structure: their parents",
  ].join("\n");
  const markup = markupOf(slice);
  const summary = /<summary[^>]*>(.*?)<\/summary>/su.exec(markup)?.[1] ?? "";
  expect(summary).toContain("Ontology slice: 53 terms, about 3197 tokens.");
  expect(summary).not.toContain("Anchors");
  expect(markup.slice(markup.indexOf("</summary>"))).toContain("Fictional Event · class");
  expect(markup).not.toMatch(/<details[^>]* open/u);
  // leaves a short text output open.
  {
    const markup = markupOf("Picked 3 terms.\nAll anchored.");
    expect(markup).not.toContain("<details");
    expect(markup).toContain("Picked 3 terms.");
  }
});

// Spec: document-view.md I1 and I4: once Documents reads natively, a page a tool recorded opens only from its Run, from the
// output entry that names it, in its own sandboxed tab; a step's summary without that entry names it.
it("opens a recorded page from its output entry and names it where no entry is known", () => {
  const output = {
    output_kind: "value",
    value_kind: "html_page",
    value: { title: "Fictional entry page" },
    digest: "fictional",
  } as const;
  const markup = (entry?: number) =>
    renderToStaticMarkup(
      withWorkspace(createElement(MemoryRouter, null, createElement(ToolValuePreview, { output, entry }))),
    );
  const link = /<a [^>]*href="([^"]+)"[^>]*target="_blank"[^>]*>Fictional entry page<\/a>/u.exec(markup(7));
  expect(link?.[1]).toMatch(/\/threads\/fictional-run\/entries\/7\/html-page$/u);
  expect(markup()).toContain("Fictional entry page");
  expect(markup()).not.toContain("<a ");
  // A fork's inherited entry: the page is its parent's, stored with the parent's entry.
  const inherited = renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ToolValuePreview, { output, entry: 7, entryThread: "fictional-parent" }),
      ),
    ),
  );
  expect(inherited).toMatch(/href="[^"]*\/threads\/fictional-parent\/entries\/7\/html-page"/u);
});
