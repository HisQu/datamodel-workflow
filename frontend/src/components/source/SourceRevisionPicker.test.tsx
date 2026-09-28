import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import SourceRevisionPicker from "./SourceRevisionPicker";

const mockHistory = jest.fn();
const mockRevision = jest.fn();
const mockFetchJSON = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/sourceRevisions", () => ({ sourceRevisionApi: () => ({ history: mockHistory, revision: mockRevision }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const ref = (revision: string) => ({ project_id: "p", corpus_id: "c", document_id: "doc",
  revision, text_sha256: revision.repeat(64).slice(0, 64) });
const record = { document_id: "doc", preview: "text", current: ref("current") };
const summary = (revision: string) => ({ document: ref(revision), parent: null, author_id: "a",
  reason: "correction", created_at: "2026-01-01", origin: "edit" });
const view = (revision: string) => ({ revision: { ...summary(revision), sections: ["text"] },
  current: ref("current"), original: ref("old"), can_edit: false, activated: true, derivative_recipes: [] });

beforeEach(() => {
  jest.clearAllMocks();
  mockHistory.mockResolvedValue({ items: [summary("current"), summary("old")], next_before: null });
  mockRevision.mockImplementation((revision: string) => Promise.resolve(view(revision)));
});

test("current selection verifies and returns the exact selected document reference", async () => {
  const onSelect = jest.fn();
  render(<SourceRevisionPicker record={record} onSelect={onSelect} onCancel={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "sourcePicker.selectCurrent" }));
  await waitFor(() => expect(onSelect).toHaveBeenCalledWith(ref("current")));
  expect(mockRevision).toHaveBeenCalledWith("current");
});

test("an older revision requires explicit choice and keeps its exact hash", async () => {
  const onSelect = jest.fn();
  render(<SourceRevisionPicker record={record} onSelect={onSelect} onCancel={jest.fn()} />);
  fireEvent.click(screen.getByText("sourcePicker.olderRevisions"));
  const chooseOld = await screen.findByRole("button", { name: "sourcePicker.selectRevision" });
  expect(onSelect).not.toHaveBeenCalled();
  fireEvent.click(chooseOld);
  await waitFor(() => expect(onSelect).toHaveBeenCalledWith(ref("old")));
});

test("older revisions use the server history cursor without changing the current choice", async () => {
  mockHistory.mockResolvedValueOnce({ items: [summary("current")], next_before: "page-2" })
    .mockResolvedValueOnce({ items: [summary("old")], next_before: null });
  const onSelect = jest.fn();
  render(<SourceRevisionPicker record={record} onSelect={onSelect} onCancel={jest.fn()} />);
  fireEvent.click(screen.getByText("sourcePicker.olderRevisions"));
  fireEvent.click(await screen.findByRole("button", { name: "sourceRevisions.loadOlder" }));
  await screen.findByRole("button", { name: "sourcePicker.selectRevision" });
  expect(mockHistory).toHaveBeenNthCalledWith(2, "page-2");
  expect(onSelect).not.toHaveBeenCalled();
});

test("a changed or mismatched revision never substitutes the returned reference", async () => {
  mockRevision.mockResolvedValue(view("other"));
  const onSelect = jest.fn();
  render(<SourceRevisionPicker record={record} onSelect={onSelect} onCancel={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "sourcePicker.selectCurrent" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("sourcePicker.referenceMismatch");
  expect(onSelect).not.toHaveBeenCalled();
});

test("an unactivated source revision cannot become prompt material", async () => {
  mockRevision.mockResolvedValue({ ...view("current"), activated: false });
  const onSelect = jest.fn();
  render(<SourceRevisionPicker record={record} onSelect={onSelect} onCancel={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "sourcePicker.selectCurrent" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("sourcePicker.notPublished");
  expect(onSelect).not.toHaveBeenCalled();
});
