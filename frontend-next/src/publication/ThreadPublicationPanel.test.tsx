import { afterEach, beforeEach, test, expect, vi } from "vitest";
import { cleanup } from "@testing-library/react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import ThreadPublicationPanel from "./ThreadPublicationPanel";
import type { PublicationReadiness, RecipeThread, ArtifactRef, PublicationPreparation, PreparePublication, PublishPublication, PublicationReceipt } from "./types";

vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));
let serial = 0;
beforeEach(() => { Object.defineProperty(globalThis, "crypto", { configurable: true,
  value: { randomUUID: () => `review-${++serial}` } }); });

const thread: RecipeThread = { owner_id: "owner", project_id: "fictional-demo", thread_id: "t1", recipe_id: "ner_opa", branch: "main", documents: [], items: [],
  status: "complete", revision: 7 };
const model: ArtifactRef = {kind: "model", producer_id: "turtle", sha256: "f".repeat(64), origin: {thread_id: "t1", attempt_id: "run1", item_id: "draft1", stage_id: "turtle", draft_revision: 1, sha256: "f".repeat(64)}};
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const readiness: PublicationReadiness = { expected_head_sha: "a".repeat(40), expected_revision: 7,
  draft_item_id: "draft1", draft_revision: 1, questions: [{ question_id: "q1", question: "Is X?",
    query: "ASK { ?s ?p ?o }", scope: "document", variables: [], query_kind: "ASK" }], accepted_fixture_ids: [],
  existing_questions: [],
  required_fixture_question_ids: [], shape_review_status: "requires_explicit_review", blockers: [] };

const passed = { status: "passed", detail: "Checked" } as const;
const preparation: PublicationPreparation = { candidate_sha256: "c".repeat(64), acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
  source_and_output_hashes: { "model.ttl": "e".repeat(64) }, owned_source_review: { "model.ttl": "exact owned source bytes" },
  report: { blocking: false, catalogue: passed, cqs: [], input_hashes: {}, regressions: [], report_sha256: "b".repeat(64), robot: passed,
    shacl: passed, shape_suggestions: [], shape_syntax: passed, syntax: passed, tool_versions: {}, unsupported_derivations: [], vocabulary: passed } };

async function reviewCurrentQuestion() {
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findByText("Is X?");
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "true" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  await waitFor(() => expect(screen.getByLabelText("threads.confirmShapeReview")).not.toBeDisabled());
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
}

