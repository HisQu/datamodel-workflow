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
  default: ({ versionFromUrl, annotationLabelFromUrl, noEntitySelectedFromUrl }: {
    versionFromUrl: string; annotationLabelFromUrl?: string | null; noEntitySelectedFromUrl?: boolean;
  }) => <div data-testid="historical" data-label={annotationLabelFromUrl}
    data-no-selection={String(noEntitySelectedFromUrl)}>{versionFromUrl}</div>,
}));
jest.mock("./OntologyViewer", () => ({
  __esModule: true,
  default: ({ sourceLabel, rawTtl, rawEditable, storageScope }: {
    sourceLabel: string; rawTtl: string; rawEditable: boolean; storageScope: string;
  }) => (
    <div data-testid="viewer" data-editable={String(rawEditable)} data-storage-scope={storageScope}>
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
  closure_sha256: "a".repeat(64),
  freshness: "verified",
  modules: ["fco", "fco_extraction", "rgo_core", "rgo_bibliography", "rgo_events", "rgo_geo"].map((id) => ({
    id, repository: "HisQu/Ontology-Development", path: `src/ontology/${id}.ttl`,
    ontology_iri: `https://example.org/${id}`,
    commit_sha: "ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4", ttl_sha256: id,
    source_role: id === "rgo_geo" ? "imported" : "owned", read_only: true,
  })),
  selected: { module_id: "combined", model, raw_ttl: "derived combined Turtle" },
};
const moduleData: CoreOntologyPreviewData = {
  ...data, selected: { module_id: "fco", model, raw_ttl: "original fco" },
};
const params = {
  versionFromUrl: "",
  displayModeFromUrl: null,
  entityTypeFromUrl: null,
  selectedEntityIriFromUrl: null,
  fileIdFromUrl: null,
  onViewerParamsChange: jest.fn(),
};

beforeEach(() => {
  mockSearch = "";
  mockFetchJSON = jest.fn().mockImplementation((input: RequestInfo | URL) =>
    Promise.resolve(String(input).includes("module_id=fco") ? moduleData : data));
  params.onViewerParamsChange.mockClear();
});

test("defaults to configured Core and labels the combined read-only source", async () => {
  render(<OntologyViewerPage {...params} />);
  const viewer = await screen.findByTestId("viewer");
  expect(viewer.getAttribute("data-editable")).toBe("false");
  expect(viewer.textContent).toContain("Core closure aaaaaaaaaaaa");
  expect(viewer.textContent).toContain("Combined overview (derived Turtle)");
  expect(screen.getByText(/Read-only snapshot/)).toBeTruthy();
  expect(screen.queryByTestId("historical")).toBeNull();
  expect(mockFetchJSON).toHaveBeenCalledTimes(1);
  expect(String(mockFetchJSON.mock.calls[0][0])).toContain("module_id=combined");
  expect(String(mockFetchJSON.mock.calls[0][0])).not.toContain("closure_sha256");
  expect(viewer.getAttribute("data-storage-scope")).toBe(`ontologyViewer:core:${data.closure_sha256}:combined`);
});

test("an incoming annotation lookup opens the historical viewer without fetching unrelated Core data", () => {
  mockSearch = "?ontology_entity_label=Person";
  const view = render(<OntologyViewerPage {...params} />);
  expect(screen.getByTestId("historical").getAttribute("data-label")).toBe("Person");
  expect(mockFetchJSON).not.toHaveBeenCalled();
  mockSearch = "?ontology_entity_none=true";
  view.rerender(<OntologyViewerPage {...params} />);
  expect(screen.getByTestId("historical").getAttribute("data-no-selection")).toBe("true");
  expect(mockFetchJSON).not.toHaveBeenCalled();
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
  await screen.findByText("original fco");
  expect(screen.getByTestId("viewer").textContent).toContain("Module commit ebb982a48ba0");
  expect(screen.getByTestId("viewer").textContent).toContain("src/ontology/fco.ttl");
  expect(screen.queryByText("derived combined Turtle")).toBeNull();
  expect(mockFetchJSON).toHaveBeenCalledTimes(2);
  expect(String(mockFetchJSON.mock.calls[1][0])).toContain(`closure_sha256=${data.closure_sha256}`);
  expect(screen.getByTestId("viewer").getAttribute("data-storage-scope"))
    .toBe(`ontologyViewer:core:${data.closure_sha256}:fco`);
});

test("an imported module remains a read-only exact source", async () => {
  mockSearch = "?ontology_source=core&ontology_core_module=rgo_geo";
  mockFetchJSON.mockResolvedValueOnce({
    ...data, selected: { module_id: "rgo_geo", model, raw_ttl: "imported rgo_geo" },
  });
  render(<OntologyViewerPage {...params} />);
  const viewer = await screen.findByTestId("viewer");
  expect(viewer.getAttribute("data-editable")).toBe("false");
  expect(viewer.textContent).toContain("Module commit ebb982a48ba0");
  expect(screen.getByRole("option", { name: /rgo_geo\.ttl.*Imported module/ })).toBeTruthy();
});

test("reload drops the closure pin and selects the current snapshot", async () => {
  const current = { ...data, closure_sha256: "b".repeat(64) };
  mockFetchJSON.mockResolvedValueOnce(data).mockResolvedValueOnce(current);
  render(<OntologyViewerPage {...params} />);
  await screen.findByText("Closure aaaaaaaaaaaa");
  fireEvent.click(screen.getByRole("button", { name: "Reload current Core" }));
  await screen.findByText("Closure bbbbbbbbbbbb");
  expect(String(mockFetchJSON.mock.calls[1][0])).not.toContain("closure_sha256");
  expect(screen.getByTestId("viewer").getAttribute("data-storage-scope"))
    .toBe(`ontologyViewer:core:${current.closure_sha256}:combined`);
});

test("a module response from a different closure fails instead of changing the pin", async () => {
  mockFetchJSON.mockResolvedValueOnce(data).mockResolvedValueOnce({
    ...moduleData, closure_sha256: "b".repeat(64),
  });
  const view = render(<OntologyViewerPage {...params} />);
  await screen.findByTestId("viewer");
  mockSearch = "?ontology_source=core&ontology_core_module=fco";
  view.rerender(<OntologyViewerPage {...params} />);
  await screen.findByText("Core preview returned a different closure than requested.");
  expect(screen.queryByTestId("viewer")).toBeNull();
  expect(String(mockFetchJSON.mock.calls[1][0])).toContain(`closure_sha256=${data.closure_sha256}`);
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
  mockFetchJSON.mockRejectedValueOnce(new Error("Module removed is not available at this closure."));
  const view = render(<OntologyViewerPage {...params} />);
  await screen.findByText("Module removed is not available at this closure.");
  expect(screen.queryByTestId("viewer")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Combined overview" }));
  expect(params.onViewerParamsChange).toHaveBeenCalledWith({
    ontology_source: "core", ontology_core_module: null, ontology_entity_iri: null,
  });
  mockSearch = "?ontology_source=core";
  view.rerender(<OntologyViewerPage {...params} />);
  await screen.findByTestId("viewer");
});

test("late module responses cannot replace a newer selected module", async () => {
  let resolveFco!: (value: CoreOntologyPreviewData) => void;
  mockFetchJSON.mockResolvedValueOnce(data).mockReturnValueOnce(
    new Promise((resolve) => { resolveFco = resolve; })
  ).mockResolvedValueOnce({ ...data, selected: { ...data.selected, module_id: "rgo_core" } });
  const view = render(<OntologyViewerPage {...params} />);
  await screen.findByTestId("viewer");
  mockSearch = "?ontology_source=core&ontology_core_module=fco";
  view.rerender(<OntologyViewerPage {...params} />);
  expect(screen.queryByTestId("viewer")).toBeNull();
  await waitFor(() => expect(mockFetchJSON).toHaveBeenCalledTimes(2));
  const staleSignal = mockFetchJSON.mock.calls[1][1].signal;
  mockSearch = "?ontology_source=core&ontology_core_module=rgo_core";
  view.rerender(<OntologyViewerPage {...params} />);
  await waitFor(() => expect(mockFetchJSON).toHaveBeenCalledTimes(3));
  await screen.findByTestId("viewer");
  await act(async () => resolveFco(moduleData));
  expect(staleSignal.aborted).toBe(true);
  expect(screen.getByTestId("viewer").getAttribute("data-storage-scope"))
    .toBe(`ontologyViewer:core:${data.closure_sha256}:rgo_core`);
});

test("a late response from an obsolete authenticated client cannot replace the current result", async () => {
  let resolveOld!: (value: CoreOntologyPreviewData) => void;
  mockFetchJSON = jest.fn().mockReturnValue(new Promise((resolve) => { resolveOld = resolve; }));
  const oldFetch = mockFetchJSON;
  const view = renderHook(() => useCoreOntologyPreview());
  mockFetchJSON = jest.fn().mockResolvedValue({ success: true, enabled: false });
  view.rerender();
  expect(view.result.current.state.status).toBe("loading");
  await waitFor(() => expect(view.result.current.state.status).toBe("disabled"));
  await act(async () => resolveOld(data));
  expect(view.result.current.state.status).toBe("disabled");
  expect(oldFetch.mock.calls[0][1].signal.aborted).toBe(true);
});
