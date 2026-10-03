import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { json, mockHttp, renderWithQueries, reference as document } from "../sources/testFixtures";
import { recording, target, thread } from "./threadFixtures.testSupport";
import ThreadPublicationWorkflow from "./ThreadPublicationWorkflow";
import { acceptedModels, reviewedPilotResults } from "./threadPublicationEvidence";
import type { ArtifactRef, RecordedRun } from "./threadTypes";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
type Schema = components["schemas"];
const model = { ...target, reference: { ...target.reference, origin: { ...target.reference.origin!, draft_revision: 1 } }, payload: { ...target.payload, shapes: "exact authored SHACL" } };
const accepted: RecordedRun = { ...recording, checkpoints: [{ ...recording.checkpoints[0], result: model }, {
  ...recording.checkpoints[0], ordinal: 1, step_id: "accept-model", actor_id: "owner", actor_mode: "person",
  result: { reference: { kind: "accepted", producer_id: "accept-model", sha256: "accepted-hash" }, report: { valid: true },
    payload: { target: model.reference, actor_id: "owner", operation_id: "actual-acceptance" } },
}] };
const pilotRef: ArtifactRef = { kind: "extraction", producer_id: "extract", sha256: "pilot-hash", origin: { thread_id: "pilot-thread", attempt_id: "pilot-run", item_id: "pilot-item", stage_id: "extract", sha256: "pilot-hash", draft_revision: 1 } };
const pilotRecording: RecordedRun = { prepared: { ...recording.prepared, run_id: "pilot-run", documents: [{ document, source_id: "source", text: "Exact pilot source", segments: [] }] }, checkpoints: [
  { ...recording.checkpoints[0], run_id: "pilot-run", step_id: "extract", result: { reference: pilotRef, payload: {}, report: { valid: true } } },
  { ...recording.checkpoints[0], run_id: "pilot-run", step_id: "review-extraction", actor_id: "owner", actor_mode: "person", ordinal: 1,
    result: { reference: { kind: "decision", producer_id: "review-extraction", sha256: "review-hash" }, report: { valid: true }, payload: { target: pilotRef, actor_id: "owner", decision: "accept" } } },
] };
const readiness: Schema["PublicationReadiness"] = { expected_head_sha: "head", expected_revision: thread.revision,
  draft_item_id: model.reference.origin.item_id, draft_revision: 1,
  questions: [{ question_id: "question", question: "Does the authored graph answer this?", query: "ASK {?s ?p ?o}", query_kind: "ASK", scope: "document", variables: [] }],
  accepted_fixture_ids: [], existing_questions: [], required_fixture_question_ids: [], shape_review_status: "requires_explicit_review", blockers: [] };
const passed = { status: "passed", detail: "Checked" } as const;
const preparation: Schema["PublicationPreparation"] = { candidate_sha256: "publication-candidate", acknowledgement_sha256: "checked-ack", expected_head_sha: "head",
  source_and_output_hashes: { "model.ttl": "source-hash" }, owned_source_review: { "model.ttl": "exact candidate bytes" },
  report: { blocking: false, catalogue: passed, cqs: [], input_hashes: {}, regressions: [], report_sha256: "report", robot: passed, shacl: passed,
    shape_suggestions: [], shape_syntax: passed, syntax: passed, tool_versions: {}, unsupported_derivations: [], vocabulary: passed } };
const receipt: Schema["PublicationReceipt"] = { tag: "1.2.3", commit_sha: "published-commit", candidate_sha256: preparation.candidate_sha256 };
const candidate: Schema["ReleasePreparationView"] = { authority: "draft", release_authorized: false, result_reference: { kind: "candidate", producer_id: "published_candidate", sha256: "exact-candidate-result" },
  candidate_sha256: "frozen-candidate", snapshot_sha256: "snapshot", policy_sha256: "policy", mapping_sha256: "mapping", policy_content: "exact policy", mapping_content: "exact mapping", recipe_content: "exact recipe", cq_count: 1, has_shapes: true, cqs: [],
  publication: { operation_id: "publication-operation", repository: "repository", commit_sha: "published-commit", tag: receipt.tag,
    receipt: { path: "receipt.json", repository: "repository", commit_sha: "published-commit", content: "receipt" } } };
const release: Schema["ExtractionReleaseView"] = { authority: "released", release_authorized: true, result_reference: { kind: "release", producer_id: "approved_release", sha256: "exact-release-result" },
  release: { release_sha256: "release-hash", candidate_sha256: candidate.candidate_sha256, mapping_sha256: candidate.mapping_sha256, policy_sha256: candidate.policy_sha256, publication_commit_sha: receipt.commit_sha } };

test("publication appears only for an exact checked recorded owner acceptance, never a review decision", () => {
  expect(acceptedModels(accepted, "owner")).toEqual([model]);
  expect(acceptedModels(recording, "owner")).toEqual([]);
  expect(acceptedModels(accepted, "other-owner")).toEqual([]);
  const changed = structuredClone(accepted);
  changed.checkpoints[1].result!.payload.target = { ...model.reference, origin: { ...model.reference.origin, item_id: "other-item" } };
  expect(acceptedModels(changed, "owner")).toEqual([]);
  changed.checkpoints[1].result!.reference.kind = "decision";
  expect(acceptedModels(changed, "owner")).toEqual([]);
});

