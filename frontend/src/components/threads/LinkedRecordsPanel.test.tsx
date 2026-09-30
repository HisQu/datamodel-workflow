import { artifactReviewItem, draftItem, modelReviewItem, modellingOutput } from "../../threads/testFixtures";
import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Thread, ThreadItem } from "../../threads/types";
import LinkedRecordsPanel from "./LinkedRecordsPanel";

jest.mock("../source/SourcePicker", () => ({ __esModule: true, default: () => null }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, vars?: Record<string, unknown>) =>
  key + (vars?.revision ? ` ${vars.revision}` : "") }) }));

const thread: Thread = {
  current_attempt_id: null, lane: "interactive", project_id: "rg", _id: "t1", owner_id: "editor", task: "datamodel", branch: "main", status: "needs_input", revision: 3,
  current_draft: null, created_at: "2026-09-24T00:00:00Z", updated_at: "2026-09-24T00:00:00Z",
  documents: ["A", "B"].map((id, index) => ({ project_id: "p", corpus_id: "c", document_id: id,
    revision: `r${index + 1}`, text_sha256: "a".repeat(64) })),
};

test("refresh explicitly requests current versions and keeps displayed refs on failure", async () => {
  const update = jest.fn().mockResolvedValue(false);
  render(<LinkedRecordsPanel thread={thread} busy={false} onOpenDocument={jest.fn()} onUpdateDocuments={update} />);
  fireEvent.click(screen.getByText("threads.manageRecords"));
  expect(screen.getByText("A · threads.sourceRevision r1")).toBeInTheDocument();
  fireEvent.click(screen.getByText("threads.refreshSources"));
  await waitFor(() => expect(update).toHaveBeenCalledWith(["A", "B"], ["A", "B"]));
  expect(screen.getByText("A · threads.sourceRevision r1")).toBeInTheDocument();
});

test("refresh is unavailable during work or while a draft exists", () => {
  const props = { onOpenDocument: jest.fn(), onUpdateDocuments: jest.fn().mockResolvedValue(true) };
  const view = render(<LinkedRecordsPanel {...props} thread={thread} busy={true} />);
  fireEvent.click(screen.getByText("threads.manageRecords"));
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
  view.rerender(<LinkedRecordsPanel {...props} thread={{ ...thread, current_draft: { item_id: "d1", revision: 1 } }} busy={false} />);
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
});

test("only the exact reviewed modelling draft permits explicit refresh", async () => {
  const update = jest.fn().mockResolvedValue(true);
  const draft = { item_id: "d1", revision: 2 };
  const reviewed: Thread = { ...thread, current_draft: draft };
  const receipt = (revision: number): ThreadItem => (modelReviewItem({
    item_id: `review-${revision}`, sequence: 4, type: "model_review", created_at: "",
    body: { draft_item_id: draft.item_id, draft_revision: revision, decision: "changes_requested" },
  }));
  const props = { busy: false, onOpenDocument: jest.fn(), onUpdateDocuments: update };
  const view = render(<LinkedRecordsPanel {...props} thread={reviewed} items={[receipt(1)]} />);
  fireEvent.click(screen.getByText("threads.manageRecords"));
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();

  view.rerender(<LinkedRecordsPanel {...props} thread={reviewed} items={[receipt(2)]} />);
  fireEvent.click(screen.getByText("threads.refreshSources"));
  await waitFor(() => expect(update).toHaveBeenCalledWith(["A", "B"], ["A", "B"]));

  view.rerender(<LinkedRecordsPanel {...props} thread={{ ...reviewed, task: "annotation" }} items={[receipt(2)]} />);
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
});

test("a reviewed artifact draft permits source refresh only with its exact kind and stage", async () => {
  const update = jest.fn().mockResolvedValue(true);
  const reviewed: Thread = { ...thread, current_draft: { item_id: "artifact", revision: 1 } };
  const draft: ThreadItem = draftItem({ item_id: "artifact", sequence: 2, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "tbox", schema_version: 1,
      selected_artifact_stage_id: "tbox-final" }) } });
  const receipt: ThreadItem = artifactReviewItem({ item_id: "review", sequence: 3, type: "artifact_review", created_at: "",
    body: { draft_item_id: "artifact", draft_revision: 1, artifact_kind: "tbox",
      artifact_stage_id: "tbox-final", decision: "changes_requested" } });
  const props = { thread: reviewed, busy: false, onOpenDocument: jest.fn(), onUpdateDocuments: update };
  const view = render(<LinkedRecordsPanel {...props} items={[draft, {
    ...receipt, body: { ...receipt.body, artifact_stage_id: "earlier" },
  }]} />);
  fireEvent.click(screen.getByText("threads.manageRecords"));
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
  view.rerender(<LinkedRecordsPanel {...props} items={[draft, receipt]} />);
  fireEvent.click(screen.getByText("threads.refreshSources"));
  await waitFor(() => expect(update).toHaveBeenCalledWith(["A", "B"], ["A", "B"]));
});
