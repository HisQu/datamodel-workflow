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
  renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ToolValuePreview, {
    output: { output_kind: "tool_value", value_kind, value, digest: "fictional" },
  }))).replace(/<[^>]+>/gu, " ").replace(/\s+/gu, " ");

// Spec: RL-4: prepared text units name the document, retaining their text and segment, without raw references.
it.each(["Charter 7", null])("names the prepared entry while its document name is %s instead of prefixing it with its ID", (name) => {
  documentName.value = name;
  const text = shown("text_units", [{ unit: "0d0c0000-0000-4000-8000-000000000001@0123456789012345678901234567890123456789#body.1", text: "Fictional entry expanded" }]);
  expect(text).toContain(name ?? "Document");
  expect(text).toContain("Fictional entry expanded");
  expect(text).not.toContain("0d0c0000");
  expect(text).not.toContain("@012345");
});

