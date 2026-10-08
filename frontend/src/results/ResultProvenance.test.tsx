import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import useBackendClient from "../api/useBackendClient";
import { downloadFile } from "../utils/download";
import type { components } from "../threads/api.generated";
import ResultProvenance from "./ResultProvenance";
import type { ResultProvenanceProps } from "./ResultProvenance";

jest.mock("../auth/AuthContext", () => ({ useAuth: jest.fn() }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(),
  requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../utils/download", () => ({ ...jest.requireActual("../utils/download"), downloadFile: jest.fn() }));

type Schema = components["schemas"];
const owner = "fictional-owner";
const reference: Schema["ArtifactRef"] = { kind: "model", producer_id: "draft", sha256: "a".repeat(64), origin: {
  thread_id: "fictional/thread", attempt_id: "recorded-attempt", item_id: "recorded-attempt:draft", stage_id: "draft",
  sha256: "a".repeat(64), draft_revision: 2,
} };
const provenance: Schema["ProvenanceView"] = { format: "nt", sha256: "b".repeat(64), content: "<urn:fictional:result> <urn:fictional:recorded> <urn:fictional:attempt> .\n" };
function history(ref = reference, ownerId = owner) {
  return { prepared: { run_id: ref.origin!.attempt_id, scope: { owner_id: ownerId, project_id: "fictional-project" } },
    checkpoints: [{ ordinal: 1, run_id: ref.origin!.attempt_id, step_id: ref.origin!.stage_id,
      result: { reference: ref, payload: {}, report: { valid: true } } }] };
}
function response<T>(data: T) { return { data, response: { ok: true, status: 200 } }; }
function denied() { return { error: { detail: "Fictional producer context is private." }, response: { ok: false, status: 403 } }; }
let post: jest.Mock;
let get: jest.Mock;
let queries: QueryClient;
beforeEach(() => {
  (useAuth as jest.Mock).mockReturnValue({ userId: owner, isAuthenticated: true });
  post = jest.fn(async () => response(history())); get = jest.fn(async () => response(provenance));
  (useBackendClient as jest.Mock).mockReturnValue({ POST: post, GET: get });
  (downloadFile as jest.Mock).mockClear();
  queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
afterEach(() => queries.clear());
function provenanceView(extra: Partial<ResultProvenanceProps> = {}) {
  const props = { reference, branch: "fictional-branch", ...extra };
  const element = (next: ResultProvenanceProps) => <QueryClientProvider client={queries}><ResultProvenance {...next} /></QueryClientProvider>;
  const utils = render(element(props));
  return { ...utils, change: (next: Partial<ResultProvenanceProps>) => utils.rerender(element({ ...props, ...next })) };
}

test("only clicking verifies exact owned history then downloads through the supported draft route", async () => {
  provenanceView();
  fireEvent.click(screen.getByText("Provenance"));
  expect(post).not.toHaveBeenCalled(); expect(get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  await waitFor(() => expect(downloadFile).toHaveBeenCalledTimes(1));
  expect(post).toHaveBeenCalledWith("/api/results/history", { body: reference, signal: expect.any(AbortSignal) });
  expect(get).toHaveBeenCalledWith("/api/threads/{thread_id}/drafts/{draft_item_id}/provenance", {
    params: { path: { thread_id: "fictional/thread", draft_item_id: "recorded-attempt:draft" }, query: { revision: 2 } }, signal: expect.any(AbortSignal),
  });
  expect(post.mock.invocationCallOrder[0]).toBeLessThan(get.mock.invocationCallOrder[0]);
  const download = (downloadFile as jest.Mock).mock.calls[0][0];
  expect(download.filename).toBe("draft-provenance_fictional-thread_recorded-attempt-draft_r2.nt");
  expect(download.content).toBeInstanceOf(Blob);
  expect(download.content.type).toBe("application/n-triples");
  const reader = new FileReader();
  const text = new Promise(resolve => { reader.onload = () => resolve(reader.result); });
  reader.readAsText(download.content); expect(await text).toBe(provenance.content);
});

test.each([
  { ...history(), prepared: { ...history().prepared, scope: { owner_id: "different-fictional-owner", project_id: "fictional-project" } } },
  { ...history(), prepared: { ...history().prepared, run_id: "latest-attempt" } },
  { ...history(), checkpoints: [{ ...history().checkpoints[0], ordinal: 2 }] },
  history({ ...reference, origin: { ...reference.origin!, item_id: "another-item" } }),
])("refuses mismatched ownership, attempt, revision or checkpoint identity before export", async returned => {
  post.mockResolvedValue(response(returned)); provenanceView();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("owned recorded context does not match");
  expect(get).not.toHaveBeenCalled(); expect(downloadFile).not.toHaveBeenCalled();
});

test("grant-only context denial never invokes a producer export", async () => {
  post.mockResolvedValue(denied()); provenanceView();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 403");
  expect(get).not.toHaveBeenCalled(); expect(downloadFile).not.toHaveBeenCalled();
});

test("export policy errors remain local and a later click retries the same exact context", async () => {
  get.mockResolvedValueOnce(denied()); provenanceView();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 403");
  expect(downloadFile).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  await waitFor(() => expect(downloadFile).toHaveBeenCalledTimes(1));
  expect(post).toHaveBeenCalledTimes(2); expect(get).toHaveBeenCalledTimes(2);
});

test("malformed provenance responses cannot trigger a download", async () => {
  get.mockResolvedValue(response({ ...provenance, format: "json" })); provenanceView();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("threads.provenanceUnavailable");
  expect(downloadFile).not.toHaveBeenCalled();
});

test.each(["history", "export"] as const)("account changes discard a delayed %s response", async phase => {
  let complete!: (value: unknown) => void;
  (phase === "history" ? post : get).mockImplementationOnce(() => new Promise(resolve => { complete = resolve; }));
  const view = provenanceView();
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  await waitFor(() => expect(phase === "history" ? post : get).toHaveBeenCalledTimes(1));
  (useAuth as jest.Mock).mockReturnValue({ userId: "another-fictional-owner", isAuthenticated: true });
  view.change({});
  await act(async () => { complete(response(phase === "history" ? history() : provenance)); });
  expect(downloadFile).not.toHaveBeenCalled();
  expect(get).toHaveBeenCalledTimes(phase === "history" ? 0 : 1);
});

test("an incomplete saved origin remains explicit and makes no guessed revision request", () => {
  provenanceView({ reference: { ...reference, origin: { ...reference.origin!, draft_revision: null } } });
  expect(screen.getByText(/requires an exact recorded draft revision/)).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(post).not.toHaveBeenCalled(); expect(get).not.toHaveBeenCalled();
});
