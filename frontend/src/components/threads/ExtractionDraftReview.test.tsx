import { assertionEvidence, extractionOutput } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ExtractionDraftReview from "./ExtractionDraftReview";
import { ExtractionDraft } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const evidence = (quote: string) => (assertionEvidence({ source_id: "source-1", segment_id: "header", start: 0, end: quote.length,
  quote, subject_iri: "s", predicate_iri: "p", object: { kind: "uri", value: "o" }, basis: "explicit" as const }));
const content: ExtractionDraft = extractionOutput({ kind: "extraction", schema_version: 1, status: "proposed",
  candidate_sha256: "a".repeat(64), run_input_sha256: "b".repeat(64),
  proposal: { summary: "Summary", abox: "", evidence: [evidence("Alice"), evidence("Bob")] },
  report: { valid: true, issues: [] }, checker_report: null, unassessed_cqs: [], interpretation_present: false });

test("the compact action sends the chosen saved evidence and reason, and invalidates an unmounted request", () => {
  const onDiscussModel = jest.fn(async (_index: number, _reason: string, _current: () => boolean) => {});
  const view = render(<ExtractionDraftReview content={content} reviewed={false} busy={false} onDiscussModel={onDiscussModel} />);
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText("threads.discussModel").closest("details")?.open).toBe(false);
  fireEvent.click(screen.getByText("threads.discussModel"));
  fireEvent.change(screen.getByLabelText("threads.discussModelEvidence"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("threads.discussModelReason"), { target: { value: "Missing relation" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.discussModelAction" }));
  expect(onDiscussModel).toHaveBeenCalledWith(1, "Missing relation", expect.any(Function));
  const current = onDiscussModel.mock.calls[0][2];
  expect(current()).toBe(true);
  view.unmount();
  expect(current()).toBe(false);
});