test("two prepared publication instances keep version labels local while preserving wire question IDs", async () => {
  const firstPrepare = vi.fn().mockResolvedValue(preparation), secondPrepare = vi.fn().mockResolvedValue(preparation);
  const view = (name: string, onPrepare: typeof firstPrepare) => <div data-testid={name}><ThreadPublicationPanel modelReference={model} thread={thread}
    shapeReviewText="shape source" onReadiness={async () => readiness} onPrepare={onPrepare} onPublish={vi.fn()} /></div>;
  render(<>{view("first", firstPrepare)}{view("second", secondPrepare)}</>);
  for (const name of ["first", "second"]) {
    const panel = within(screen.getByTestId(name));
    fireEvent.click(panel.getByRole("button", { name: "threads.publicationCheck" }));
    await panel.findByText("Is X?");
    fireEvent.change(panel.getByLabelText("threads.reviewedAnswer"), { target: { value: "true" } });
    fireEvent.click(panel.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
    fireEvent.click(panel.getByText("threads.proposedShapes"));
    await waitFor(() => expect(panel.getByLabelText("threads.confirmShapeReview")).not.toBeDisabled());
    fireEvent.click(panel.getByLabelText("threads.confirmShapeReview"));
    fireEvent.click(panel.getByRole("button", { name: "threads.preparePublication" }));
    await panel.findByText("threads.publicationChecks");
  }
  screen.getByTestId("first").hidden = true;
  const second = screen.getByTestId("second");
  const version = within(second).getByLabelText("threads.publicationVersion");
  const label = second.querySelector<HTMLLabelElement>(`label[for="${version.id}"]`)!;
  expect(label.control).toBe(version);
  expect(document.getElementById(version.id)).toBe(version);
  const ids = [...document.querySelectorAll("[id]")].map(element => element.id);
  expect(new Set(ids).size).toBe(ids.length);
  fireEvent.change(version, { target: { value: "1.2.3" } });
  expect(within(screen.getByTestId("first")).getByLabelText("threads.publicationVersion")).toHaveValue("");
  expect(firstPrepare.mock.calls[0][0].reviewed_cqs[0].question_id).toBe(readiness.questions[0].question_id);
  expect(secondPrepare.mock.calls[0][0].reviewed_cqs[0].question_id).toBe(readiness.questions[0].question_id);
});

test("publish uses the acknowledged preparation hash and canonical selectors; version changes need a fresh acknowledgement", async () => {
  const receipt: PublicationReceipt = { tag: "1.2.3", commit_sha: "a".repeat(40), candidate_sha256: preparation.candidate_sha256 };
  const onPrepare = vi.fn<(command: PreparePublication) => Promise<PublicationPreparation>>().mockResolvedValue(preparation);
  const onPublish = vi.fn<(command: PublishPublication) => Promise<PublicationReceipt>>().mockResolvedValue(receipt);
  const onPublished = vi.fn();
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={async () => readiness}
    onPrepare={onPrepare} onPublish={onPublish} onPublished={onPublished} />);
  await reviewCurrentQuestion();
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await screen.findByText("threads.publicationChecks");
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  await waitFor(() => expect(screen.getByLabelText("threads.acknowledgePublication")).not.toBeDisabled());
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.3" } });
  expect(screen.getByRole("button", { name: "threads.publish" })).toBeDisabled();
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publish" }));
  await waitFor(() => expect(onPublished).toHaveBeenCalledWith(receipt, onPublish.mock.calls[0][0]));
  expect(onPublish.mock.calls[0][0]).toEqual({ expected_revision: thread.revision, draft_item_id: model.origin!.item_id, draft_revision: model.origin!.draft_revision,
    expected_head_sha: preparation.expected_head_sha, acknowledgement_sha256: preparation.acknowledgement_sha256, operation_id: expect.stringMatching(/^publish_/), version: "1.2.3" });
});

test("an in-flight preparation cannot restore an acknowledgement after its reviewed question changes", async () => {
  let resolve!: (value: PublicationPreparation) => void;
  const promise = new Promise<PublicationPreparation>(complete => { resolve = complete; });
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={async () => readiness}
    onPrepare={() => promise} onPublish={vi.fn()} />);
  await reviewCurrentQuestion();
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "false" } });
  await act(async () => resolve(preparation));
  expect(screen.queryByText("threads.publicationChecks")).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.publish" })).toBeNull();
});

