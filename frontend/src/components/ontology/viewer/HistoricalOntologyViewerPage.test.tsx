import React, { useCallback } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { MemoryRouter, useNavigate, useSearchParams } from "react-router-dom";
import HistoricalOntologyViewerPage from "./HistoricalOntologyViewerPage";
import { OntologyViewerFile } from "./types";

jest.mock("react-router-dom", () => {
  global.TextEncoder = require("util").TextEncoder;
  global.TextDecoder = require("util").TextDecoder;
  // CRA's Jest resolver cannot resolve react-router-dom's react-router/dom export.
  // These public hooks and MemoryRouter are the same exports re-exported by it.
  return jest.requireActual("react-router");
});
const mockGet = jest.fn();
const mockApi = { get: mockGet };
jest.mock("../../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: jest.fn() }) }));
jest.mock("../../../ontologyBranch/OntologyBranchContext", () => ({
  DEFAULT_ONTOLOGY_BRANCH: "main",
  useOntologyBranch: () => ({ activeBranch: "main" }),
}));
jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("../TtlMonacoEditor", () => () => null);

function files(version: string): OntologyViewerFile[] {
  return ["core", "geo"].map((id) => ({
    id, label: id, filename: `${id}.ttl`, raw_path: id, processed_path: id, raw_ttl: "ttl",
    model: {
      source: { branch: "main", version, ttlSha256: id, classification: "explicit_normalized", warnings: [] },
      entitiesByType: {
        classes: [{
          iri: `https://example.org/${id}`, type: "classes", label: [{ value: `${id} class ${version}` }],
          definition: [], parents: [], children: [], domain: [], range: [],
        }],
        objectProperties: [], dataProperties: [], annotationProperties: [],
      },
    },
  }));
}

function ViewerRoute() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const updateParams = useCallback((updates: Record<string, string | null | undefined>) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      Object.entries(updates).forEach(([key, value]) => {
        if (value == null) next.delete(key);
        else next.set(key, value);
      });
      return next;
    }, { replace: true });
  }, [setParams]);
  return <>
    <output data-testid="url">{params.toString()}</output>
    <button onClick={() => navigate(-1)}>Back</button>
    <HistoricalOntologyViewerPage
      versionFromUrl={params.get("ontology_viewer_version") || ""}
      fileIdFromUrl={params.get("ontology_file")}
      displayModeFromUrl={params.get("ontology_display")}
      entityTypeFromUrl={params.get("ontology_entity_type")}
      selectedEntityIriFromUrl={params.get("ontology_entity_iri")}
      onViewerParamsChange={updateParams}
    />
  </>;
}

beforeEach(() => {
  HTMLElement.prototype.scrollIntoView = jest.fn();
  window.localStorage.clear();
  mockGet.mockReset();
  mockGet.mockImplementation(async (path: string) => {
    if (path.includes("/tags")) return { success: true, tags: [{ name: "v2.0.0", commit: "two" }] };
    if (path.includes("/manifest")) return { success: true, files: [] };
    const version = path.includes("v1.0.0") ? "1.0.0" : "2.0.0";
    return { success: true, files: files(version) };
  });
});

test("a shared URL restores the non-core file and selected class across remounts", async () => {
  const url = "?ontology_viewer_version=v2.0.0&ontology_file=geo&ontology_entity_type=classes&ontology_entity_iri=https%3A%2F%2Fexample.org%2Fgeo";
  const open = () => render(<MemoryRouter initialEntries={[url]}><ViewerRoute /></MemoryRouter>);
  const view = open();
  expect(await screen.findByRole("heading", { name: "geo class 2.0.0" })).toBeInTheDocument();
  expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo");
  view.unmount();
  open();
  expect(await screen.findByRole("heading", { name: "geo class 2.0.0" })).toBeInTheDocument();
  expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo");
});

test("file changes clear the entity and history restores file, class, and version together", async () => {
  render(<MemoryRouter initialEntries={[
    "?ontology_viewer_version=v1.0.0&ontology_file=geo&ontology_entity_type=classes&ontology_entity_iri=https%3A%2F%2Fexample.org%2Fgeo",
    "?ontology_viewer_version=v2.0.0&ontology_file=core&ontology_entity_type=classes&ontology_entity_iri=https%3A%2F%2Fexample.org%2Fcore",
  ]}><ViewerRoute /></MemoryRouter>);
  expect(await screen.findByRole("heading", { name: "core class 2.0.0" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("ontologyViewer.file"), { target: { value: "geo" } });
  await waitFor(() => expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo"));
  const params = new URLSearchParams(screen.getByTestId("url").textContent!);
  expect(params.get("ontology_file")).toBe("geo");
  expect(params.has("ontology_entity_iri")).toBe(false);
  expect(params.get("ontology_entity_type")).toBe("classes");
  expect(params.get("ontology_viewer_version")).toBe("v2.0.0");
  fireEvent.click(screen.getByRole("button", { name: "Back" }));
  expect(await screen.findByRole("heading", { name: "geo class 1.0.0" })).toBeInTheDocument();
  expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo");
});
