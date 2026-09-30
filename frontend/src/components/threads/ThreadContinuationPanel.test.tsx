import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import ThreadContinuationPanel from "./ThreadContinuationPanel";
import { ContinuationPreview, Thread } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

test("preview distinguishes active corrections from pending notes before continuation", async () => {
  const thread: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "t1", task: "datamodel", branch: "main", documents: [],
    status: "accepted", revision: 4, current_draft: null, created_at: "", updated_at: "" };
  const onCompact = jest.fn(async () => {});
  const onContinueNew = jest.fn(async () => {});
  render(<ThreadContinuationPanel thread={thread} busy={false} onCompact={onCompact}
    onContinueNew={onContinueNew} onPreview={async () => ({ schema_version: 1,
      original_intent: { thread_id: "t1", item_id: "initial", text: "Original request" },
      active_corrections: [{ thread_id: "t1", item_id: "correction", text: "Use second source" }],
      pending_notes: [{ thread_id: "t1", item_id: "note", text: "Unselected note" }],
      current_draft: null, questions: [], unresolved: [], source_refs: [],
    })} />);
  fireEvent.click(screen.getByText("threads.continuationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.previewContext" }));
  await screen.findByText("Original request");
  expect(screen.getByText("Use second source")).toBeTruthy();
  expect(screen.queryByText("Unselected note")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.compactContext" }));
  fireEvent.click(screen.getByRole("button", { name: "threads.continueInNewThread" }));
  expect(onCompact).toHaveBeenCalledTimes(1);
  expect(onContinueNew).toHaveBeenCalledTimes(1);
});

test("a late preview from a prior thread revision is discarded", async () => {
  const thread: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "t1", task: "datamodel", branch: "main", documents: [],
    status: "accepted", revision: 4, current_draft: null, created_at: "", updated_at: "" };
  let resolveOld: (value: ContinuationPreview) => void = () => {};
  const old = new Promise<ContinuationPreview>(resolve => { resolveOld = resolve; });
  const view = render(<ThreadContinuationPanel thread={thread} busy={false} onPreview={() => old}
    onCompact={async () => {}} onContinueNew={async () => {}} />);
  fireEvent.click(screen.getByText("threads.continuationTitle"));
  fireEvent.click(screen.getByRole("button", { name: "threads.previewContext" }));
  view.rerender(<ThreadContinuationPanel thread={{ ...thread, revision: 5 }} busy={false} onPreview={() => old}
    onCompact={async () => {}} onContinueNew={async () => {}} />);
  await act(async () => { resolveOld({ schema_version: 1, original_intent: { thread_id: "t1",
    item_id: "initial", text: "Stale intent" }, active_corrections: [], pending_notes: [],
    current_draft: null, questions: [], unresolved: [], source_refs: [] }); });
  expect(screen.queryByText("Stale intent")).toBeNull();
});
