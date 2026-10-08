import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ThreadPublicationWorkflow from "./ThreadPublicationWorkflow";
import ReleasePanel from "./ReleasePanel";
import { artifactRefKey } from "../types/artifactRef";
import { branch, candidate, model, ownerId, pilotRecording, pilotRef, pilotRun, preparation, readiness, receipt, recording, release, run } from "./fixtures.testSupport";
import type { RegisterPilot, Schema } from "./types";

const mockGet = jest.fn();
const mockPost = jest.fn();
jest.mock("../api/useBackendClient", () => ({ __esModule: true,
  default: () => ({ GET: mockGet, POST: mockPost }),
  requireData: (response: { data: unknown }) => response.data,
}));
jest.mock("../auth/AuthContext", () => ({ useAuth: () => ({ userId: "fictional-owner", isAuthenticated: true }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, options?: { defaultValue?: string }) => options?.defaultValue ?? key }) }));

let serial = 0;
beforeEach(() => {
  mockGet.mockReset(); mockPost.mockReset();
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: () => `fictional-${++serial}` } });
  Object.defineProperty(globalThis, "structuredClone", { configurable: true, value: (value: unknown) => JSON.parse(JSON.stringify(value)) });
});
const props = () => ({ run, recording, ownerId, branch, onCandidateReady: jest.fn(), onReleased: jest.fn(),
  onOpenResult: jest.fn(), onOpenThread: jest.fn(), onSaved: jest.fn() });
