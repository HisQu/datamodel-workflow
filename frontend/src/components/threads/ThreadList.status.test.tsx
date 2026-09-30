import React from "react";
import { render, screen } from "@testing-library/react";
import ThreadList from "./ThreadList";
import { Thread } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const base: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "one", task: "annotation", branch: "main", status: "needs_input",
  revision: 1, documents: [], current_draft: null, created_at: "2026-09-25T00:00:00Z",
  updated_at: "2026-09-25T00:00:00Z" };

test("list shows action, completed and queued status with the same text badges as detail", () => {
  render(<ThreadList threads={[base, { ...base, _id: "two", task: "datamodel", status: "accepted" },
    { ...base, _id: "three", status: "queued" }]} loading={false} loadingMore={false}
    hasMore={false} error={null} query="" onQueryChange={jest.fn()} onSelect={jest.fn()}
    onNew={jest.fn()} onRetry={jest.fn()} onLoadMore={jest.fn()} />);
  expect(screen.getByText("threads.status.needs_input")).toBeTruthy();
  expect(screen.getByText("threads.status.reviewed")).toBeTruthy();
  expect(screen.getByText("threads.status.queued")).toBeTruthy();
  expect(screen.getAllByRole("button")).toHaveLength(4);
});
