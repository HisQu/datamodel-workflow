import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import ThreadPublicationPanel from "./ThreadPublicationPanel";
import { PublicationReadiness, Thread } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
let serial = 0;
beforeEach(() => { Object.defineProperty(globalThis, "crypto", { configurable: true,
  value: { randomUUID: () => `review-${++serial}` } }); });

const thread: Thread = { _id: "t1", task: "datamodel", branch: "main", documents: [],
  status: "accepted", revision: 7, current_draft: { item_id: "draft1", revision: 1 },
  created_at: "", updated_at: "" };
const readiness: PublicationReadiness = { expected_head_sha: "a".repeat(40), expected_revision: 7,
  draft_item_id: "draft1", draft_revision: 1, questions: [{ question_id: "q1", question: "Is X?",
    query: "ASK { ?s ?p ?o }", query_kind: "ASK" }], accepted_fixture_ids: [],
  required_fixture_question_ids: [], shape_review_status: "requires_explicit_review", blockers: [] };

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
    questions: [{ ...readiness.questions[0], query_kind: "SELECT", variables: ["person"] }],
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
