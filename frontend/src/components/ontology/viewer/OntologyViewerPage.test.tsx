import React from "react";
import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import OntologyViewerPage from "./OntologyViewerPage";
import { CoreOntologyPreviewData, useCoreOntologyPreview } from "./useCoreOntologyPreview";
import mockEn from "../../../i18n/locales/en/common.json";

let mockSearch = "";
let mockFetchJSON = jest.fn();
jest.mock("react-router-dom", () => ({ useLocation: () => ({ search: mockSearch }) }));
jest.mock("../../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string, options: Record<string, unknown> = {}) => {
    const value = key.split(".").reduce((result: any, part) => result?.[part], mockEn);
    return String(value || key).replace(/\{\{(\w+)\}\}/g, (_, name) => String(options[name] ?? ""));
  } }),
}));
jest.mock("./HistoricalOntologyViewerPage", () => ({
  __esModule: true,
  default: ({ versionFromUrl }: { versionFromUrl: string }) => <div data-testid="historical">{versionFromUrl}</div>,
}));
jest.mock("./OntologyViewer", () => ({
  __esModule: true,
  default: ({ sourceLabel, rawTtl, rawEditable }: { sourceLabel: string; rawTtl: string; rawEditable: boolean }) => (
    <div data-testid="viewer" data-editable={String(rawEditable)}>
      <span>{sourceLabel}</span><pre>{rawTtl}</pre>
    </div>
  ),
}));

const model = {
  source: { branch: "core", version: "commit", ttlSha256: "hash", classification: "explicit_normalized" as const, warnings: [] },
  entitiesByType: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
};
const data: CoreOntologyPreviewData = {
  success: true,
  enabled: true,
  repository: "HisQu/Ontology-Development",
  commit_sha: "ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4",
  manifest_sha256: "manifest",
  modules: ["fco", "fco_extraction", "rgo_core", "rgo_bibliography", "rgo_events", "rgo_geo"].map((id) => ({
    id, path: `src/ontology/${id}.ttl`, ttl_sha256: id, raw_ttl: `original ${id}`, model,
  })),
  model,
  raw_ttl: "derived combined Turtle",
  warnings: ["External imports are not loaded."],
};
const params = {
  versionFromUrl: "",
  displayModeFromUrl: null,
  entityTypeFromUrl: null,
  selectedEntityIriFromUrl: null,
  onViewerParamsChange: jest.fn(),
};

beforeEach(() => {
  mockSearch = "";
  mockFetchJSON = jest.fn().mockResolvedValue(data);
  params.onViewerParamsChange.mockClear();
});

test("defaults to configured Core and labels the combined read-only source", async () => {
  render(<OntologyViewerPage {...params} />);
  const viewer = await screen.findByTestId("viewer");
  expect(viewer.getAttribute("data-editable")).toBe("false");
  expect(viewer.textContent).toContain("Core commit ebb982a48ba0");
  expect(viewer.textContent).toContain("Combined overview (derived Turtle)");
  expect(screen.getByText(/All 6 Core source modules are loaded/)).toBeTruthy();
  expect(screen.queryByTestId("historical")).toBeNull();
  expect(mockFetchJSON).toHaveBeenCalledTimes(1);
});

test("module selection shows the exact module source and clears entity selection", async () => {
  const view = render(<OntologyViewerPage {...params} />);
  await screen.findByTestId("viewer");
  fireEvent.change(screen.getByLabelText("Module"), { target: { value: "fco" } });
  expect(params.onViewerParamsChange).toHaveBeenCalledWith({
    ontology_source: "core", ontology_core_module: "fco", ontology_entity_iri: null,
  });
  mockSearch = "?ontology_source=core&ontology_core_module=fco";
  view.rerender(<OntologyViewerPage {...params} />);
  expect(screen.getByTestId("viewer").textContent).toContain("src/ontology/fco.ttl");
  expect(screen.getByText("original fco")).toBeTruthy();
  expect(screen.queryByText("derived combined Turtle")).toBeNull();
  expect(mockFetchJSON).toHaveBeenCalledTimes(1);
});

test("historical version links remain historical and the selector can return to Core", async () => {
  mockSearch = "?ontology_viewer_version=v1.17.1";
  const historicalParams = { ...params, versionFromUrl: "v1.17.1" };
  const view = render(<OntologyViewerPage {...historicalParams} />);
  expect(mockFetchJSON).not.toHaveBeenCalled();
  expect(screen.getByTestId("historical").textContent).toBe("v1.17.1");
  fireEvent.change(screen.getByLabelText("Ontology source"), { target: { value: "core" } });
  expect(params.onViewerParamsChange).toHaveBeenCalledWith({
    ontology_source: "core", ontology_core_module: null, ontology_entity_iri: null,
  });
  mockSearch += "&ontology_source=core";
  view.rerender(<OntologyViewerPage {...historicalParams} />);
  await screen.findByTestId("viewer");
  expect(mockFetchJSON).toHaveBeenCalledTimes(1);
  expect(screen.queryByTestId("historical")).toBeNull();
  fireEvent.change(screen.getByLabelText("Ontology source"), { target: { value: "historical" } });
  expect(params.onViewerParamsChange).toHaveBeenLastCalledWith({
    ontology_source: "historical", ontology_core_module: null, ontology_entity_iri: null,
  });
});

test("disabled Core leaves the historical viewer available", async () => {
  mockFetchJSON.mockResolvedValue({ success: true, enabled: false });
  render(<OntologyViewerPage {...params} />);
  await screen.findByTestId("historical");
  expect(screen.queryByLabelText("Ontology source")).toBeNull();
});

test("failed Core fetch is explicit and retry succeeds without selecting historical data", async () => {
  mockFetchJSON.mockRejectedValueOnce(new Error("Core module fco could not be read."));
  render(<OntologyViewerPage {...params} />);
  await screen.findByText("Core module fco could not be read.");
  expect(screen.queryByTestId("historical")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await screen.findByTestId("viewer");
  expect(mockFetchJSON).toHaveBeenCalledTimes(2);
});

test("an unknown module link does not silently display a different module", async () => {
  mockSearch = "?ontology_source=core&ontology_core_module=removed";
  render(<OntologyViewerPage {...params} />);
  await screen.findByText("Module removed is not available at this commit. Choose one from the list.");
  expect(screen.queryByTestId("viewer")).toBeNull();
});

test("a late response from an obsolete authenticated client cannot replace the current result", async () => {
  let resolveOld!: (value: CoreOntologyPreviewData) => void;
  mockFetchJSON = jest.fn().mockReturnValue(new Promise((resolve) => { resolveOld = resolve; }));
  const oldFetch = mockFetchJSON;
  const view = renderHook(() => useCoreOntologyPreview());
  mockFetchJSON = jest.fn().mockResolvedValue({ success: true, enabled: false });
  view.rerender();
  await waitFor(() => expect(view.result.current.state.status).toBe("disabled"));
  await act(async () => resolveOld(data));
  expect(view.result.current.state.status).toBe("disabled");
  expect(oldFetch.mock.calls[0][1].signal.aborted).toBe(true);
});
