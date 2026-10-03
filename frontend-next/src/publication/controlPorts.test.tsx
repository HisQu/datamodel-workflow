import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import BatchPanel from "./BatchPanel";
import ReleasePanel from "./ReleasePanel";
import ThreadPublicationSurface from "./ThreadPublicationSurface";
import type { ArtifactRef, Batch, BatchPreview, BatchRequest, ExtractionRelease, RecipeThread, RegisterPilot, ReleasePreparation } from "./types";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(complete => { resolve = complete; });
  return { promise, resolve };
}

const exact: ArtifactRef = { kind: "extraction", producer_id: "extract", sha256: "a".repeat(64), origin: {
  thread_id: "pilot-thread", attempt_id: "actual-run", item_id: "actual-item", stage_id: "extract", draft_revision: 1, sha256: "a".repeat(64),
} };
const candidate: ReleasePreparation = {
  result_reference: { kind: "candidate", producer_id: "published_candidate", sha256: "1".repeat(64) },
  authority: "draft", release_authorized: false, candidate_sha256: "b".repeat(64), snapshot_sha256: "c".repeat(64),
  policy_sha256: "d".repeat(64), mapping_sha256: "e".repeat(64), policy_content: "frozen policy", mapping_content: "frozen mapping",
  recipe_content: "frozen recipe", cq_count: 0, has_shapes: true, cqs: [],
  publication: { operation_id: "actual-publication", repository: "fictional-demo", commit_sha: "f".repeat(40), tag: "1.0.0",
    receipt: { path: "receipt.json", repository: "fictional-demo", commit_sha: "f".repeat(40), content: "exact receipt bytes" } },
};
const pilot: RegisterPilot = { thread_id: "pilot-thread", pilot_id: "owner-pilot", candidate_sha256: candidate.candidate_sha256, results: [exact] };
const request: BatchRequest = { branch: "main", task: "extraction", document_ids: ["record-a", "record-b"], intent: "Extract the approved model", release_sha256: "2".repeat(64),
  candidate_sha256: candidate.candidate_sha256, recipe_id: "extraction" };
const preview: BatchPreview = { task: "extraction", prepared_input_sha256: "3".repeat(64), items: [] };
const batch: Batch = { batch_id: "server-batch", branch: "main", task: "extraction", created_at: "2026-10-03T18:00:00Z", total: 2, finished: 0, items: [] };

function server(handler: (request: Request) => Response | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => handler(new Request(input, init)));
}

test("batch start submits the immutable preview body and its exact hash without a per-member client loop", async () => {
  const submitted: unknown[] = [];
  const paths: string[] = [];
  server(async incoming => {
    const path = new URL(incoming.url).pathname; paths.push(path); submitted.push(await incoming.json());
    return Response.json(path.endsWith("preview") ? preview : batch);
  });
  const onStarted = vi.fn();
  render(<BatchPanel ownerId="owner" request={request} maxDocuments={10} onStarted={onStarted} />);
  fireEvent.click(screen.getByRole("button", { name: "publication.previewBatch" }));
  fireEvent.click(await screen.findByRole("button", { name: "publication.startBatch" }));
  await waitFor(() => expect(onStarted).toHaveBeenCalledWith(batch));
  expect(paths).toEqual(["/api/batches/preview", "/api/batches"]);
  expect(submitted[0]).toEqual(request);
  expect(submitted[1]).toEqual({ ...request, batch_id: expect.stringMatching(/^batch_/), expected_prepared_sha256: preview.prepared_input_sha256 });
});

test("changing batch input revokes the preview; late preview after account switch cannot authorize start", async () => {
  const pending = deferred<Response>();
  server(() => pending.promise);
  const view = render(<BatchPanel ownerId="owner" request={request} maxDocuments={10} />);
  fireEvent.click(screen.getByRole("button", { name: "publication.previewBatch" }));
  view.rerender(<BatchPanel ownerId="other-owner" request={{ ...request, document_ids: ["private-other"] }} maxDocuments={10} />);
  await act(async () => pending.resolve(Response.json(preview)));
  expect(screen.queryByRole("button", { name: "publication.startBatch" })).toBeNull();
  expect(screen.getByLabelText("publication.batchDocuments")).toHaveValue("private-other");
});

test("editing a previewed batch requires a fresh preview even if the released authority is unchanged", async () => {
  const fetch = server(() => Response.json(preview));
  render(<BatchPanel ownerId="owner" request={request} maxDocuments={10} />);
  fireEvent.click(screen.getByRole("button", { name: "publication.previewBatch" }));
  await screen.findByRole("button", { name: "publication.startBatch" });
  fireEvent.change(screen.getByLabelText("publication.batchIntent"), { target: { value: "Different instruction" } });
  expect(screen.queryByRole("button", { name: "publication.startBatch" })).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(1);
});

