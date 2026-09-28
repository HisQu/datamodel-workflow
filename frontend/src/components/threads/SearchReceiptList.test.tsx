import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import SearchReceiptList from "./SearchReceiptList";
import { searchReceipts } from "../../threads/search";

jest.mock("react-i18next", () => ({ useTranslation: () => ({
  t: (key: string, values?: { query?: string; revision?: string; defaultValue?: string }) =>
    key === "threads.searchReceiptTitle" ? `Searched "${values?.query}"` :
    key === "threads.searchReceiptRevision" ? `revision ${values?.revision}` :
    values?.defaultValue ?? key,
}) }));

const source = (id: string, revision: string, text: string) => ({
  source_id: `search-${id}`,
  document: { project_id: "p", corpus_id: "c", document_id: id, revision, text_sha256: "a".repeat(64) },
  text,
  segments: [],
});
export const receipt = {
  project_id: "p", corpus_id: "c", query: "  Alice Court  ", normalized_query: "alice court",
  query_mode: "terms_any", ranking: "text_score_desc", limit: 3, visibility_version: 7,
  candidate_count: 2, candidate_cap: 20, incomplete: true,
  omission_reasons: ["result_limit"],
  hits: [
    { source: source("Alice", "revision-alice-12345678", "Frozen Alice text"), score: 4 },
    { source: source("Bob", "revision-bob-87654321", "Frozen Bob text"), score: 2 },
  ],
};
export const transcript = [
  { role: "assistant", tool_calls: [{ id: "call-1", name: "corpus_search", arguments: { query: receipt.query } }] },
  { role: "tool", tool_call_id: "call-1", content: JSON.stringify(receipt) },
];

test("paired search reply shows ordered exact revisions, incomplete reason, and current-record action", async () => {
  const onOpenDocument = jest.fn();
  render(<SearchReceiptList transcript={transcript} onOpenDocument={onOpenDocument} />);
  expect(screen.getByRole("heading", { level: 4 }).textContent).toBe('Searched "  Alice Court  "');
  const rows = screen.getAllByRole("listitem");
  expect(rows.map(row => within(row).getByText(/Alice|Bob/).textContent)).toEqual(["Alice", "Bob"]);
  expect(rows[0].textContent).toContain("12345678");
  expect(rows[0].textContent).not.toContain("Frozen Alice text");
  expect(screen.queryByText(/Frozen Alice text/)).toBeNull();
  expect(screen.getByText("threads.searchOmission.other")).toBeTruthy();
  expect(screen.queryByText(/threads.searchReceiptIncomplete/)).toBeNull();
  expect(rows[0].textContent).toContain("12345678 threads.searchReceiptOpenCurrent");
  fireEvent.click(within(rows[0]).getByRole("button", { name: "threads.searchReceiptOpenCurrent" }));
  expect(onOpenDocument).toHaveBeenCalledWith("Alice");
  fireEvent.click(screen.getByText("threads.searchReceiptExact"));
  await waitFor(() => expect(screen.getByText(/Frozen Alice text/)).toBeTruthy());
  expect(screen.getByText(/revision-alice-12345678/)).toBeTruthy();
});

test("unpaired, unrelated, and malformed tool replies do not create search history", () => {
  const malformed = { ...receipt, hits: [{ source: { ...receipt.hits[0].source, document: null }, score: 1 }] };
  const messages = [
    { role: "tool", tool_call_id: "call-1", content: JSON.stringify(receipt) },
    { role: "assistant", tool_calls: [{ id: "other", name: "other_tool" }] },
    { role: "tool", tool_call_id: "other", content: JSON.stringify(receipt) },
    { role: "assistant", tool_calls: [{ id: "bad", name: "corpus_search" }] },
    { role: "tool", tool_call_id: "bad", content: JSON.stringify(malformed) },
  ];
  expect(searchReceipts(messages)).toEqual([]);
  const { container } = render(<SearchReceiptList transcript={messages} />);
  expect(container.textContent).toBe("");
  expect(searchReceipts(undefined)).toEqual([]);
});
