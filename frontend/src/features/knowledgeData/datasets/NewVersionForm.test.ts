// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { createDatasetVersion } from "../../../api/knowledgeData/knowledgeDataApi";
import NewVersionForm from "./NewVersionForm";
import { UiErrorException } from "../../../errors/uiError";
import type * as AcceptedResults from "./acceptedResults";
const choices = vi.hoisted(() => [
  { source: "old#9", statements: 1, lineage: "new#3", defaultIncluded: false, replaces: [] },
  { source: "new#3", statements: 1, lineage: "new#3", defaultIncluded: true, replaces: ["old#9"] },
  { source: "independent#1", statements: 1, lineage: null, defaultIncluded: true, replaces: [] },
]);
vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({ listExtractions: vi.fn(() => Promise.resolve(choices)), createDatasetVersion: vi.fn() }));
vi.mock("./acceptedResults", async (importOriginal) => {
  const actual = await importOriginal<typeof AcceptedResults>();
  return { ...actual, loadAcceptedChoices: vi.fn(() => Promise.resolve(actual.acceptedChoices(
    choices.map((choice) => ({ ...choice, iri: "urn:fictional", state: "accepted", kind: "instance_data", document: "fiction@v", labelList: null, generation: "human_review", recordedAt: "2026-10-25T12:00:00Z" })),
    choices.map((choice) => ({ source: choice.source, lineage: { acceptedHead: choice.lineage, pending: [] }, superseded: choice.replaces })),
  ))) };
});
beforeEach(() => { vi.mocked(createDatasetVersion).mockReset(); });
it("selects and submits only the current accepted head by default", async () => {
  // Spec: M3-9-C14: opening the form must not publish both old and corrected values.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => { await Promise.resolve(); root.render(createElement(NewVersionForm, {
      dataset: { datasetId: "dataset", iri: "urn:fictional", projectId: "project", metadata: { title: "Fictional", description: "", licence: "CC0", keywords: [] }, createdBy: "curator", createdAt: "2026-10-25", latestVersion: 2, versions: [] }, onCreated: vi.fn(),
    })); });
    expect([...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')].map((input) => input.checked)).toEqual([false, true, true]);
    expect(host.textContent).toContain("Replaces earlier result: old#9");
    await act(async () => { await Promise.resolve(); host.querySelector("button")?.click(); });
    expect(createDatasetVersion).toHaveBeenCalledWith("dataset", ["new#3", "independent#1"], 2);
  } finally { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); }
});

it("chooses an older revision instead of the head and can switch back", async () => {
  // Spec: ADR-0025 §4 permits one revision per lineage; the brief permits choosing an older state.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => { await Promise.resolve(); root.render(createElement(NewVersionForm, {
      dataset: { datasetId: "dataset", iri: "urn:fictional", projectId: "project", metadata: { title: "Fictional", description: "", licence: "CC0", keywords: [] }, createdBy: "curator", createdAt: "2026-10-25", latestVersion: 2, versions: [] }, onCreated: vi.fn(),
    })); });
    const inputs = [...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    await act(async () => { await Promise.resolve(); inputs[0]?.click(); });
    expect(inputs.map((input) => input.checked)).toEqual([true, false, true]);
    await act(async () => { await Promise.resolve(); host.querySelector("button")?.click(); });
    expect(createDatasetVersion).toHaveBeenLastCalledWith("dataset", ["old#9", "independent#1"], 2);
    await act(async () => { await Promise.resolve(); inputs[1]?.click(); });
    expect(inputs.map((input) => input.checked)).toEqual([false, true, true]);
    await act(async () => { await Promise.resolve(); host.querySelector("button")?.click(); });
    expect(createDatasetVersion).toHaveBeenLastCalledWith("dataset", ["new#3", "independent#1"], 2);
  } finally { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); }
});

it("shows conflicting members and the current head when the server refuses a lineage", async () => {
  // Spec: release-lineage brief: the version form surfaces DATASET_MEMBER_INVALID per lineage.
  const onCreated = vi.fn();
  vi.mocked(createDatasetVersion).mockRejectedValueOnce(new UiErrorException({ kind: "problem", problem: {
    type: "urn:dmw:error:dataset_member_invalid", title: "Invalid dataset member", status: 422,
    code: "dataset_member_invalid", detail: "Only accepted extraction results of the dataset's project can be members, at most one revision per lineage.", instance: "", requestId: "",
    details: { problems: [
      { reason: "multiple_revisions", lineage: "root#1", members: ["old#9", "new#3"], accepted_head: "head#17" },
      { reason: "multiple_revisions", lineage: "root#2", members: ["a#1", "b#2"], accepted_head: null },
      { extraction: "gone#4", reason: "not_found" },
      { extraction: "draft#5", reason: "proposed" },
    ] },
  } }));
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => { await Promise.resolve(); root.render(createElement(NewVersionForm, {
      dataset: { datasetId: "dataset", iri: "urn:fictional", projectId: "project", metadata: { title: "Fictional", description: "", licence: "CC0", keywords: [] }, createdBy: "curator", createdAt: "2026-10-25", latestVersion: 2, versions: [] }, onCreated,
    })); });
    await act(async () => { await Promise.resolve(); host.querySelector("button")?.click(); });
    expect(host.querySelector('[role="alert"]')?.textContent).toContain("Choose one revision");
    expect([...host.querySelectorAll("li.break-all")].map((item) => item.textContent)).toEqual([
      "old#9, new#3: revisions of one lineage (root#1); keep one. Its accepted head is head#17.",
      "a#1, b#2: revisions of one lineage (root#2); keep one. It has no accepted head.",
      "gone#4: not a result of this project.",
      "draft#5: Proposed, not accepted.",
    ]);
    expect(host.textContent).not.toContain("Only accepted extraction results");
    expect(onCreated).not.toHaveBeenCalled();
  } finally { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); }
});