test("release approval follows explicit pilot registration and preserves every returned authority hash", async () => {
  const submitted: unknown[] = [];
  const paths: string[] = [];
  const releasedReference: ArtifactRef = { kind: "release", producer_id: "approved_release", sha256: "4".repeat(64) };
  const releasedResponse: ExtractionRelease = { authority: "released", release_authorized: true, result_reference: releasedReference, release: {
    release_sha256: "5".repeat(64), candidate_sha256: candidate.candidate_sha256, policy_sha256: candidate.policy_sha256,
    mapping_sha256: candidate.mapping_sha256, publication_commit_sha: candidate.publication.commit_sha,
  } };
  server(async incoming => {
    const path = new URL(incoming.url).pathname; paths.push(path); submitted.push(await incoming.json());
    return Response.json(path.endsWith("prepare") ? candidate : path.endsWith("pilots") ? pilot : releasedResponse);
  });
  const onCandidateReady = vi.fn(); const onReleased = vi.fn<(release: ExtractionRelease) => void>();
  render(<ReleasePanel ownerId="owner" branch="main" publicationOperationId="actual-publication" pilot={pilot} onCandidateReady={onCandidateReady} onReleased={onReleased} />);
  expect(screen.queryByRole("button", { name: "publication.approveRelease" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "publication.prepareRelease" }));
  await waitFor(() => expect(onCandidateReady).toHaveBeenCalledWith(candidate));
  expect(screen.getByRole("button", { name: "publication.approveRelease" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "publication.registerPilot" }));
  await screen.findByText("publication.pilotRegistered");
  fireEvent.change(screen.getByLabelText("publication.reviewRationale"), { target: { value: "Grounded pilot results and exact frozen policy reviewed" } });
  fireEvent.click(screen.getByLabelText("publication.approveNotice"));
  fireEvent.click(screen.getByRole("button", { name: "publication.approveRelease" }));
  await waitFor(() => expect(onReleased).toHaveBeenCalledWith(releasedResponse));
  expect(onReleased.mock.calls[0][0].result_reference).toEqual(releasedReference);
  expect(paths).toEqual(["/api/threads/extraction-releases/prepare", "/api/threads/extraction-releases/pilots", "/api/threads/extraction-releases/approve"]);
  expect(submitted).toEqual([
    { branch: "main", publication_operation_id: "actual-publication" }, pilot,
    { branch: "main", publication_operation_id: "actual-publication", operation_id: expect.stringMatching(/^release_/), candidate_sha256: candidate.candidate_sha256,
      policy_sha256: candidate.policy_sha256, mapping_sha256: candidate.mapping_sha256, pilot_thread_id: pilot.thread_id, pilot_id: pilot.pilot_id,
      review: { decision: "approved", reviewer_id: "owner", rationale: "Grounded pilot results and exact frozen policy reviewed", review_revision: expect.stringMatching(/^review_/) } },
  ]);
});

test("late release preparation cannot expose the prior account's candidate or trigger its callback", async () => {
  const pending = deferred<Response>(); server(() => pending.promise);
  const onCandidateReady = vi.fn();
  const view = render(<ReleasePanel ownerId="owner" branch="main" publicationOperationId="old-operation" onCandidateReady={onCandidateReady} />);
  fireEvent.click(screen.getByRole("button", { name: "publication.prepareRelease" }));
  view.rerender(<ReleasePanel ownerId="other" branch="main" publicationOperationId="other-operation" onCandidateReady={onCandidateReady} />);
  await act(async () => pending.resolve(Response.json(candidate)));
  expect(onCandidateReady).not.toHaveBeenCalled();
  expect(screen.queryByText(candidate.candidate_sha256)).toBeNull();
});

test("publication surface calls the canonical journal resource and refuses unrelated model origins", async () => {
  const paths: string[] = [];
  server(incoming => {
    paths.push(new URL(incoming.url).pathname);
    return Response.json({ expected_revision: 7, expected_head_sha: "6".repeat(40), draft_item_id: "actual-item", draft_revision: 1,
      questions: [], existing_questions: [], accepted_fixture_ids: [], required_fixture_question_ids: [], blockers: [], shape_review_status: "review_required" });
  });
  const thread: RecipeThread = { thread_id: "journal-thread", owner_id: "owner", project_id: "fictional-demo", branch: "main", recipe_id: "ner_opa", revision: 7, status: "complete", items: [] };
  render(<ThreadPublicationSurface thread={thread} modelReference={exact} shapeReviewText="shape" />);
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("threads.publicationStale");
  expect(paths).toEqual(["/api/threads/journal-thread/publication/readiness"]);
});
