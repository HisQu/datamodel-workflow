import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import ThreadPublicationPanel from "./ThreadPublicationPanel";
import { PublicationReadiness, Thread } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
let serial = 0;
beforeEach(() => { Object.defineProperty(globalThis, "crypto", { configurable: true,
  value: { randomUUID: () => `review-${++serial}` } }); });

const thread: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "t1", task: "datamodel", branch: "main", documents: [],
  status: "accepted", revision: 7, current_draft: { item_id: "draft1", revision: 1 },
  created_at: "", updated_at: "" };
const readiness: PublicationReadiness = { expected_head_sha: "a".repeat(40), expected_revision: 7,
  draft_item_id: "draft1", draft_revision: 1, questions: [{ question_id: "q1", question: "Is X?",
    query: "ASK { ?s ?p ?o }", scope: "document", variables: [], query_kind: "ASK" }], accepted_fixture_ids: [],
  existing_questions: [],
  required_fixture_question_ids: [], shape_review_status: "requires_explicit_review", blockers: [] };

test("an older thread's readiness cannot appear after switching to a thread with the same revision and draft ID", async () => {
  let resolveOld!: (value: PublicationReadiness) => void;
  const oldRequest = new Promise<PublicationReadiness>(resolve => { resolveOld = resolve; });
  const onReadiness = jest.fn().mockReturnValueOnce(oldRequest).mockResolvedValue({ ...readiness,
    questions: [{ ...readiness.questions[0], question: "New thread question" }] });
  const props = { shapeReviewText: "shape source", onReadiness, onPrepare: jest.fn(), onPublish: jest.fn() };
  const view = render(<ThreadPublicationPanel thread={thread} {...props} />);
  fireEvent.click(screen.getByText("threads.publicationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  expect(onReadiness).toHaveBeenCalledTimes(1);

  view.rerender(<ThreadPublicationPanel thread={{ ...thread, _id: "t2" }} {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.publicationCheck" }));
  expect(await screen.findByText("New thread question")).toBeTruthy();
  await act(async () => resolveOld({ ...readiness,
    questions: [{ ...readiness.questions[0], question: "Old thread question" }] }));
  expect(screen.queryByText("Old thread question")).toBeNull();
  expect(screen.getByText("New thread question")).toBeTruthy();
});

test("changing a reviewed answer invalidates the prepared publication acknowledgement", async () => {
  const onReadiness = jest.fn().mockResolvedValue(readiness);
  const onPrepare = jest.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: { "model.ttl": "e".repeat(64) }, owned_source_review: { "model.ttl": "<urn:a> <urn:b> <urn:c> ." },
    report: { syntax: { status: "passed" } } });
  const onPublish = jest.fn();
  render(<ThreadPublicationPanel thread={thread} shapeReviewText="shape source" onReadiness={onReadiness}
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
  const onPrepare = jest.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: {}, owned_source_review: {}, report: {} });
  render(<ThreadPublicationPanel thread={thread} shapeReviewText="shape source" onReadiness={async () => ({ ...readiness,
    questions: [{ ...readiness.questions[0], scope: "document", query_kind: "SELECT", variables: ["person"] }],
    accepted_fixture_ids: ["fixture1"], required_fixture_question_ids: ["q1"] })}
    onPrepare={onPrepare} onPublish={jest.fn()} />);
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
  const onPrepare = jest.fn().mockResolvedValue({ candidate_sha256: "c".repeat(64),
    acknowledgement_sha256: "d".repeat(64), expected_head_sha: readiness.expected_head_sha,
    source_and_output_hashes: {}, owned_source_review: {}, report: {} });
  render(<ThreadPublicationPanel thread={thread} shapeReviewText="shape source" onReadiness={async () => ({
    ...readiness, existing_questions: [
      { question_id: "known-ask", question: "Earlier ASK?", query: "ASK { ?s ?p ?o }", scope: "document", variables: [], query_kind: "ASK" },
      { question_id: "known-select", question: "Earlier rows?", query: "SELECT ?s WHERE { ?s ?p ?o }",
        scope: "document", query_kind: "SELECT", variables: ["s"] },
    ],
  })} onPrepare={onPrepare} onPublish={jest.fn()} />);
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
