import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { downloadFile } from "../../utils/download";
import ThreadDraftProvenance from "./ThreadDraftProvenance";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../utils/download", () => ({
  ...jest.requireActual("../../utils/download"), downloadFile: jest.fn(),
}));

const props = { ownerId: "alice", threadId: "thread:1", draftItemId: "draft/2", revision: 3 };

beforeEach(() => (downloadFile as jest.Mock).mockClear());

test("downloads the server's N-Triples for the exact saved draft revision", async () => {
  const get = jest.fn(async () => ({ format: "nt", sha256: "a".repeat(64), content: "<s> <p> <o> .\n" }));
  render(<ThreadDraftProvenance {...props} api={{ get } as unknown as ApiClient} />);
  expect(get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  await waitFor(() => expect(downloadFile).toHaveBeenCalledTimes(1));
  expect(get).toHaveBeenCalledWith("/api/threads/thread%3A1/drafts/draft%2F2/provenance?revision=3");
  const file = (downloadFile as jest.Mock).mock.calls[0][0];
  expect(file.filename).toBe("draft-provenance_thread-1_draft-2_r3.nt");
  expect(file.content).toBeInstanceOf(Blob);
  expect(file.content.type).toBe("application/n-triples");
  const reader = new FileReader();
  const body = new Promise<string>(resolve => { reader.onload = () => resolve(String(reader.result)); });
  reader.readAsText(file.content);
  expect(await body).toBe("<s> <p> <o> .\n");
});

test("shows a failed fetch and allows an explicit retry", async () => {
  const get = jest.fn().mockRejectedValueOnce(new Error("Download failed"))
    .mockResolvedValueOnce({ format: "nt", sha256: "b".repeat(64), content: "" });
  render(<ThreadDraftProvenance {...props} api={{ get } as unknown as ApiClient} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Download failed");
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  await waitFor(() => expect(downloadFile).toHaveBeenCalledTimes(1));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("a late response from another owner or draft cannot download private provenance", async () => {
  let resolve!: (value: { format: "nt"; sha256: string; content: string }) => void;
  const get = jest.fn(() => new Promise<{ format: "nt"; sha256: string; content: string }>(done => { resolve = done; }));
  const api = { get } as unknown as ApiClient;
  const view = render(<ThreadDraftProvenance {...props} api={api} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  view.rerender(<ThreadDraftProvenance {...props} ownerId="bob" draftItemId="new-draft" api={api} />);
  await act(async () => resolve({ format: "nt", sha256: "a".repeat(64), content: "private" }));
  expect(downloadFile).not.toHaveBeenCalled();
  expect(screen.queryByRole("alert")).toBeNull();
  expect((screen.getByRole("button", { name: "threads.downloadProvenance" }) as HTMLButtonElement).disabled).toBe(false);
});