test("preparing again revokes source acknowledgement and publishes only the new acknowledgement hash", async () => {
  const second = { ...preparation, acknowledgement_sha256: "9".repeat(64), candidate_sha256: "8".repeat(64) };
  const onPrepare = vi.fn().mockResolvedValueOnce(preparation).mockResolvedValueOnce(second);
  const onPublish = vi.fn().mockResolvedValue({ tag: "1.2.3", commit_sha: "a".repeat(40), candidate_sha256: second.candidate_sha256 });
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={async () => readiness}
    onPrepare={onPrepare} onPublish={onPublish} />);
  await reviewCurrentQuestion();
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await screen.findByText("threads.publicationChecks");
  fireEvent.change(screen.getByLabelText("threads.publicationVersion"), { target: { value: "1.2.3" } });
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  await waitFor(() => expect(screen.getByLabelText("threads.acknowledgePublication")).not.toBeDisabled());
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  expect(screen.getByRole("button", { name: "threads.publish" })).not.toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await waitFor(() => expect(onPrepare).toHaveBeenCalledTimes(2));
  await screen.findByText("threads.publicationChecks");
  expect(screen.getByLabelText("threads.acknowledgePublication")).not.toBeChecked();
  expect(screen.getByLabelText("threads.acknowledgePublication")).toBeDisabled();
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  await waitFor(() => expect(screen.getByLabelText("threads.acknowledgePublication")).not.toBeDisabled());
  fireEvent.click(screen.getByLabelText("threads.acknowledgePublication"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publish" }));
  await waitFor(() => expect(onPublish).toHaveBeenCalledTimes(1));
  expect(onPublish.mock.calls[0][0].acknowledgement_sha256).toBe(second.acknowledgement_sha256);
});

test("an older thread's readiness cannot appear after switching to a thread with the same revision and draft ID", async () => {
  let resolveOld!: (value: PublicationReadiness) => void;
  const oldRequest = new Promise<PublicationReadiness>(resolve => { resolveOld = resolve; });
  const onReadiness = vi.fn().mockReturnValueOnce(oldRequest).mockResolvedValue({ ...readiness,
    questions: [{ ...readiness.questions[0], question: "New thread question" }] });
  const props = { shapeReviewText: "shape source", onReadiness, onPrepare: vi.fn(), onPublish: vi.fn() };
  const view = render(<ThreadPublicationPanel modelReference={model} thread={thread} {...props} />);
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  expect(onReadiness).toHaveBeenCalledTimes(1);

  view.rerender(<ThreadPublicationPanel modelReference={{ ...model, origin: { ...model.origin!, thread_id: "t2" } }} thread={{ ...thread, thread_id: "t2" }} {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  expect(await screen.findByText("New thread question")).toBeTruthy();
  await act(async () => resolveOld({ ...readiness,
    questions: [{ ...readiness.questions[0], question: "Old thread question" }] }));
  expect(screen.queryByText("Old thread question")).toBeNull();
  expect(screen.getByText("New thread question")).toBeTruthy();
});

test("changing a reviewed answer invalidates the prepared publication acknowledgement", async () => {
  const onReadiness = vi.fn().mockResolvedValue(readiness);
  const onPrepare = vi.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: { "model.ttl": "e".repeat(64) }, owned_source_review: { "model.ttl": "<urn:a> <urn:b> <urn:c> ." },
    report: { syntax: { status: "passed" } } });
  const onPublish = vi.fn();
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={onReadiness}
    onPrepare={onPrepare} onPublish={onPublish} />);
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findAllByText("Is X?");
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "false" } });
  fireEvent.click(screen.getAllByRole("button", { name: "threads.confirmReviewedAnswer" })[0]);
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await waitFor(() => expect(onPrepare).toHaveBeenCalledTimes(1));
  expect(onPrepare.mock.calls[0][0].reviewed_cqs[0].ask).toBe(false);
  expect(onPrepare.mock.calls[0][0].reviewed_cqs[0].reviewed_revision).toMatch(/^review_/);
  expect(onPrepare.mock.calls[0][0].shapes_review_revision).toMatch(/^review_/);
  await screen.findByText("threads.publicationChecks");
  expect((screen.getByLabelText("threads.acknowledgePublication") as HTMLInputElement).disabled).toBe(true);
  fireEvent.click(screen.getByText("threads.ownedSourceReview"));
  expect(screen.getByText("<urn:a> <urn:b> <urn:c> .")).toBeTruthy();
  await waitFor(() => expect((screen.getByLabelText("threads.acknowledgePublication") as HTMLInputElement).disabled).toBe(false));
  fireEvent.change(screen.getByLabelText("threads.reviewedAnswer"), { target: { value: "true" } });
  expect(screen.queryByText("threads.publicationChecks")).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.publish" })).toBeNull();
  expect(onPublish).not.toHaveBeenCalled();
});

