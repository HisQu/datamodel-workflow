import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { ToolValueBody } from "./ToolTurnEntries";

vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({ overview: { bindings: { content_version: "project@model" } } }),
}));
vi.mock("../../ontology/terms/termNames", () => ({
  useProjectTermCards: () => null,
  termName: () => "Catalogue benefice",
}));
beforeEach(async () => {
  await i18n.changeLanguage("en");
});

// Spec: PK-8 label half: a term result shows the label it came with, else the term's name in the Thread's data model; the exact IRI stays only behind the output's Details.
it.each([
  { label: null, shown: "Catalogue benefice", absent: "Recorded benefice" },
  { label: "Recorded benefice", shown: "Recorded benefice", absent: "Catalogue benefice" },
])("names a term result $shown without printing its IRI", ({ label, shown, absent }) => {
  const iri = "https://example.invalid/model#Benefice";
  const markup = renderToStaticMarkup(
    createElement(
      MemoryRouter,
      null,
      createElement(ToolValueBody, {
        part: "matches",
        output: {
          output_kind: "value",
          value_kind: "item_refs",
          digest: "fictional",
          value: [{ ref: iri, score: 0.8, label, refers_to: "term" }],
        },
      }),
    ),
  );
  const visible = markup.replace(/<details\b[\s\S]*?<\/details>/gu, "").replace(/<[^>]+>/gu, " ");
  expect(visible).toContain(shown);
  expect(visible).not.toContain(absent);
  expect(visible).not.toContain("https://");
  expect(markup).toContain(iri);
});
