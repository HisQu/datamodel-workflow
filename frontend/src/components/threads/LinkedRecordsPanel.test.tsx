import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Thread } from "../../threads/types";
import LinkedRecordsPanel from "./LinkedRecordsPanel";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, vars?: Record<string, unknown>) =>
  key + (vars?.revision ? ` ${vars.revision}` : "") }) }));

const thread: Thread = {
  _id: "t1", owner_id: "editor", task: "datamodel", branch: "main", status: "needs_input", revision: 3,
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
  const rendered = render(<LinkedRecordsPanel {...props} thread={thread} busy={true} />);
  fireEvent.click(screen.getByText("threads.manageRecords"));
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
  rendered.rerender(<LinkedRecordsPanel {...props} thread={{ ...thread, current_draft: { item_id: "d1", revision: 1 } }} busy={false} />);
  expect(screen.getByText("threads.refreshSources")).toBeDisabled();
});
