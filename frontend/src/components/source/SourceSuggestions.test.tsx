import React, { useState } from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import SourceSuggestions from "./SourceSuggestions";

const mockRecords = jest.fn();
const mockFetchJSON = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => ({ records: mockRecords }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const record = (id: string) => ({ document_id: id, preview: `Preview ${id}`,
  current: { project_id: "p", corpus_id: "c", document_id: id, revision: "r1", text_sha256: "a".repeat(64) } });

test("a typed @prefix drives the same scoped suggestions and keyboard choice in a prompt textarea", async () => {
  mockRecords.mockResolvedValue({ items: [record("atlas-1")], next_after: null });
  const selected = jest.fn();
  function Prompt() {
    const [text, setText] = useState("");
    const [open, setOpen] = useState(false);
    const prefix = text.match(/@([\w-]*)$/)?.[1] ?? "";
    return <SourceSuggestions query={prefix} open={open} onClose={() => setOpen(false)} onSelect={selected}>
      {({ comboboxProps, handleKeyDown }) => <textarea aria-label="Prompt" value={text} {...comboboxProps}
        onChange={event => { setText(event.target.value); setOpen(event.target.value.includes("@")); }}
        onKeyDown={handleKeyDown} />}
    </SourceSuggestions>;
  }
  render(<Prompt />);
  const textarea = screen.getByRole("combobox", { name: "Prompt" });
  fireEvent.change(textarea, { target: { value: "Read @atlas" } });
  await waitFor(() => expect(mockRecords).toHaveBeenCalledWith(expect.objectContaining({ q: "atlas" })));
  expect(await screen.findByRole("option", { name: /atlas-1/ })).toBeInTheDocument();
  fireEvent.keyDown(textarea, { key: "ArrowDown" });
  fireEvent.keyDown(textarea, { key: "Enter" });
  await waitFor(() => expect(selected).toHaveBeenCalledWith(record("atlas-1")));
  await waitFor(() => expect(textarea).toHaveAttribute("aria-expanded", "false"));
});