test("reviewer can explicitly approve zero SELECT rows, including on an accepted fixture", async () => {
  const onPrepare = vi.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: {}, owned_source_review: {}, report: {} });
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={async () => ({ ...readiness,
    questions: [{ ...readiness.questions[0], scope: "document", query_kind: "SELECT", variables: ["person"] }],
    accepted_fixture_ids: ["fixture1"], required_fixture_question_ids: ["q1"] })}
    onPrepare={onPrepare} onPublish={vi.fn()} />);
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findAllByText("Is X?");
  fireEvent.change(screen.getAllByLabelText("threads.selectOutcome")[0], { target: { value: "empty" } });
  fireEvent.click(screen.getAllByRole("button", { name: "threads.confirmReviewedAnswer" })[0]);
  fireEvent.click(screen.getByText("threads.acceptedFixtureReview"));
  fireEvent.change(screen.getAllByLabelText("threads.selectOutcome")[1], { target: { value: "empty" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await waitFor(() => expect(onPrepare).toHaveBeenCalledTimes(1));
  expect(onPrepare.mock.calls[0][0].reviewed_cqs[0]).toEqual({ question_id: "q1",
    reviewed_revision: expect.stringMatching(/^review_/), rows: [] });
  expect(onPrepare.mock.calls[0][0].reviewed_fixture_cqs[0]).toEqual({ fixture_id: "fixture1", question_id: "q1",
    reviewed_revision: expect.stringMatching(/^review_/), rows: [] });
});

test("existing catalogue questions require separate current-sample reviews", async () => {
  const onPrepare = vi.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: {}, owned_source_review: {}, report: {} });
  render(<ThreadPublicationPanel modelReference={model} thread={thread} shapeReviewText="shape source" onReadiness={async () => ({
    ...readiness, existing_questions: [
      { question_id: "known-ask", question: "Earlier ASK?", query: "ASK { ?s ?p ?o }", scope: "document", variables: [], query_kind: "ASK" },
      { question_id: "known-select", question: "Earlier rows?", query: "SELECT ?s WHERE { ?s ?p ?o }",
        scope: "document", query_kind: "SELECT", variables: ["s"] },
    ],
  })} onPrepare={onPrepare} onPublish={vi.fn()} />);
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  await screen.findByText("Earlier ASK?");
  fireEvent.change(screen.getAllByLabelText("threads.reviewedAnswer")[0], { target: { value: "true" } });
  fireEvent.click(screen.getAllByRole("button", { name: "threads.confirmReviewedAnswer" })[0]);
  fireEvent.click(screen.getByText("threads.currentSampleReview"));
  fireEvent.change(screen.getAllByLabelText("threads.reviewedAnswer")[1], { target: { value: "false" } });
  fireEvent.click(screen.getAllByRole("button", { name: "threads.confirmReviewedAnswer" })[0]);
  fireEvent.change(screen.getByLabelText("threads.selectOutcome"), { target: { value: "empty" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.confirmReviewedAnswer" }));
  fireEvent.click(screen.getByText("threads.proposedShapes"));
  fireEvent.click(screen.getByLabelText("threads.confirmShapeReview"));
  fireEvent.click(screen.getByRole("button", { name: "threads.preparePublication" }));
  await waitFor(() => expect(onPrepare).toHaveBeenCalledTimes(1));
  expect(onPrepare.mock.calls[0][0].reviewed_cqs[0].question_id).toBe("q1");
  expect(onPrepare.mock.calls[0][0].current_sample_cqs).toEqual([
    { question_id: "known-ask", reviewed_revision: expect.stringMatching(/^review_/), ask: false },
    { question_id: "known-select", reviewed_revision: expect.stringMatching(/^review_/), rows: [] },
  ]);
  await screen.findByText("threads.publicationChecks");
  fireEvent.change(screen.getAllByLabelText("threads.reviewedAnswer")[1], { target: { value: "true" } });
  expect(screen.queryByText("threads.publicationChecks")).toBeNull();
});
