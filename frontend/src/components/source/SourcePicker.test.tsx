import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import SourcePicker from "./SourcePicker";

const mockRecords = jest.fn();
const mockFetchJSON = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => ({ records: mockRecords }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const record = (id: string) => ({ document_id: id, preview: `Preview ${id}`,
  current: { project_id: "p", corpus_id: "c", document_id: id, revision: "r1", text_sha256: "a".repeat(64) } });

beforeEach(() => jest.clearAllMocks());

test("keyboard selection uses the scoped server result and skips already linked IDs", async () => {
  mockRecords.mockResolvedValue({ items: [record("a"), record("b")], next_after: null });
  const onSelect = jest.fn().mockResolvedValue(true);
  render(<SourcePicker label="Find source" excludeIds={["a"]} onSelect={onSelect} />);
  const input = screen.getByRole("combobox", { name: "Find source" });
  fireEvent.focus(input);
  expect(await screen.findByRole("option", { name: /b/ })).toBeInTheDocument();
  expect(screen.queryByRole("option", { name: /Preview a/ })).not.toBeInTheDocument();
  fireEvent.keyDown(input, { key: "ArrowDown" });
  expect(input).toHaveAttribute("aria-activedescendant");
  fireEvent.keyDown(input, { key: "Enter" });
  await waitFor(() => expect(onSelect).toHaveBeenCalledWith(record("b")));
  await waitFor(() => expect(input).toHaveAttribute("aria-expanded", "false"));
});

test("a changed prefix aborts and discards an older response", async () => {
  const pending: Array<(value: unknown) => void> = [];
  mockRecords.mockImplementation(() => new Promise(resolve => pending.push(resolve)));
  render(<SourcePicker label="Find source" onSelect={jest.fn()} />);
  const input = screen.getByRole("combobox");
  fireEvent.focus(input);
  await waitFor(() => expect(mockRecords).toHaveBeenCalledTimes(1));
  const firstSignal = mockRecords.mock.calls[0][0].signal;
  fireEvent.change(input, { target: { value: "new" } });
  await waitFor(() => expect(mockRecords).toHaveBeenCalledTimes(2));
  expect(firstSignal.aborted).toBe(true);
  await act(async () => { pending[1]({ items: [record("new-1")], next_after: null }); });
  expect(screen.getByRole("option", { name: /new-1/ })).toBeInTheDocument();
  await act(async () => { pending[0]({ items: [record("old-1")], next_after: null }); });
  expect(screen.queryByRole("option", { name: /old-1/ })).not.toBeInTheDocument();
});

test("next page keeps the prefix and cursor", async () => {
  mockRecords.mockResolvedValueOnce({ items: [record("a1")], next_after: "cursor" })
    .mockResolvedValueOnce({ items: [record("a2")], next_after: null });
  render(<SourcePicker label="Find source" onSelect={jest.fn()} />);
  fireEvent.focus(screen.getByRole("combobox"));
  await screen.findByRole("option", { name: /a1/ });
  fireEvent.click(screen.getByRole("button", { name: "corpus.searchMore" }));
  await screen.findByRole("option", { name: /a2/ });
  expect(mockRecords.mock.calls[1][0]).toMatchObject({ q: "", after: "cursor", limit: 20 });
});

test("focus leaving the picker closes suggestions and aborts its request", async () => {
  mockRecords.mockImplementation(() => new Promise(() => {}));
  render(<><SourcePicker label="Find source" onSelect={jest.fn()} /><button>Elsewhere</button></>);
  const input = screen.getByRole("combobox");
  fireEvent.focus(input);
  await waitFor(() => expect(mockRecords).toHaveBeenCalledTimes(1));
  const signal = mockRecords.mock.calls[0][0].signal;
  fireEvent.blur(input, { relatedTarget: screen.getByRole("button", { name: "Elsewhere" }) });
  expect(input).toHaveAttribute("aria-expanded", "false");
  expect(signal.aborted).toBe(true);
});
