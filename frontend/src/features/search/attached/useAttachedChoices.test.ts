// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listOntologyTerms } from "../../../api/content/ontologyApi";
import { readAttachedChoices } from "../../../api/content/searchApi";
import { useAttachedChoices } from "./useAttachedChoices";

vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-b" }) }));
vi.mock("../../../api/content/searchApi", async (original) => ({
  ...(await original()),
  readAttachedChoices: vi.fn(),
}));
vi.mock("../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: vi.fn(),
}));

const ISSUER = "https://dmw.example.org/model#issuer";
const COMMIT = "c".repeat(40);
let host: HTMLDivElement;
let root: Root;

function Probe() {
  const { state } = useAttachedChoices("project-a");
  return createElement(
    "p",
    null,
    state.status === "loaded" ? state.value.facets.map((facet) => facet.name).join("|") : "",
  );
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  root = createRoot(host);
  vi.mocked(readAttachedChoices).mockResolvedValue({
    kinds: [],
    labels: [],
    statedDocuments: 0,
    terms: [{ term: ISSUER, documents: 1 }],
    termsNamedAt: { collectionId: "content-a", commit: COMMIT },
  });
  vi.mocked(listOntologyTerms).mockResolvedValue({
    terms: [
      {
        iri: ISSUER,
        kind: "object_property",
        labels: [{ text: "issuer of the charter", language: null }],
        definitions: [],
        parents: [],
        domain: [],
        range: [],
        module: `m@${"1".repeat(40)}`,
      },
    ],
    namespaces: [],
  } as unknown as Awaited<ReturnType<typeof listOntologyTerms>>);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
});

// Spec: PC-5 with Sol S1: a search bound to its own project (a run preparation's) names its terms
// in that project's data model, even while the project menu shows another one.
it("names the terms in the search's own project, not the selected one", async () => {
  await act(async () => {
    root.render(createElement(Probe));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(vi.mocked(listOntologyTerms).mock.calls.map(([projectId, commit]) => [projectId, commit])).toEqual([
    ["project-a", COMMIT],
  ]);
  expect(host.textContent).toBe("issuer of the charter");
});
