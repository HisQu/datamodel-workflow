import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { allowing } from "../../../api/access/decisionFixtures";
import type { OntologyModule, TermDetails } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import { ProjectContext, type ProjectContextValue } from "../../../projects/projectContext";
import { TermDetailsView } from "./TermDetailCard";

vi.mock("../../../shell/workspace", async (original) => ({
  ...(await original()),
  useWorkspace: () => ({ split: { isOpen: true, open: vi.fn() } }),
}));

const OWN: OntologyModule = {
  reference: "own@1",
  itemId: "own",
  name: "Fictional draft",
  graph: "model",
  core: false,
  library: null,
  release: null,
  upstream: null,
  missingImports: [],
  header: null,
};
const BASIS: OntologyModule = {
  reference: "basis@1",
  itemId: "basis",
  name: "Fictional basis",
  graph: "process",
  core: true,
  library: { projectId: "fictional-library", version: "library-content@1" },
  release: null,
  upstream: null,
  missingImports: [],
  header: null,
};

const details = (declaredIn: readonly string[], labelIn: readonly string[] = declaredIn): TermDetails => ({
  version: "content@1",
  term: {
    iri: "https://example.invalid/fictional#Letter",
    kind: "class",
    labels: [{ text: "Letter", language: "en" }],
    definitions: [],
    parents: [],
    domain: [],
    range: [],
    module: declaredIn[0] ?? "",
    deprecated: false,
    replacedBy: [],
  },
  declaredIn,
  labels: [
    {
      predicate: "http://www.w3.org/2000/01/rdf-schema#label",
      text: "Letter",
      language: "en",
      datatype: null,
      modules: labelIn,
    },
  ],
  definitions: [],
  children: [],
  restrictions: [],
  turtle: "@prefix ex: <https://example.invalid/fictional#> . ex:Letter a <http://www.w3.org/2002/07/owl#Class> .",
  usage: [],
});

const projects = {
  projects: { status: "loaded", value: [] },
  selectedProjectId: "fictional",
  selectedProject: {
    status: "loaded",
    value: {
      project: { projectId: "fictional", name: "Fictional", installationOwned: false, basis: null },
      decisions: allowing(["propose_change"], "fictional"),
    },
  },
  mayChoose: () => true,
  reloadProjects: () => undefined,
  refreshSelectedProject: () => undefined,
} as const satisfies ProjectContextValue;

function shown(declaredIn: readonly string[], labelIn: readonly string[] = declaredIn): string {
  const lookup = { entitiesByIri: new Map(), entityTypeByIri: new Map(), onSelectRelatedEntity: () => undefined };
  const view = createElement(TermDetailsView, {
    projectId: "fictional",
    details: details(declaredIn, labelIn),
    canPropose: true,
    knownIris: [],
    modules: [OWN, BASIS],
    lookup,
    editStep: "beforeThread",
  });
  return renderToStaticMarkup(
    withWorkspace(createElement(MemoryRouter, null, createElement(ProjectContext.Provider, { value: projects }, view))),
  );
}

/** The in-place edit of a label (F96), by its accessible name. */
const EDIT_LABEL = 'aria-label="Edit Label"';

describe("a term's details on the Data model page (D-08, H-09)", () => {
  beforeAll(async () => {
    await i18n.changeLanguage("en");
  });

  // Spec: PK-8 label half / IM-RULES P-C: the label leads; the exact IRI and Turtle are details on demand.
  it("keeps the IRI and Turtle behind closed disclosures", () => {
    const markup = shown(["own@1"]);
    const visible = markup.replace(/<details\b[\s\S]*?<\/details>/gu, "").replace(/<[^>]+>/gu, " ");
    expect(visible).toContain("Letter");
    expect(visible).not.toContain("https://example.invalid/fictional#Letter");
    expect(visible).not.toContain("@prefix");
    expect(markup).toContain("https://example.invalid/fictional#Letter");
    expect(markup).toContain("@prefix");
  });

  it("offer edits for a term one of the project's own modules declares", () => {
    const markup = shown(["own@1", "basis@1"]);
    expect(markup).toContain("Add label");
    expect(markup).toContain(EDIT_LABEL);
  });

  it("are read-only for a term only an inherited module declares, such as the DMW basis's", () => {
    // An edit would patch a module the project does not hold, and be refused.
    expect(shown(["basis@1"])).not.toContain("Add label");
  });

  it("offer no edit of a statement only an inherited module holds, on a term of its own (Sol r2)", () => {
    const markup = shown(["own@1", "basis@1"], ["basis@1"]);
    expect(markup).toContain("Add label");
    expect(markup).not.toContain(EDIT_LABEL);
  });
});
