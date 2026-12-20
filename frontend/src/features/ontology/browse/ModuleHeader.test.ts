import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import ModuleHeader from "./ModuleHeader";

const MODULE: OntologyModule = {
  reference: "harbour@1",
  itemId: "harbour",
  name: "harbour.ttl",
  graph: "model",
  core: false,
  library: null,
  release: "0.2.0",
  upstream: null,
  missingImports: ["http://example.invalid/ships"],
  header: {
    iri: "http://example.invalid/harbour",
    versionIri: null,
    titles: [
      { text: "Harbour", language: "en" },
      { text: "Hafen", language: "de" },
    ],
    descriptions: [],
    imports: ["http://example.invalid/basis", "http://example.invalid/ships"],
    licence: "CC BY 4.0",
  },
};

// Spec: F29 (orchestrator, 10 Dec) and F77 ("one header with the title and its source"): the chosen module shows what
// its ontology says of itself, in the reader's language, and which of its imports the version does not hold.
describe("the chosen module's ontology header", () => {
  it("names the ontology in the reader's language and marks only the imports the version does not hold", async () => {
    await i18n.changeLanguage("de");
    const text = renderToStaticMarkup(createElement(ModuleHeader, { module: MODULE })).replace(/<[^>]+>/g, "");

    expect(text).toContain("Hafen");
    expect(text).not.toContain("Harbour");
    expect(text).toContain("CC BY 4.0");
    expect(text).toContain("http://example.invalid/basis,");
    expect(text).toContain("http://example.invalid/ships (nicht enthalten)");
  });

  it("shows nothing for a module that declares no single ontology", () => {
    expect(renderToStaticMarkup(createElement(ModuleHeader, { module: { ...MODULE, header: null } }))).toBe("");
  });
});
