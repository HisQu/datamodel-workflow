import React, { useCallback } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { MemoryRouter, useNavigate, useSearchParams } from "react-router-dom";
import OntologyViewerPage from "./OntologyViewerPage";
import { OntologyViewerFile } from "./types";
import { annotationLabelViewerUpdates } from "../../../utils/ontologyViewerNavigation";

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
    <button onClick={() => updateParams({
      ontology_viewer_version: null,
      ontology_file: null,
      ontology_entity_type: "classes",
      ontology_entity_iri: null,
      ontology_entity_label: `geo class ${(params.get("regest_version") || "v2.0.0").slice(1)}`,
      ontology_entity_none: null,
    })}>Open geo annotation</button>
    <button onClick={() => updateParams({
      ontology_viewer_version: null,
      ontology_file: null,
      ontology_entity_type: "classes",
      ontology_entity_iri: null,
      ontology_entity_label: "core class 2.0.0",
      ontology_entity_none: null,
    })}>Open core annotation</button>
    <button onClick={() => updateParams(annotationLabelViewerUpdates("Person", params.get("view") === "split"))}>
      Open Person span
    </button>
    <button onClick={() => updateParams(annotationLabelViewerUpdates("Ort", params.get("view") === "split"))}>
      Open Ort span
    </button>
    <OntologyViewerPage
      versionFromUrl={params.get("ontology_viewer_version") || ""}
      fileIdFromUrl={params.get("ontology_file")}
      displayModeFromUrl={params.get("ontology_display")}
      entityTypeFromUrl={params.get("ontology_entity_type")}
      selectedEntityIriFromUrl={params.get("ontology_entity_iri")}
      annotationLabelFromUrl={params.get("ontology_entity_label")}
      preferredVersionFromRegest={params.get("regest_version") || "v2.0.0"}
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
    return { success: true, version: `main_v${version}`, files: files(version).map((file) => ({
      ...file,
      model: {
        ...file.model,
        source: { ...file.model.source, version: `main_v${version}:${file.id}` },
      },
    })) };
  });
});

test("an annotation click in split view keeps the loaded viewer selection until lookup", () => {
  const updates = annotationLabelViewerUpdates("Ort", true);
  expect(updates).not.toHaveProperty("ontology_viewer_version");
  expect(updates).not.toHaveProperty("ontology_file");
  expect(updates).not.toHaveProperty("ontology_entity_iri");
  expect(updates.ontology_entity_label).toBe("Ort");
});

