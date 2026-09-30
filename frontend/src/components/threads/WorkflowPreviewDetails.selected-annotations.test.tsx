import { fixturePromptSource } from "../../threads/testFixtures";
import React from "react";
import { render, screen } from "@testing-library/react";
import { WorkflowPreview } from "../../threads/types";
import WorkflowPreviewDetails from "./WorkflowPreviewDetails";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { revision?: number }) =>
  values?.revision === undefined ? key : `${key} ${values.revision}` }) }));

test("a prepared model preview identifies its selected accepted annotation and exact provenance", () => {
  const document = { project_id: "project", corpus_id: "corpus", document_id: "RG-1",
    revision: "r7", text_sha256: "d".repeat(64) };
  const preview: WorkflowPreview = {
    task: "datamodel", prepared_input_sha256: "p".repeat(64),
    prompt: { source: { ...fixturePromptSource, commit_sha: "c".repeat(40) }, sha256: "q".repeat(64), set_id: "recipe" },
    selection: { model: "test", provider: "test" }, sources: [document], examples: [], example_actual_count: 0, example_sources: [], example_selection_warnings: [], example_selection_reason: null,
    context: { identity_sha256: null, knowledge_mode: "full", interpretation_allowed: false },
    selected_annotations: [{ source_id: "source-rg-1", document, snapshot_sha256: "s".repeat(64),
      accepted_revision: 3, content_sha256: "a".repeat(64) }],
    stages: [{ stage_id: "plan", parser: "plan", depends_on: [], status: "ready",
      inputs: { annotations: "prepared.annotations" } }],
  };
  render(<WorkflowPreviewDetails preview={preview} onClose={jest.fn()} />);
  expect(screen.getByText("threads.selectedAnnotations")).toBeTruthy();
  expect(screen.getByText(/RG-1 · r7 · threads.workflowAcceptedRevision 3/)).toBeTruthy();
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText(/threads.selectedAnnotationContent/).closest("details")?.open).toBe(false);
  expect(screen.getByText("source-rg-1")).toBeTruthy();
  expect(screen.getByText("s".repeat(64))).toBeTruthy();
  expect(screen.getByText("a".repeat(64))).toBeTruthy();
  expect(screen.getByText(/annotations ← prepared.annotations/)).toBeTruthy();
});
