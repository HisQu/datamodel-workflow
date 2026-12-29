// @vitest-environment happy-dom
// Spec: knowledge-data.md K-2 ("A failure appends a `problem` entry to the Thread naming the output entry …
// records it again on request") and O5 ("we need to avoid the human jsut being stuck"): the problem card of a
// failed recording records the output again, while the server lists it as unrecorded; which problem that is, is
// the server's answer, never read from the problem's words.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import type { ProblemPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { listUnrecordedOutputs, recordOutputAgain } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import i18n from "../../../i18n";
import { ProblemBody } from "./LogEventEntries";
import UnrecordedOutputsProvider from "./UnrecordedOutputsProvider";

vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({
  listUnrecordedOutputs: vi.fn(),
  recordOutputAgain: vi.fn(),
}));
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({ threadId: "fictional-run", overview: { projectId: "fictional-project" } }),
}));
const ALLOWED: Decision = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
const REFUSED: Decision = {
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "propose_change", holders: [], deciders: [], canRequest: false },
  projectId: "fictional-project",
};
const decision = vi.hoisted((): { served: Decision | null } => ({ served: null }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({}),
  projectDecision: () => decision.served,
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: unknown }) =>
    createElement("a", { href: route }, children as string),
}));

const PROBLEM: ProblemPayload = {
  kind: "problem",
  // The words a failed recording leaves; the card does not read them to decide anything.
  concerns: { candidate: "knowledge_data:4", step_key: null, thread_id: null },
  problem: { code: "dependency_unavailable", title: "Unavailable", status: 503, detail: "Away.", details: {} },
};
const entry = (number: number, payload: ThreadEntry["payload"]): ThreadEntry => ({
  thread_id: "fictional-run",
  number,
  at: "2026-12-22T08:00:00Z",
  author: { kind: "system" },
  payload,
});

/** The result the server answers with: the output's record, named by its output entry. */
const RECORDED: Extraction = {
  source: "fictional-run#3",
  iri: "https://example.invalid/result",
  provenanceGraph: "https://example.invalid/provenance",
  state: "proposed",
  recordedAt: "2026-12-22T08:01:00Z",
  projectId: "fictional-project",
  threadId: "fictional-run",
  outputEntry: 3,
  document: "document@version",
  labelList: null,
  generation: {
    kind: "human_review",
    stepRequestEntry: 2,
    stepKey: "review",
    step: "step@version",
    reviewer: "fictional-reviewer",
    reviewedOutput: "fictional-run#1",
    placement: null,
  },
  statements: [],
  instanceStatements: [],
  model: null,
  decisions: [],
  mappingVersion: "v1",
  assertionDigest: "sha256:a",
  provenanceDigest: "sha256:b",
  canDecide: false,
  review: null,
  lineage: { acceptedHead: null, pending: [] },
  workingStateOf: null,
  superseded: [],
  skipped: [],
};

let host: HTMLDivElement;
let root: Root;

async function show(entries: readonly ThreadEntry[], problemEntry: number) {
  await act(async () => {
    root.render(
      createElement(UnrecordedOutputsProvider, {
        threadId: "fictional-run",
        entries,
        children: createElement(ProblemBody, { payload: PROBLEM, entry: problemEntry }),
      }),
    );
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

const button = () =>
  [...host.querySelectorAll("button")].find(
    (found) => found.textContent === i18n.t("threads.events.recordAgain.action"),
  );

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(listUnrecordedOutputs).mockReset();
  vi.mocked(recordOutputAgain).mockReset();
  decision.served = ALLOWED;
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

describe("recording a failed Run output again from its problem card", () => {
  it("records the output the server names and then says so, with the way to its result", async () => {
    vi.mocked(listUnrecordedOutputs)
      .mockResolvedValueOnce([{ problemEntry: 5, outputEntry: 4 }])
      .mockResolvedValue([]);
    vi.mocked(recordOutputAgain).mockResolvedValue(RECORDED);
    await show([entry(5, PROBLEM)], 5);
    await act(async () => {
      button()?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(recordOutputAgain).toHaveBeenCalledWith("fictional-run", 4);
    expect(host.querySelector("[role=status]")?.textContent).toContain(i18n.t("threads.events.recordAgain.recorded"));
    expect(host.querySelector("a")?.getAttribute("href")).toBe("/data-model/instances/fictional-run/3");
    expect(button()).toBeUndefined();
    expect(listUnrecordedOutputs).toHaveBeenCalledTimes(2);
  });

  it("offers nothing on a problem the server does not list as a failed recording", async () => {
    vi.mocked(listUnrecordedOutputs).mockResolvedValue([{ problemEntry: 9, outputEntry: 8 }]);
    await show([entry(5, PROBLEM), entry(9, PROBLEM)], 5);
    expect(button()).toBeUndefined();
  });

  it("does not ask the server for a log without a problem entry", async () => {
    await show([entry(1, { kind: "message", text: "A fictional note.", mentions: [] })], 1);
    expect(listUnrecordedOutputs).not.toHaveBeenCalled();
    expect(button()).toBeUndefined();
  });

  it("keeps the button beside the server's refusal when recording fails again", async () => {
    vi.mocked(listUnrecordedOutputs).mockResolvedValue([{ problemEntry: 5, outputEntry: 4 }]);
    vi.mocked(recordOutputAgain).mockRejectedValue(new Error("The fictional store is still away."));
    await show([entry(5, PROBLEM)], 5);
    await act(async () => {
      button()?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.querySelector("[role=status]")).toBeNull();
    expect(button()).toBeDefined();
  });
  it("does not record for someone the server's decision refuses", async () => {
    decision.served = REFUSED;
    vi.mocked(listUnrecordedOutputs).mockResolvedValue([{ problemEntry: 5, outputEntry: 4 }]);
    await show([entry(5, PROBLEM)], 5);
    await act(async () => {
      for (const found of host.querySelectorAll("button")) found.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(recordOutputAgain).not.toHaveBeenCalled();
  });

  it("says when the list could not be read, with a retry, rather than offering nothing", async () => {
    vi.mocked(listUnrecordedOutputs)
      .mockRejectedValueOnce(new Error("The fictional server is away."))
      .mockResolvedValue([{ problemEntry: 5, outputEntry: 4 }]);
    await show([entry(5, PROBLEM)], 5);
    expect(host.querySelector("[role=alert]")?.textContent).toContain(i18n.t("threads.events.recordAgain.listFailed"));
    const retry = [...host.querySelectorAll("button")].find((found) => found.textContent === i18n.t("errors.retry"));
    await act(async () => {
      retry?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(button()).toBeDefined();
  });
});

// Spec: PRV-196: a Run's log words a problem as the notice does: the server's sentence folds where the text words the
// case, and stays visible where only it says what to do, such as a step given a change set that has moved on.
it.each([
  ["dependency_unavailable", {}, false],
  ["content_version_conflict", { change_set_id: "fictional-change" }, false],
  ["content_version_conflict", { change_set_id: "fictional-change", head: "1111" }, true],
])("shows the server's sentence of %s (%j) in the open: %s", async (code, details, open) => {
  await i18n.changeLanguage("de");
  const payload = { ...PROBLEM, problem: { ...PROBLEM.problem, code, details } };
  await act(async () => {
    root.render(createElement(ProblemBody, { payload }));
    await Promise.resolve();
  });
  host.querySelector("details")?.remove();
  expect(host.textContent.includes(PROBLEM.problem.detail)).toBe(open);
  expect(host.textContent).toContain(i18n.t(`errors.problem.${code}.message`));
});
