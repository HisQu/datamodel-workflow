import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import CreateOntologyBranchDialog from "../../ontologyBranch/CreateOntologyBranchDialog";
import HistoricalOntologyViewerPage from "./viewer/HistoricalOntologyViewerPage";

const mockGet = jest.fn();
const mockPost = jest.fn();
const mockFetchJSON = jest.fn();
const mockApi = { get: mockGet, post: mockPost };
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({
  DEFAULT_ONTOLOGY_BRANCH: "main",
  useOntologyBranch: () => ({ activeBranch: "main", branches: [],
    refreshBranches: async () => {}, setActiveBranch: jest.fn() }),
}));
jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("./TtlMonacoEditor", () => () => null);

const manifest = ["core", "geo"].map((id) => ({
  id, label: id, filename: `${id}.ttl`, raw_path: id, processed_path: id,
  generation_context: id === "core",
}));
const corePerson = "https://example.org/core#Person";
const geoPerson = "https://example.org/geo#Person";

beforeEach(() => {
  mockGet.mockImplementation(async (path: string) => {
    if (path.includes("/manifest")) return { success: true, files: manifest };
    if (path.includes("/tags")) return { success: true, tags: [{ name: "v3.0.0", commit: "three" }] };
    return { success: true, files: manifest.map((file) => ({ ...file, raw_ttl: "ttl", model: {
      source: { branch: "main", version: "3.0.0", ttlSha256: "hash", warnings: [] },
      entitiesByType: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
    } })) };
  });
  mockPost.mockImplementation(async (path: string) => path.includes("annotation-label-options")
    ? { success: true, options: [corePerson, geoPerson].map((iri) => ({ id: iri, label: "Person", iri })), selected_labels: [corePerson] }
    : { success: true, branch: { branch_slug: "research" } });
  mockFetchJSON.mockResolvedValue({ success: true });
});
afterEach(() => jest.restoreAllMocks());

async function openImport(consumer: "upload" | "branch") {
  if (consumer === "branch") {
    render(<CreateOntologyBranchDialog isOpen={true} onClose={jest.fn()} />);
    fireEvent.change(screen.getByLabelText("ontologyBranch.name"), { target: { value: "Research" } });
    fireEvent.click(screen.getByRole("button", { name: "ontologyBranch.continue" }));
  } else {
    render(<HistoricalOntologyViewerPage versionFromUrl="v3.0.0" fileIdFromUrl={null}
      displayModeFromUrl={null} entityTypeFromUrl={null} selectedEntityIriFromUrl={null}
      onViewerParamsChange={jest.fn()} />);
    fireEvent.click(await screen.findByTitle("v3.0.0"));
    fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.import" }));
  }
  await waitFor(() => expect(mockGet).toHaveBeenCalledWith("/api/github_ontology/manifest"));
}

function pick(name: string, content = name) {
  fireEvent.change(screen.getByLabelText("ontologyViewer.ttlFiles"), {
    target: { files: [new File([content], name)] },
  });
}

test.each([
  { consumer: "upload" as const, failure: "error" },
  { consumer: "branch" as const, failure: "abort" },
])("$consumer preserves selected files after a read $failure and publishes the retried file set", async ({ consumer, failure }) => {
  await openImport(consumer);
  pick("core.ttl", "original core");
  await screen.findByText("core.ttl");
  const continueName = consumer === "branch" ? "ontologyBranch.continue" : "ontologyViewer.pushGithub";
  expect(screen.getByRole("button", { name: continueName })).toBeDisabled();
  jest.spyOn(FileReader.prototype, "readAsText").mockImplementationOnce(function (this: FileReader) {
    this.dispatchEvent(new ProgressEvent(failure));
    this.dispatchEvent(new ProgressEvent("loadend"));
  });
  pick("geo.ttl");
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not read geo.ttl");
  expect(screen.getByText("core.ttl")).toBeInTheDocument();
  pick("geo.ttl", "retried geo");
  await waitFor(() => expect(screen.getByRole("button", { name: continueName })).toBeEnabled());
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  // Replacing a file keeps one selected entry and updates the same payload owner.
  pick("core.ttl", "replacement core");
  await waitFor(() => expect(screen.getByRole("button", { name: continueName })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: continueName }));
  const labelContinue = await screen.findByRole("button", { name: "annotationLabelEditor.continue" });
  await waitFor(() => expect(labelContinue).toBeEnabled());
  expect(screen.getByRole("checkbox", { name: `Person ${corePerson}` })).toBeChecked();
  expect(screen.getByRole("checkbox", { name: `Person ${geoPerson}` })).not.toBeChecked();
  fireEvent.click(screen.getByRole("checkbox", { name: `Person ${geoPerson}` }));
  fireEvent.click(labelContinue);
  fireEvent.change(screen.getByLabelText("versionBump.commitMessage"), { target: { value: "Reviewed release" } });
  fireEvent.click(screen.getByRole("button", { name: "versionBump.create" }));
  const expectedFiles = [{ id: "core", ttl_content: "replacement core" }, { id: "geo", ttl_content: "retried geo" }];
  expect(mockPost).toHaveBeenCalledWith("/api/github_ontology/annotation-label-options", {
    branch: "main", ontology_files: expectedFiles,
  });
  const expectedRelease = { ontology_files: expectedFiles, annotation_labels: [corePerson, geoPerson],
    ontology_identity: { branch: consumer === "branch" ? "research" : "main", version: consumer === "branch" ? "0.0.1" : "3.0.1" } };
  await waitFor(() => {
    const release = consumer === "branch"
      ? mockPost.mock.calls.find(([path]) => path === "/api/github_ontology/branches")?.[1]
      : JSON.parse(mockFetchJSON.mock.calls[0]?.[1]?.body || "null");
    expect(release).toMatchObject(expectedRelease);
  });
});

test("closing an upload invalidates pending reads even when a late load event arrives", async () => {
  await openImport("upload");
  let pendingReader!: FileReader;
  jest.spyOn(FileReader.prototype, "readAsText").mockImplementationOnce(function (this: FileReader) {
    pendingReader = this;
  });
  pick("core.ttl");
  fireEvent.click(screen.getByRole("button", { name: "common.close" }));
  await act(async () => pendingReader.dispatchEvent(new ProgressEvent("load")));
  fireEvent.click(screen.getByTitle("v3.0.0"));
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.import" }));
  expect(screen.queryByText("core.ttl")).not.toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getAllByLabelText("ontologyViewer.ttlFiles")).toHaveLength(1);
});
