// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  decideBatchAcceptances,
  readBatchAcceptances,
  type Batch,
  type BatchAcceptances,
  type WaitingAcceptance,
} from "../../api/threads/batchesApi";
import type * as BatchesApi from "../../api/threads/batchesApi";
import { UiErrorException } from "../../errors/uiError";
import { WaitingResults } from "./WaitingResults";

/**
 * Spec: #100, #180 (Johannes, 13 Nov 19:58: bulk acceptance is a curator's explicit decision on selected, checked
 * results; an uncertain one stays unresolved; the orchestrator, 19 Nov: one request, its key kept for a retry). The
 * batch page offers the results that passed their checks, sends one decision for two or more the curator confirms, and
 * sends the same decision under the same key again when the answer was lost, also after the batch was read again, so
 * the decisions already written keep one mark. Fictional data only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, options?: { reason?: string }) =>
      options?.reason === undefined ? key : `${key}:${options.reason}`,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("../../api/threads/batchesApi", async (original) => ({
  ...(await original<typeof BatchesApi>()),
  readBatchAcceptances: vi.fn(),
  decideBatchAcceptances: vi.fn(),
}));
vi.mock("../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: string }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../../api/threads/threadsApi", () => {
  let keys = 0;
  return { newClientKey: () => `key-${String(++keys)}` };
});

const BATCH = {
  batchId: "fictional-batch",
  counts: { pending: 0, running: 0, waiting_for_human: 3, done: 0, failed: 0, cancelled: 0 },
} as unknown as Batch;

const waiting = (threadId: string, bulkRefusal: WaitingAcceptance["bulkRefusal"] = null): WaitingAcceptance => ({
  threadId,
  requestEntry: 5,
  documentKey: `2/${threadId}`,
  segmentPath: null,
  statements: 2,
  commentRequired: false,
  bulkRefusal,
});
const READ: BatchAcceptances = {
  results: [waiting("run-1"), waiting("run-2"), waiting("run-3", "uncertain_statement")],
  waitingElsewhere: 0,
};

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

async function settle(): Promise<void> {
  for (let turn = 0; turn < 4; turn += 1)
    await act(async () => {
      await Promise.resolve();
    });
}

async function click(label: string): Promise<void> {
  const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  expect(button, label).toBeDefined();
  await act(async () => {
    button?.click();
    await Promise.resolve();
  });
  await settle();
}

function show(batch: Batch): void {
  act(() => {
    root.render(createElement(WaitingResults, { batch, onChanged: () => undefined }));
  });
}

async function openAccept(): Promise<void> {
  vi.mocked(readBatchAcceptances).mockResolvedValue(READ);
  show(BATCH);
  await settle();
  expect(container.textContent).not.toContain("batches.acceptances.offerAccept");
  await click("batches.acceptances.check");
  expect(readBatchAcceptances).toHaveBeenLastCalledWith("fictional-batch", true);
  await click("batches.acceptances.offerAccept");
}

it("sends one decision for the checked results and the same decision again after a lost answer", async () => {
  vi.mocked(decideBatchAcceptances)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValueOnce({ decided: 2, leftOpen: [] });
  await openAccept();

  await click("batches.acceptances.confirmAccept");
  show({ ...BATCH, counts: { ...BATCH.counts, waiting_for_human: 2, done: 1 } });
  await settle();
  await click("errors.retry");

  const [first, retry] = vi.mocked(decideBatchAcceptances).mock.calls;
  expect(first?.[1].map((result) => result.threadId)).toEqual(["run-1", "run-2"]);
  expect(first?.[2]).toBe("accept");
  expect(retry).toEqual(first);
  expect(container.textContent).toContain("batches.acceptances.accepted");
});

it("sends a decision together only for two results or more", async () => {
  await openAccept();

  const [, second] = container.querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
  await act(async () => {
    second?.click();
    await Promise.resolve();
  });

  const confirm = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === "batches.acceptances.confirmAccept",
  );
  expect(confirm?.disabled).toBe(true);
  expect(container.textContent).toContain("batches.acceptances.decideAlone");
  expect(decideBatchAcceptances).not.toHaveBeenCalled();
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
  // Sol P2: decided meanwhile on its own screen, run-2 is no longer read as waiting; the outcome still names it.
  vi.mocked(readBatchAcceptances).mockResolvedValue({ ...READ, results: [waiting("run-3", "uncertain_statement")] });

  await click("batches.acceptances.confirmAccept");

  const status = container.querySelector('[role="status"]');
  expect(status?.textContent).toContain("batches.acceptances.leftOut:refusals.fails_its_checks");
  expect(status?.textContent).toContain("batches.acceptances.leftOut:refusals.closes_other_proposals");
  expect([...(status?.querySelectorAll("a") ?? [])].map((link) => link.getAttribute("href"))).toEqual([
    "/threads/run-1",
    "/threads/run-2",
  ]);
});

// Spec: #100 ("öffnen von review dialog jeweils") and #180 (a filter for the uncertain ones). A result left out of the
// decision together is listed under why, each with the way to its own review, where it is decided alone.
it("lists each result left out under why, each opening its own Run to decide it alone", async () => {
  vi.mocked(readBatchAcceptances).mockResolvedValue({
    ...READ,
    results: [...READ.results, waiting("run-4", "uncertain_statement")],
  });
  show(BATCH);
  await settle();

  const links = [...container.querySelectorAll("a")].map((link) => [link.textContent, link.getAttribute("href")]);
  expect(links).toEqual([
    ["2/run-3", "/threads/run-3"],
    ["2/run-4", "/threads/run-4"],
  ]);
  expect(container.textContent).toContain("batches.acceptances.leftOut:refusals.uncertain_statement");
});

it("keeps the lost decision to send again while a read of the batch fails meanwhile", async () => {
  vi.mocked(decideBatchAcceptances)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValueOnce({ decided: 2, leftOpen: [] });
  await openAccept();
  await click("batches.acceptances.confirmAccept");

  vi.mocked(readBatchAcceptances).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  show({ ...BATCH, counts: { ...BATCH.counts, waiting_for_human: 2, done: 1 } });
  await settle();
  const retries = [...container.querySelectorAll("button")].filter((button) => button.textContent === "errors.retry");
  expect(retries).toHaveLength(2);
  await act(async () => {
    retries[1]?.click();
    await Promise.resolve();
  });
  await settle();

  const [first, retry] = vi.mocked(decideBatchAcceptances).mock.calls;
  expect(retry).toEqual(first);
  expect(container.textContent).toContain("batches.acceptances.accepted");
});

it("offers both choices again once a new read replaced the checked one, with its count of Runs waiting elsewhere", async () => {
  await openAccept();
  expect(container.textContent).not.toContain("batches.acceptances.offerReject");

  const grown: BatchAcceptances = { results: [...READ.results, waiting("run-4")], waitingElsewhere: 1 };
  vi.mocked(readBatchAcceptances).mockResolvedValue(grown);
  show({ ...BATCH, counts: { ...BATCH.counts, waiting_for_human: 5 } });
  await settle();
  await click("batches.acceptances.check");

  expect(container.textContent).toContain("batches.acceptances.offerAccept");
  expect(container.textContent).toContain("batches.acceptances.offerReject");
  expect(container.textContent).toContain("batches.acceptances.waitingElsewhere");
});

it("gives the focus back to the offer when the curator cancels a decision whose answer was lost", async () => {
  vi.mocked(decideBatchAcceptances).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await openAccept();
  await click("batches.acceptances.confirmAccept");

  await click("common.cancel");

  expect(document.activeElement?.textContent).toBe("batches.acceptances.offerAccept");
});

it("forgets a check once the waiting results changed, also when a later read finds the old ones again", async () => {
  await openAccept();
  vi.mocked(readBatchAcceptances).mockResolvedValue({
    results: [...READ.results, waiting("run-4")],
    waitingElsewhere: 0,
  });
  show({ ...BATCH, counts: { ...BATCH.counts, waiting_for_human: 4 } });
  await settle();
  vi.mocked(readBatchAcceptances).mockResolvedValue(READ);
  show({ ...BATCH, counts: { ...BATCH.counts, waiting_for_human: 3, done: 1 } });
  await settle();

  expect(container.textContent).toContain("batches.acceptances.check");
  expect(container.textContent).not.toContain("batches.acceptances.offer");
});

it("closes the open checklist when a new check replaces the one it listed", async () => {
  vi.mocked(readBatchAcceptances).mockResolvedValue({
    ...READ,
    results: [waiting("run-1"), waiting("run-2"), waiting("run-3", "checks_cannot_run")],
  });
  show(BATCH);
  await settle();
  await click("batches.acceptances.check");
  await click("batches.acceptances.offerAccept");

  await click("batches.acceptances.check");

  expect(container.textContent).toContain("batches.acceptances.offerAccept");
  expect(container.textContent).toContain("batches.acceptances.offerReject");
  expect(container.textContent).not.toContain("batches.acceptances.confirmAccept");
});

it("counts the Runs waiting elsewhere by the newest read, a check's included", async () => {
  vi.mocked(readBatchAcceptances).mockImplementation((_batch, checked) =>
    Promise.resolve(checked ? { ...READ, waitingElsewhere: 1 } : READ),
  );
  show(BATCH);
  await settle();
  expect(container.textContent).not.toContain("batches.acceptances.waitingElsewhere");

  await click("batches.acceptances.check");

  expect(container.textContent).toContain("batches.acceptances.waitingElsewhere");
});