test("pilot choices require the exact owning person's decision and single source recording", () => {
  expect(reviewedPilotResults(pilotRecording, "owner").map(result => result.reference)).toEqual([pilotRef]);
  for (const mutate of [
    (value: RecordedRun) => { value.checkpoints[1].actor_mode = "software"; },
    (value: RecordedRun) => { value.checkpoints[1].actor_id = "other"; },
    (value: RecordedRun) => { value.checkpoints[1].result!.payload.decision = "change"; },
    (value: RecordedRun) => { value.checkpoints[1].result!.payload.target = model.reference; },
    (value: RecordedRun) => { value.checkpoints[0].result!.report.valid = false; },
    (value: RecordedRun) => { value.prepared.documents = []; },
  ]) { const altered = structuredClone(pilotRecording); mutate(altered); expect(reviewedPilotResults(altered, "owner")).toEqual([]); }
});

test("owner explicitly reviews, publishes, selects actual pilot evidence and releases through normal ports", async () => {
  const bodies: { path: string; body: unknown }[] = [];
  let publishCommand: Schema["PublishPublication"] | undefined;
  mockHttp(async request => {
    const path = new URL(request.url).pathname;
    if (request.method === "POST") bodies.push({ path, body: await request.clone().json() });
    if (path.endsWith("publication/readiness")) return json(readiness);
    if (path.endsWith("publication/prepare")) return json(preparation);
    if (path.endsWith("/publish")) { publishCommand = await request.json(); return json(receipt); }
    if (path.endsWith("extraction-releases/prepare")) return json(candidate);
    if (path === "/api/threads") {
      expect(new URL(request.url).searchParams.get("result_type")).toBe("extraction");
      return json([{ _id: "pilot-thread", owner_id: "owner", project_id: "project", branch: "main", task: "datamodel", status: "reviewed", revision: 2, name: "Two-record pilot", current_attempt_id: "pilot-run", current_draft: null, documents: [], lane: "interactive" }]);
    }
    if (path === "/api/runs/pilot-thread") return json({ ...thread, thread_id: "pilot-thread", prepared: { ...thread.prepared, run_id: "pilot-run" } });
    if (path.endsWith("pilot-thread/recording")) return json(pilotRecording);
    if (path.endsWith("extraction-releases/pilots")) return json(await request.json());
    if (path.endsWith("extraction-releases/approve")) return json(release);
    throw new Error(`Unexpected request ${request.url}`);
  });
  const onCandidateReady = vi.fn(); const onReleased = vi.fn();
  renderWithQueries(<ThreadPublicationWorkflow thread={thread} recording={accepted} accountId="owner" onOpenReference={vi.fn()} onCandidateReady={onCandidateReady} onReleased={onReleased} />);
  expect(screen.queryByRole("button", { name: "threads.publicationCheck" })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Accepted model for publication"), { target: { value: JSON.stringify(model.reference) } });
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findByText(readiness.questions[0].question);
  expect(screen.getByRole("button", { name: "threads.preparePublication" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "true" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  expect(screen.getByText("exact authored SHACL")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByLabelText("threads.confirmShapeReview")).toBeEnabled());
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await screen.findByText("threads.publicationChecks");
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.3" } });
  await waitFor(() => expect(screen.getByLabelText("threads.acknowledgePublication")).toBeEnabled());
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publish" }));
  await screen.findByRole("button", { name: "publication.prepareRelease" });
  expect(screen.getByText("Recorded publication operation and receipt").closest("details")).toHaveTextContent(receipt.commit_sha);
  fireEvent.click(screen.getByRole("button", { name: "publication.prepareRelease" }));
  await waitFor(() => expect(onCandidateReady).toHaveBeenCalledWith(candidate));
  expect(bodies.find(value => value.path.endsWith("extraction-releases/prepare"))?.body).toEqual({ branch: "main", publication_operation_id: publishCommand!.operation_id });
  expect(screen.getByRole("button", { name: "publication.registerPilot" })).toBeDisabled();
  await screen.findByRole("option", { name: "Two-record pilot · reviewed" });
  fireEvent.change(screen.getByLabelText("Pilot thread"), { target: { value: "pilot-thread" } });
  const pilotOption = await screen.findByLabelText("extract · pilot-hash");
  fireEvent.click(pilotOption);
  expect(screen.getByLabelText("publication.approveNotice")).not.toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "publication.registerPilot" }));
  await screen.findByText("publication.pilotRegistered");
  expect(bodies.find(value => value.path.endsWith("extraction-releases/pilots"))?.body).toEqual({ candidate_sha256: candidate.candidate_sha256, pilot_id: expect.stringMatching(/^pilot_/), thread_id: "pilot-thread", results: [pilotRef] });
  fireEvent.change(screen.getByLabelText("publication.reviewRationale"), { target: { value: "Reviewed exact two-record pilot evidence" } });
  fireEvent.click(screen.getByLabelText("publication.approveNotice"));
  fireEvent.click(screen.getByRole("button", { name: "publication.approveRelease" }));
  await waitFor(() => expect(onReleased).toHaveBeenCalledWith(release));
});

test("changing selected owner or attempt removes the retained publication workflow", () => {
  mockHttp(() => { throw new Error("No call before authored selection"); });
  const props = { thread, recording: accepted, accountId: "owner", onOpenReference: vi.fn() };
  const view = renderWithQueries(<ThreadPublicationWorkflow {...props} />);
  fireEvent.change(screen.getByLabelText("Accepted model for publication"), { target: { value: JSON.stringify(model.reference) } });
  expect(screen.getByRole("button", { name: "threads.publicationCheck" })).toBeInTheDocument();
  view.rerender(<ThreadPublicationWorkflow {...props} accountId="other-owner" />);
  expect(screen.queryByLabelText("Publication and release")).not.toBeInTheDocument();
  view.rerender(<ThreadPublicationWorkflow {...props} thread={{ ...thread, prepared: { ...thread.prepared!, run_id: "another-run" } }} />);
  expect(screen.queryByLabelText("Publication and release")).not.toBeInTheDocument();
});