const pilot: RegisterPilot = { candidate_sha256: candidate.candidate_sha256, pilot_id: "fictional-pilot", thread_id: pilotRun.thread_id, results: [pilotRef] };
const result = (data: unknown) => ({ data, response: { headers: new Headers() } });
function renderWorkflow(input = props()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  return { ...render(<QueryClientProvider client={client}><ThreadPublicationWorkflow {...input} /></QueryClientProvider>), client };
}
async function reviewAndPrepare() {
  fireEvent.change(screen.getByLabelText("Accepted model for publication"), { target: { value: artifactRefKey(model.reference) } });
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findByText(readiness.questions[0].question);
  expect(screen.getByRole("button", { name: "threads.preparePublication" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "true" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  await waitFor(() => expect(screen.getByLabelText("threads.confirmShapeReview")).toBeEnabled());
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await screen.findByText("threads.publicationChecks");
}
async function acknowledgeAndPublish() {
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.3" } });
  await waitFor(() => expect(screen.getByLabelText("threads.acknowledgePublication")).toBeEnabled());
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publish" }));
}

test("original explicit review publishes the exact model, registers recorded pilot evidence and approves its frozen release", async () => {
  let publicationId = "";
  let pilotEvidence = pilotRecording;
  mockGet.mockImplementation(async (path: string) => {
    if (path.endsWith("publication/readiness")) return result(readiness);
    if (path === "/api/threads") return result([{ _id: pilotRun.thread_id, owner_id: ownerId, project_id: run.project_id, branch, name: "Fictional pilot", status: "complete" }]);
    if (path === "/api/runs/{thread_id}") return result(pilotRun);
    if (path.endsWith("/recording")) return result(pilotEvidence);
    throw new Error(`Unexpected GET ${path}`);
  });
  mockPost.mockImplementation(async (path: string, options: { body: Schema["PublishPublication"] }) => {
    if (path.endsWith("publication/prepare")) return result(preparation);
    if (path.endsWith("/publish")) { publicationId = options.body.operation_id; return result(receipt); }
    if (path.endsWith("extraction-releases/prepare")) return result({ ...candidate, publication: { ...candidate.publication, operation_id: publicationId } });
    if (path.endsWith("/pilots")) return result(options.body);
    if (path.endsWith("/approve")) return result(release);
    throw new Error(`Unexpected POST ${path}`);
  });
  const input = props(); const view = renderWorkflow(input);
  expect(mockGet).not.toHaveBeenCalled();
  await reviewAndPrepare();
  expect(screen.getByText(/Explicit shape removals/)).toHaveTextContent("urn:fictional:a");
  expect(mockPost.mock.calls[0]).toEqual(["/api/threads/{thread_id}/publication/prepare", {
    params: { path: { thread_id: run.thread_id } }, body: expect.objectContaining({ draft_item_id: model.reference.origin!.item_id,
      draft_revision: 1, reviewed_cqs: [{ question_id: "fictional-question", ask: true, reviewed_revision: expect.stringMatching(/^review_/) }] }),
  }]);
  await acknowledgeAndPublish();
  await screen.findByRole("button", { name: "Prepare release candidate" });
  expect(input.onSaved).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "Prepare release candidate" }));
  await waitFor(() => expect(input.onCandidateReady).toHaveBeenCalledTimes(1));
  expect(mockPost.mock.calls.find(([path]) => path.endsWith("extraction-releases/prepare"))?.[1].body).toEqual({ branch, publication_operation_id: publicationId });
  expect(screen.queryByText("Pilot registered")).toBeNull();
  expect(screen.getByLabelText("I reviewed this frozen candidate and registered pilot evidence")).toBeDisabled();
  await screen.findByRole("option", { name: "Fictional pilot: complete" });
  fireEvent.change(screen.getByLabelText("Pilot thread"), { target: { value: pilotRun.thread_id } });
  fireEvent.click(await screen.findByLabelText(`extract: ${pilotRef.sha256}`));
  expect(mockGet.mock.calls.find(([path]) => path.endsWith("/recording"))?.[1].params.query.run_id).toBe(pilotRecording.prepared.run_id);
  expect(screen.getByRole("button", { name: "Approve extraction release" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Register reviewed pilot" }));
  await screen.findByText("Pilot registered");
  expect(mockPost.mock.calls.find(([path]) => path.endsWith("/pilots"))?.[1].body).toEqual({ ...pilot, pilot_id: expect.stringMatching(/^pilot_/) });
  pilotEvidence = { ...pilotRecording, checkpoints: pilotRecording.checkpoints.slice(0, 1) };
  await act(async () => { await view.client.invalidateQueries({ queryKey: ["publication", ownerId, run.project_id, branch, "pilot-recording"] }); });
  await waitFor(() => expect(screen.queryByText("Pilot registered")).toBeNull());
  expect(screen.getByRole("button", { name: "Register reviewed pilot" })).toBeDisabled();
  pilotEvidence = pilotRecording;
  await act(async () => { await view.client.invalidateQueries({ queryKey: ["publication", ownerId, run.project_id, branch, "pilot-recording"] }); });
  fireEvent.click(await screen.findByLabelText(`extract: ${pilotRef.sha256}`));
  fireEvent.click(screen.getByRole("button", { name: "Register reviewed pilot" }));
  await screen.findByText("Pilot registered");
  fireEvent.click(screen.getByRole("button", { name: "Open pilot result" }));
  expect(input.onOpenResult).toHaveBeenCalledWith(pilotRef);
  fireEvent.click(screen.getByRole("button", { name: "Open pilot thread" }));
  expect(input.onOpenThread).toHaveBeenCalledWith(pilotRun.thread_id);
  fireEvent.change(screen.getByLabelText("Release review rationale"), { target: { value: "Reviewed the fictional frozen policy and pilot." } });
  fireEvent.click(screen.getByLabelText("I reviewed this frozen candidate and registered pilot evidence"));
  fireEvent.click(screen.getByRole("button", { name: "Approve extraction release" }));
  await waitFor(() => expect(input.onReleased).toHaveBeenCalledWith(release));
  expect(mockPost.mock.calls.find(([path]) => path.endsWith("/approve"))?.[1].body).toEqual(expect.objectContaining({
    branch, publication_operation_id: publicationId, candidate_sha256: candidate.candidate_sha256,
    policy_sha256: candidate.policy_sha256, mapping_sha256: candidate.mapping_sha256, pilot_thread_id: pilotRun.thread_id,
    review: { decision: "approved", reviewer_id: ownerId, rationale: "Reviewed the fictional frozen policy and pilot.", review_revision: expect.stringMatching(/^review_/) },
  }));
  expect(input.onSaved).toHaveBeenCalledTimes(2); view.client.clear();
});

test("owner or recording attempt changes remove the selected publication controls", () => {
  const input = props(); const view = renderWorkflow(input);
  fireEvent.change(screen.getByLabelText("Accepted model for publication"), { target: { value: artifactRefKey(model.reference) } });
  expect(screen.getByText("threads.publicationTitle")).toBeInTheDocument();
  const renderAgain = (updated: typeof input) => view.rerender(<QueryClientProvider client={view.client}><ThreadPublicationWorkflow {...updated} /></QueryClientProvider>);
  renderAgain({ ...input, ownerId: "another-fictional-owner" });
  expect(screen.queryByLabelText("Publication and release")).toBeNull();
  renderAgain({ ...input, run: { ...run, prepared: { ...run.prepared!, run_id: "another-fictional-attempt" } } });
  expect(screen.queryByLabelText("Publication and release")).toBeNull(); view.client.clear();
});

test("a late candidate cannot return after changing publication ownership", async () => {
  let resolve!: (value: ReturnType<typeof result>) => void;
  mockPost.mockReturnValue(new Promise(resolver => { resolve = resolver; }));
  const input = { ownerId, branch, publicationOperationId: candidate.publication.operation_id, onCandidateReady: jest.fn(), onReleased: jest.fn() };
  const view = render(<ReleasePanel {...input} />);
  fireEvent.click(screen.getByRole("button", { name: "Prepare release candidate" }));
  view.rerender(<ReleasePanel {...input} ownerId="another-fictional-owner" />);
  view.rerender(<ReleasePanel {...input} />);
  await act(async () => resolve(result(candidate)));
  expect(input.onCandidateReady).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Register reviewed pilot" })).toBeNull();
});

test("pilot A to B to A invalidates a late registration instead of restoring release authority", async () => {
  let resolve!: (value: ReturnType<typeof result>) => void;
  mockPost.mockResolvedValueOnce(result(candidate)).mockReturnValueOnce(new Promise(resolver => { resolve = resolver; }));
  const input = { ownerId, branch, publicationOperationId: candidate.publication.operation_id, pilot, onCandidateReady: jest.fn(), onReleased: jest.fn() };
  const view = render(<ReleasePanel {...input} />);
  fireEvent.click(screen.getByRole("button", { name: "Prepare release candidate" }));
  await screen.findByRole("button", { name: "Register reviewed pilot" });
  fireEvent.click(screen.getByRole("button", { name: "Register reviewed pilot" }));
  view.rerender(<ReleasePanel {...input} pilot={{ ...pilot, pilot_id: "another-fictional-pilot" }} />);
  view.rerender(<ReleasePanel {...input} />);
  await act(async () => resolve(result(pilot)));
  expect(screen.queryByText("Pilot registered")).toBeNull();
  expect(screen.getByLabelText("I reviewed this frozen candidate and registered pilot evidence")).toBeDisabled();
});

test("blocking checks remain visible but cannot publish even after all acknowledgements", async () => {
  mockGet.mockResolvedValue(result(readiness)); mockPost.mockResolvedValue(result({ ...preparation, report: { ...preparation.report, blocking: true } }));
  const view = renderWorkflow(); await reviewAndPrepare(); await acknowledgeAndPublish();
  expect(screen.getByRole("button", { name: "threads.publish" })).toBeDisabled();
  expect(mockPost).toHaveBeenCalledTimes(1); view.client.clear();
});

test.each(["item", "revision"])("readiness for a different model %s cannot replace the exact selected model", async field => {
  mockGet.mockResolvedValue(result({ ...readiness, ...(field === "item" ? { draft_item_id: "another-fictional-item" } : { draft_revision: 2 }) }));
  const view = renderWorkflow();
  fireEvent.change(screen.getByLabelText("Accepted model for publication"), { target: { value: artifactRefKey(model.reference) } });
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findByText("threads.publicationStale");
  expect(screen.queryByRole("button", { name: "threads.preparePublication" })).toBeNull();
  expect(mockPost).not.toHaveBeenCalled(); view.client.clear();
});

test("changing publication version A to B to A rejects a late success and its saved callback", async () => {
  let resolve!: (value: ReturnType<typeof result>) => void;
  mockGet.mockResolvedValue(result(readiness));
  mockPost.mockResolvedValueOnce(result(preparation)).mockReturnValueOnce(new Promise(resolver => { resolve = resolver; }));
  const input = props(); const view = renderWorkflow(input);
  await reviewAndPrepare(); await acknowledgeAndPublish();
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.4" } });
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.3" } });
  await act(async () => resolve(result(receipt)));
  expect(input.onSaved).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Prepare release candidate" })).toBeNull();
  expect(screen.getByLabelText("threads.acknowledgePublication")).not.toBeChecked(); view.client.clear();
});
