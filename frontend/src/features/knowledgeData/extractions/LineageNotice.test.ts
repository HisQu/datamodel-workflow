// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import LineageNotice from "./LineageNotice";
import MergeActions from "./MergeActions";

vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ nameOf: (id: string) => (id === "reviewer" ? "Ada Fictional" : "Bo Fictional") }),
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    i18n: { resolvedLanguage: "en" },
    t: (key: string, values?: Record<string, unknown>) => {
      if (key === "data.lineage.workingState") return `Working state of ${String(values?.["name"])}`;
      if (key === "data.lineage.newer")
        return `There is a newer proposal (by ${String(values?.["name"])}, ${String(values?.["time"])})`;
      if (key === "data.lineage.confirm")
        return `Merging this proposal will close ${String(values?.["count"])} newer proposals. Continue?`;
      return key;
    },
  }),
}));

const extraction: Extraction = {
  source: "thread#7",
  iri: "https://example.invalid/result",
  provenanceGraph: "https://example.invalid/provenance",
  state: "proposed",
  recordedAt: "2026-10-21T12:00:00Z",
  projectId: "project",
  threadId: "thread",
  outputEntry: 7,
  document: "document@version",
  labelList: null,
  generation: {
    kind: "human_review",
    stepRequestEntry: 6,
    stepKey: "review",
    step: "step@version",
    reviewer: "reviewer",
    reviewedOutput: "thread#4",
    placement: null,
  },
  statements: [],
  instanceStatements: [],
  model: null,
  decisions: [],
  mappingVersion: "v1",
  assertionDigest: "sha256:a",
  provenanceDigest: "sha256:b",
  canDecide: true,
  review: null,
  lineage: {
    acceptedHead: "thread#4",
    pending: [{ source: "thread#9", by: "other", recordedAt: "2026-10-21T13:00:00Z", newer: true }],
  },
  workingStateOf: "reviewer",
  superseded: [],
  skipped: [],
};
let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

it("names the working state and links the newer proposal with its author and time", async () => {
  await act(async () => {
    await Promise.resolve();
    root.render(withWorkspace(createElement(MemoryRouter, {}, createElement(LineageNotice, { extraction }))));
  });
  expect(container.textContent).toContain("Working state of Ada Fictional");
  expect(container.textContent).toContain("There is a newer proposal (by Bo Fictional,");
  expect(container.querySelector("a")?.getAttribute("href")).toBe("/data-model/instances/thread/9");
});

it("requires confirmation with the newer count before merging", async () => {
  const merge = vi.fn();
  await act(async () => {
    await Promise.resolve();
    root.render(withWorkspace(createElement(MergeActions, { newerCount: 2, disabled: false, onMerge: merge })));
  });
  await act(async () => {
    await Promise.resolve();
    container.querySelector("button")?.click();
  });
  expect(merge).not.toHaveBeenCalled();
  expect(container.textContent).toContain("will close 2 newer proposals");
  await act(async () => {
    await Promise.resolve();
    container.querySelector("button")?.click();
  });
  expect(merge).toHaveBeenCalledOnce();
  // Spec: the orchestrator's brief of 4 Nov on Demo 2's accept step: with no newer proposal to close there is nothing
  // to warn about, so Merge merges at once, without a second click.
  // merges at once when it would close no newer proposal.
  {
    const merge = vi.fn();
    await act(async () => {
      await Promise.resolve();
      root.render(withWorkspace(createElement(MergeActions, { newerCount: 0, disabled: false, onMerge: merge })));
    });
    await act(async () => {
      await Promise.resolve();
      container.querySelector("button")?.click();
    });
    expect(merge).toHaveBeenCalledOnce();
    expect(container.textContent).not.toContain("will close");
  }
});

it("shows closed results after merging and omits the working state", async () => {
  await act(async () => {
    await Promise.resolve();
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          {},
          createElement(LineageNotice, { extraction: { ...extraction, state: "accepted", superseded: ["thread#9"] } }),
        ),
      ),
    );
  });
  expect(container.textContent).not.toContain("Working state");
  expect(container.textContent).toContain("data.lineage.closed");
  expect(container.textContent).toContain("thread#9");
});
