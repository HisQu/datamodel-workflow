import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";
import type { ToolValueOutput } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ToolValuePreview } from "./ToolTurnEntries";

vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ overview: { bindings: { content_version: "project@model" } } }) }));
const documentName = vi.hoisted((): { value: string | null } => ({ value: "Charter 7" }));
vi.mock("../../sources/document/useSourceDocument", () => ({ useDocumentName: () => documentName.value }));

beforeEach(async () => { await i18n.changeLanguage("en"); });
const shown = (value_kind: ToolValueOutput["value_kind"], value: unknown) =>
  renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, createElement(ToolValuePreview, {
    output: { output_kind: "value", value_kind, value, digest: "fictional" },
  })))).replace(/<[^>]+>/gu, " ").replace(/\s+/gu, " ");

// Spec: RL-4: prepared text units name the document, retaining their text and segment, without raw references.
it.each(["Charter 7", null])("names the prepared entry while its document name is %s instead of prefixing it with its ID", (name) => {
  documentName.value = name;
  const text = shown("text_units", [{ unit: "0d0c0000-0000-4000-8000-000000000001@0123456789012345678901234567890123456789#body.1", text: "Fictional entry expanded" }]);
  expect(text).toContain(name ?? "Document");
  expect(text).toContain("Fictional entry expanded");
  expect(text).not.toContain("0d0c0000");
  expect(text).not.toContain("@012345");
});

// Spec: Johannes, 4 Nov 11:56, on a slice tool's output: "Some parts like these would be better collapsable because
// they seem a buit convoluted". A long text output folds to its first line, the rest one click away; a short one stays open.
const markupOf = (value: string) =>
  renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, createElement(ToolValuePreview, {
    output: { output_kind: "value", value_kind: "text", value, digest: "fictional" },
  }))));

it("folds a long text output to its first line", () => {
  const slice = ["Ontology slice: 53 terms, about 3197 tokens.", "Anchors: what the entry names", "Fictional Role · class", "Fictional Event · class", "Structure: their parents"].join("\n");
  const markup = markupOf(slice);
  const summary = /<summary[^>]*>(.*?)<\/summary>/su.exec(markup)?.[1] ?? "";
  expect(summary).toContain("Ontology slice: 53 terms, about 3197 tokens.");
  expect(summary).not.toContain("Anchors");
  expect(markup.slice(markup.indexOf("</summary>"))).toContain("Fictional Event · class");
  expect(markup).not.toMatch(/<details[^>]* open/u);
});

it("leaves a short text output open", () => {
  const markup = markupOf("Picked 3 terms.\nAll anchored.");
  expect(markup).not.toContain("<details");
  expect(markup).toContain("Picked 3 terms.");
});

