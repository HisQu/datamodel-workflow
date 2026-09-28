import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import NerDialog from "./NerDialog";

const mockFetchJSON = jest.fn();
const mockApi = { get: jest.fn(), post: jest.fn() };
let mockBranch = "scholarly";
const mockReloadTags = jest.fn(async () => {});
const mockT = (key: string) => key;
const mockTags = [{ name: "v1" }, { name: "v2" }];
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockT }) }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({
  useOntologyBranch: () => ({ activeBranch: mockBranch }),
}));
jest.mock("../../hooks/useGithubTags", () => ({
  normalizeTagVersion: (version: string) => version.startsWith("v") ? version.slice(1) : version,
  useGithubTags: () => ({ tags: mockTags, loading: false,
    error: null, reload: mockReloadTags }),
}));
jest.mock("./AnnotationReviewDialog", () => ({ __esModule: true,
  default: ({ isOpen, annotationVersion, branch, onSuccess, onRetry, onClose }: {
    isOpen: boolean; annotationVersion: string; branch: string;
    onSuccess: (action: "accept" | "reject") => void;
    onRetry: () => void; onClose: () => void;
  }) => isOpen ? <div data-testid="review">{annotationVersion} · {branch}
    <button onClick={() => onSuccess("accept")}>Accept legacy copy</button>
    <button onClick={() => { onRetry(); onClose(); }}>Retry legacy review</button></div> : null,
}));

function copyResponses() {
  mockApi.get.mockImplementation(async (path: string) => path.includes("/versions/") ?
    { success: true, data: { versions: [{ version: "1" }] } } :
    { success: true, data: { versions: [{ version: "1", header_entity_count: 1,
      subentry_entity_count: 2 }] } });
}

beforeEach(() => {
  mockBranch = "scholarly";
  mockApi.get.mockReset(); mockApi.post.mockReset(); mockReloadTags.mockClear();
});

test("historical copy uses the selected branch and opens the full review path", async () => {
  copyResponses();
  mockApi.post.mockResolvedValue({ success: true, data: { version: "2" } });
  const onWorkflowStateChange = jest.fn();
  const onDataUpdate = jest.fn(async () => {});
  render(<NerDialog isOpen onClose={jest.fn()} regestId="RG-1" currentGuidelineVersion="2"
    onStartAnnotationThread={jest.fn()}
    onWorkflowStateChange={onWorkflowStateChange} onDataUpdate={onDataUpdate} />);
  const copy = screen.getByRole("button", { name: "ner.useAsDraft" });
  await waitFor(() => expect((copy as HTMLButtonElement).disabled).toBe(false));
  expect(mockApi.get).toHaveBeenCalledWith("/api/ner/versions/RG-1?branch=scholarly");
  expect(mockApi.get).toHaveBeenCalledWith(
    "/api/ner/copy-sources/RG-1?branch=scholarly&target_version=2");
  fireEvent.click(copy);
  await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith("/api/ner/copy-draft", {
    regest_id: "RG-1", source_version: "1", target_version: "2", branch: "scholarly",
  }));
  expect((await screen.findByTestId("review")).textContent).toContain("2 · scholarly");
  expect(onWorkflowStateChange).toHaveBeenCalledWith("ner-review", { reviewVersion: "2" });
  fireEvent.click(screen.getByText("Accept legacy copy"));
  await waitFor(() => expect(onDataUpdate).toHaveBeenCalledWith({ source: "annotation-accept",
    regestId: "RG-1", version: "2" }));
});

test("a ner-review deep link opens the retained review without offering copy", async () => {
  copyResponses();
  render(<NerDialog isOpen reviewFromUrl reviewVersionFromUrl="v1" onStartAnnotationThread={jest.fn()}
    onClose={jest.fn()} regestId="RG-1" />);
  expect(screen.getByTestId("review").textContent).toContain("v1 · scholarly");
  expect(screen.queryByRole("button", { name: "ner.useAsDraft" })).toBeNull();
  await waitFor(() => expect(mockApi.get).toHaveBeenCalledWith("/api/ner/versions/RG-1?branch=scholarly"));
});

test("a late copy response cannot open review for another record or branch", async () => {
  copyResponses();
  let resolveCopy!: (value: { success: boolean; data: { version: string } }) => void;
  mockApi.post.mockImplementation(() => new Promise(resolve => { resolveCopy = resolve; }));
  const onWorkflowStateChange = jest.fn();
  const view = render(<NerDialog isOpen onClose={jest.fn()} regestId="RG-1"
    onStartAnnotationThread={jest.fn()}
    onWorkflowStateChange={onWorkflowStateChange} />);
  const copy = screen.getByRole("button", { name: "ner.useAsDraft" });
  await waitFor(() => expect((copy as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(copy);
  expect(mockApi.post).toHaveBeenCalledTimes(1);
  mockBranch = "other";
  view.rerender(<NerDialog isOpen onClose={jest.fn()} regestId="RG-2"
    onStartAnnotationThread={jest.fn()}
    onWorkflowStateChange={onWorkflowStateChange} />);
  await act(async () => { resolveCopy({ success: true, data: { version: "2" } }); });
  await waitFor(() => expect(mockApi.get).toHaveBeenCalledWith("/api/ner/versions/RG-2?branch=other"));
  expect(screen.queryByTestId("review")).toBeNull();
  expect(onWorkflowStateChange).not.toHaveBeenCalled();
});

test("Retry from a direct historical review opens one new record annotation thread", async () => {
  copyResponses();
  const onStartAnnotationThread = jest.fn();
  const onWorkflowStateChange = jest.fn();
  render(<NerDialog isOpen reviewFromUrl reviewVersionFromUrl="v1" regestId="RG-1"
    onClose={jest.fn()} onStartAnnotationThread={onStartAnnotationThread}
    onWorkflowStateChange={onWorkflowStateChange} />);
  fireEvent.click(screen.getByText("Retry legacy review"));
  expect(onStartAnnotationThread).toHaveBeenCalledTimes(1);
  expect(onWorkflowStateChange).not.toHaveBeenCalled();
  await waitFor(() => expect(mockApi.get).toHaveBeenCalledWith("/api/ner/versions/RG-1?branch=scholarly"));
});

test("Retry after copying returns to historical copy choices", async () => {
  copyResponses();
  mockApi.post.mockResolvedValue({ success: true, data: { version: "2" } });
  const onStartAnnotationThread = jest.fn();
  const onWorkflowStateChange = jest.fn();
  render(<NerDialog isOpen regestId="RG-1" onClose={jest.fn()}
    onStartAnnotationThread={onStartAnnotationThread} onWorkflowStateChange={onWorkflowStateChange} />);
  const copy = screen.getByRole("button", { name: "ner.useAsDraft" });
  await waitFor(() => expect((copy as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(copy);
  await screen.findByTestId("review");
  fireEvent.click(screen.getByText("Retry legacy review"));
  expect(onStartAnnotationThread).not.toHaveBeenCalled();
  expect(onWorkflowStateChange).toHaveBeenLastCalledWith("none");
  expect(screen.getByRole("button", { name: "ner.useAsDraft" })).toBeTruthy();
});
