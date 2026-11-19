// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { decideBatchAcceptances, readBatchAcceptances, type Batch, type BatchAcceptances, type WaitingAcceptance } from "../../api/threads/batchesApi";
import type * as BatchesApi from "../../api/threads/batchesApi";
import { UiErrorException } from "../../errors/uiError";
import { WaitingResults } from "./WaitingResults";

/**
 * Spec: #100, #180 (Johannes, 13 Nov 19:58: bulk acceptance is a curator's explicit decision on selected, checked
 * results; an uncertain one stays unresolved; the orchestrator, 19 Nov: one request, its key kept for a retry). The
 * batch page offers the results that passed their checks, sends one decision for those the curator confirms, and sends
 * the same key again when the answer was lost, so the decisions already written keep one mark. Fictional data only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string, options?: { reason?: string }) => (options?.reason === undefined ? key : `${key}:${options.reason}`), i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../api/threads/batchesApi", async (original) => ({
  ...(await original<typeof BatchesApi>()),
  readBatchAcceptances: vi.fn(),
  decideBatchAcceptances: vi.fn(),
}));
vi.mock("../../api/threads/threadsApi", () => {
  let keys = 0;
  return { newClientKey: () => `key-${String(++keys)}` };
});

const BATCH = { batchId: "fictional-batch", counts: { pending: 0, running: 0, waiting_for_human: 3, done: 0, failed: 0, cancelled: 0 } } as unknown as Batch;

const waiting = (threadId: string, bulkRefusal: WaitingAcceptance["bulkRefusal"] = null): WaitingAcceptance => ({
  threadId, requestEntry: 5, documentKey: `2/${threadId}`, segmentPath: null, statements: 2, commentRequired: false, bulkRefusal,
});
const READ: BatchAcceptances = { results: [waiting("run-1"), waiting("run-2"), waiting("run-3", "uncertain_statement")], waitingElsewhere: 0 };

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

async function settle(): Promise<void> {
  for (let turn = 0; turn < 4; turn += 1) await act(async () => { await Promise.resolve(); });
}

async function click(label: string): Promise<void> {
  const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button, label).toBeDefined();
  await act(async () => { button?.click(); await Promise.resolve(); });
  await settle();
}

async function openAccept(): Promise<void> {
  vi.mocked(readBatchAcceptances).mockResolvedValue(READ);
  act(() => { root.render(createElement(WaitingResults, { batch: BATCH, onChanged: () => undefined })); });
  await settle();
  expect(container.textContent).not.toContain("batches.acceptances.offerAccept");
  await click("batches.acceptances.check");
  expect(readBatchAcceptances).toHaveBeenLastCalledWith("fictional-batch", true);
  await click("batches.acceptances.offerAccept");
}

it("sends one decision for the checked results and its key again after a lost answer", async () => {
  vi.mocked(decideBatchAcceptances)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValueOnce({ decided: 2, leftOpen: [] });
  await openAccept();

  await click("batches.acceptances.confirmAccept");
  await click("batches.acceptances.confirmAccept");

  const [first, retry] = vi.mocked(decideBatchAcceptances).mock.calls;
  expect(first?.[1].map((result) => result.threadId)).toEqual(["run-1", "run-2"]);
  expect(first?.[2]).toBe("accept");
  expect(retry?.[4]).toBe(first?.[4]);
  expect(container.textContent).toContain("batches.acceptances.accepted");
});

it("says why each result the decision did not reach stays open", async () => {
  vi.mocked(decideBatchAcceptances).mockResolvedValueOnce({
    decided: 0,
    leftOpen: [
      { threadId: "run-1", code: "acceptance_blocked_by_checks", refusal: null },
      { threadId: "run-2", code: "illegal_state_transition", refusal: "closes_other_proposals" },
    ],
  });
  await openAccept();

  await click("batches.acceptances.confirmAccept");

  const status = container.querySelector('[role="status"]')?.textContent ?? "";
  expect(status).toContain("batches.acceptances.leftOut:refusals.fails_its_checks");
  expect(status).toContain("batches.acceptances.leftOut:refusals.closes_other_proposals");
});
