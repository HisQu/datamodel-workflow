// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  getImportProposal,
  mergeImportProposal,
  scrapImportProposal,
  type ImportProposal,
} from "../../api/content/importProposalsApi";
import { UiErrorException } from "../../errors/uiError";
import CorpusImpactReview from "./CorpusImpactReview";
import { carryForwardImpact, getImpactReport, type ImpactReport } from "./impactApi";

vi.mock("../../api/content/importProposalsApi", () => ({
  getImportProposal: vi.fn(),
  mergeImportProposal: vi.fn(),
  scrapImportProposal: vi.fn(),
}));
vi.mock("./impactApi", () => ({ carryForwardImpact: vi.fn(), getImpactReport: vi.fn() }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, unknown>) =>
      values === undefined ? key : `${key} ${JSON.stringify(values)}`,
  }),
}));

const proposal: ImportProposal = {
  changeSet: {
    changeSetId: "fictional",
    projectId: "project",
    title: "Fictional import",
    description: "",
    state: "open",
    openedBy: "curator",
    openedAt: "2026-10-25T00:00:00Z",
    history: [],
    originThreadEntries: [],
    merge: null,
  },
  corpusId: "corpus",
  corpusName: "Fictional",
  head: "reviewed",
  corpusMoved: false,
  segmentationChanged: false,
  provenance: null,
  documents: [],
  counts: { added: 0, modified: 1, removed: 0, unchanged: 0, total: 1 },
  offset: 0,
  limit: 50,
  nextOffset: null,
  mayReview: true,
};
const report: ImpactReport = {
  head: "reviewed",
  documentsChanged: 1,
  findings: [
    {
      module: "data",
      kind: "result",
      identifier: "fictional-run~0",
      anchor: "document@old#part",
      quote: "Fictional.",
      impact: "changed",
      decision: null,
      bulkCarryForwardEligible: false,
    },
  ],
};
let host: HTMLDivElement;
let root: Root;
const decided = vi.fn();
const button = (key: string) => [...host.querySelectorAll("button")].find((item) => item.textContent.startsWith(key));
async function render(value = proposal) {
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(CorpusImpactReview, { value, onDecided: decided }));
  });
}
async function input(index: number, value: string) {
  const control = host.querySelectorAll("textarea")[index];
  if (control === undefined) throw new Error("Missing textarea");
  await act(async () => {
    await Promise.resolve();
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(control, value);
    control.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  localStorage.clear();
  vi.mocked(getImpactReport).mockResolvedValue(report);
  vi.mocked(getImportProposal).mockResolvedValue(proposal);
  vi.mocked(mergeImportProposal).mockResolvedValue({
    ...proposal,
    changeSet: { ...proposal.changeSet, state: "merged" },
  });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

// Spec: M3-9-C6 requires explicit acknowledgement at the displayed head before merge.
it("requires acknowledgement and a note, sends the reviewed head once and shows elapsed work", async () => {
  vi.useFakeTimers();
  let finish: ((value: ImportProposal) => void) | undefined;
  vi.mocked(mergeImportProposal).mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  await render();
  await input(0, "Inspected.");
  expect(button("importProposals.page.merge")?.disabled).toBe(true);
  await input(1, "Review the changed evidence next.");
  await act(async () => {
    await Promise.resolve();
    host.querySelector<HTMLInputElement>("input[type=checkbox]")?.click();
  });
  expect(button("importProposals.page.merge")?.disabled).toBe(false);
  await act(async () => {
    await Promise.resolve();
    button("importProposals.page.merge")?.click();
    button("importProposals.page.merge")?.click();
  });
  expect(mergeImportProposal).toHaveBeenCalledExactlyOnceWith(
    "fictional",
    "reviewed",
    "Inspected.",
    "Review the changed evidence next.",
  );
  expect(button("importProposals.page.merge")?.disabled).toBe(true);
  await act(async () => {
    await Promise.resolve();
    vi.advanceTimersByTime(2000);
  });
  expect(host.textContent).toContain('"seconds":2');
  await act(async () => {
    await Promise.resolve();
    finish?.({ ...proposal, changeSet: { ...proposal.changeSet, state: "merged" } });
  });
  expect(decided).toHaveBeenCalledOnce();
});

// Spec: a lost write response must trigger reads, never a second mutation.
it("reconciles a lost merge response as merged, including when the impact read fails", async () => {
  await render();
  await input(0, "Inspected.");
  await input(1, "Acknowledged.");
  await act(async () => {
    await Promise.resolve();
    host.querySelector<HTMLInputElement>("input[type=checkbox]")?.click();
  });
  vi.mocked(mergeImportProposal).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  vi.mocked(getImportProposal).mockResolvedValue({
    ...proposal,
    changeSet: { ...proposal.changeSet, state: "merged" },
  });
  vi.mocked(getImpactReport).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await act(async () => {
    await Promise.resolve();
    button("importProposals.page.merge")?.click();
  });
  expect(mergeImportProposal).toHaveBeenCalledOnce();
  expect(getImportProposal).toHaveBeenCalledOnce();
  expect(host.textContent).toContain("importProposals.impact.merged");
  expect(host.textContent).not.toContain("importProposals.impact.stillOpen");
});

it("keeps an uncertain carry-forward locked across remounts and checks only server reads", async () => {
  const merged = { ...proposal, changeSet: { ...proposal.changeSet, state: "merged" as const } };
  const easy = {
    ...report,
    findings: report.findings.map((finding) => ({
      ...finding,
      impact: "unchanged" as const,
      bulkCarryForwardEligible: true,
    })),
  };
  vi.mocked(getImpactReport).mockResolvedValue(easy);
  vi.mocked(getImportProposal).mockResolvedValue(merged);
  vi.mocked(carryForwardImpact).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await render(merged);
  await act(async () => {
    await Promise.resolve();
    button("importProposals.impact.carry")?.click();
  });
  expect(carryForwardImpact).toHaveBeenCalledOnce();
  expect(button("importProposals.impact.carry")?.disabled).toBe(true);
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  root = createRoot(host);
  await render(merged);
  expect(button("importProposals.impact.carry")?.disabled).toBe(true);
  vi.mocked(getImpactReport).mockResolvedValue({
    ...easy,
    findings: easy.findings.map((finding) => ({
      ...finding,
      decision: "carry_forward",
      bulkCarryForwardEligible: false,
    })),
  });
  await act(async () => {
    await Promise.resolve();
    button("importProposals.impact.checkState")?.click();
  });
  expect(carryForwardImpact).toHaveBeenCalledOnce();
  expect(scrapImportProposal).not.toHaveBeenCalled();
  expect(host.textContent).toContain("importProposals.impact.carried");
});

it("shows absence as no matching saved-run evidence and disables an empty carry-forward", async () => {
  vi.mocked(getImpactReport).mockResolvedValue({ ...report, findings: [] });
  await render({ ...proposal, changeSet: { ...proposal.changeSet, state: "merged" } });
  expect(host.textContent).toContain("importProposals.impact.absent");
  expect(host.textContent).toContain('"changed":0');
  expect(button("importProposals.impact.carry")?.disabled).toBe(true);
});

it("does not call an empty bulk answer success when the original target was not carried", async () => {
  const merged = { ...proposal, changeSet: { ...proposal.changeSet, state: "merged" as const } };
  const easy = {
    ...report,
    findings: report.findings.map((finding) => ({
      ...finding,
      impact: "unchanged" as const,
      bulkCarryForwardEligible: true,
    })),
  };
  vi.mocked(getImpactReport).mockResolvedValue(easy);
  await render(merged);
  vi.mocked(carryForwardImpact).mockResolvedValue(0);
  vi.mocked(getImportProposal).mockResolvedValue(merged);
  vi.mocked(getImpactReport).mockResolvedValue({
    ...easy,
    findings: easy.findings.map((finding) => ({
      ...finding,
      decision: "keep_historical",
      bulkCarryForwardEligible: false,
    })),
  });
  await act(async () => {
    await Promise.resolve();
    button("importProposals.impact.carry")?.click();
  });
  expect(carryForwardImpact).toHaveBeenCalledOnce();
  expect(host.textContent).not.toContain("importProposals.impact.carried");
  expect(host.textContent).toContain("importProposals.impact.notResubmitted");
  expect(localStorage.getItem("dmw.corpus-review.fictional.reviewed.carry")).toBe("submitted");
});