test("an annotation click changes the selected entity while the viewer is already open", async () => {
  render(<MemoryRouter initialEntries={[
    "?ontology_viewer_version=v1.0.0&ontology_file=core&ontology_entity_type=classes&ontology_entity_iri=https%3A%2F%2Fexample.org%2Fcore",
  ]}><ViewerRoute /></MemoryRouter>);
  expect(await screen.findByRole("heading", { name: "core class 1.0.0" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Open geo annotation" }));

  await waitFor(() => expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo"));
  expect(screen.getByRole("heading", { name: "geo class 2.0.0" })).toBeInTheDocument();
  const params = new URLSearchParams(screen.getByTestId("url").textContent!);
  expect(params.get("ontology_entity_iri")).toBe("https://example.org/geo");
  expect(params.has("ontology_entity_label")).toBe(false);
  expect(params.get("ontology_viewer_version")).toBe("v2.0.0");

  fireEvent.click(screen.getByRole("button", { name: "Open core annotation" }));
  await waitFor(() => expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("core"));
  expect(screen.getByRole("heading", { name: "core class 2.0.0" })).toBeInTheDocument();
  const nextParams = new URLSearchParams(screen.getByTestId("url").textContent!);
  expect(nextParams.get("ontology_entity_iri")).toBe("https://example.org/core");
  expect(nextParams.has("ontology_entity_label")).toBe(false);
});

test("a pending annotation resolves from the response fetched for its version", async () => {
  mockGet.mockImplementation(async (path: string) => {
    if (path.includes("/tags")) return {
      success: true,
      tags: [{ name: "v3.0.0", commit: "three" }, { name: "v2.0.0", commit: "two" }],
    };
    if (path.includes("/manifest")) return { success: true, files: [] };
    if (path.includes("v3.0.0")) return {
      success: true,
      version: "cached ontology snapshot",
      files: files("3.0.0").map((file) => ({
        ...file,
        model: { ...file.model, source: { ...file.model.source, version: "cached ontology snapshot" } },
      })),
    };
    return { success: true, version: "main_v1.0.0", files: files("1.0.0") };
  });

  render(<MemoryRouter initialEntries={[
    "?regest_version=v3.0.0&ontology_viewer_version=v1.0.0&ontology_file=core",
  ]}><ViewerRoute /></MemoryRouter>);
  expect(await screen.findByRole("heading", { name: "core class 1.0.0" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Open geo annotation" }));

  await waitFor(() => expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo"));
  const params = new URLSearchParams(screen.getByTestId("url").textContent!);
  expect(params.get("ontology_viewer_version")).toBe("v3.0.0");
  expect(params.get("ontology_entity_iri")).toBe("https://example.org/geo");
  expect(params.has("ontology_entity_label")).toBe(false);
});

test("Person and Ort spans repeatedly select their classes in the open split view", async () => {
  const rootIri = "http://www.w3.org/2002/07/owl#Thing";
  const personIri = "https://hisqu.de/fco#Person";
  const placeIri = "https://hisqu.de/fco#Place";
  const entity = (iri: string, label: string, parents: string[], children: string[]) => ({
    iri, type: "classes" as const, label: [{ value: label }], definition: [],
    parents, children, domain: [], range: [],
  });
  const baseFile = files("4.0.0")[0];
  const ontologyFile = {
    ...baseFile,
    id: "all",
    model: {
      ...baseFile.model,
      entitiesByType: {
        ...baseFile.model.entitiesByType,
        classes: [
          entity(rootIri, "owl:Thing", [], [personIri, placeIri]),
          entity(personIri, "Person", [rootIri], []),
          entity(placeIri, "Ort", [rootIri], []),
        ],
      },
    },
  };
  mockGet.mockImplementation(async (path: string) => {
    if (path.includes("/tags")) return { success: true, tags: [{ name: "v4.0.0", commit: "four" }] };
    if (path.includes("/manifest")) return { success: true, files: [] };
    return { success: true, version: "main_v4.0.0", files: [ontologyFile] };
  });

  render(<MemoryRouter initialEntries={[
    "?view=split&ontology_viewer_version=v4.0.0&ontology_file=all&ontology_entity_type=classes",
  ]}><ViewerRoute /></MemoryRouter>);
  expect(await screen.findByRole("heading", { name: "owl:Thing" })).toBeInTheDocument();

  for (const [label, iri] of [["Person", personIri], ["Ort", placeIri], ["Person", personIri]]) {
    fireEvent.click(screen.getByRole("button", { name: `Open ${label} span` }));
    await waitFor(() => {
      const params = new URLSearchParams(screen.getByTestId("url").textContent!);
      expect(params.get("ontology_entity_iri")).toBe(iri);
      expect(params.has("ontology_entity_label")).toBe(false);
      expect(params.get("ontology_viewer_version")).toBe("v4.0.0");
    });
    expect(screen.getByRole("heading", { name: label })).toBeInTheDocument();
  }
});

test("a shared URL restores the non-core file and selected class across remounts", async () => {
  const url = "?ontology_viewer_version=v2.0.0&ontology_file=geo&ontology_entity_type=classes&ontology_entity_iri=https%3A%2F%2Fexample.org%2Fgeo";
  const open = () => render(<MemoryRouter initialEntries={[url]}><ViewerRoute /></MemoryRouter>);
  const first = open();
  expect(await screen.findByRole("heading", { name: "geo class 2.0.0" })).toBeInTheDocument();
  expect(screen.getByLabelText("ontologyViewer.file")).toHaveValue("geo");
  first.unmount();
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
