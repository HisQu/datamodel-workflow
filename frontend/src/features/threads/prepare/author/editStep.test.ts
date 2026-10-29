// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { ChangeSetStep } from "../../../processAuthoring/draft/changeSetStep";
import { readShippedWorkflow } from "../shippedWorkflow";
import { startEdit } from "../startCommands";
import { useStepBeforeThread } from "./editStep";

vi.mock("../../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "cs-1" }) }));
vi.mock("../../../../api/content/changeSetsApi", () => ({ readChangeSetHead: vi.fn().mockResolvedValue("head-1") }));
vi.mock("../../../../api/threads/threadsApi", () => ({ answerHumanStep: vi.fn().mockResolvedValue({}), newClientKey: () => "edit-key" }));
vi.mock("../shippedWorkflow", () => ({ readShippedWorkflow: vi.fn() }));
vi.mock("../startCommands", () => ({ startEdit: vi.fn() }));

it("starts every try of one edit with what the first try read, so its key's start never changes (Sol S3)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // Between the two tries another change merged: the listing names a newer model version.
  vi.mocked(readShippedWorkflow)
    .mockResolvedValueOnce({ workflow: { reference: "edit@1" } as never, contentVersion: "project@v1" })
    .mockResolvedValueOnce({ workflow: { reference: "edit@1" } as never, contentVersion: "project@v2" });
  vi.mocked(startEdit).mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({ threadId: "thread-1", entry: 2 });
  let step: ChangeSetStep | null = null;
  function Editor() {
    step = useStepBeforeThread({ projectId: "fictional-project", title: "Edit Fictional step", edited: { kind: "item", reference: "step-1@a" }, requestKey: "request-1" });
    return null;
  }
  const root = createRoot(document.createElement("div"));
  try {
    await act(async () => { root.render(createElement(Editor)); await Promise.resolve(); });
    const save = () => step?.save("fictional-project", { kind: "new", title: "Edit" }, []);
    await expect(save()).rejects.toThrow("offline");
    expect(await save()).toEqual({ kind: "answered", changeSetId: "cs-1", threadId: "thread-1" });
    expect(vi.mocked(startEdit).mock.calls.map(([start]) => [start.requestKey, start.contentVersion])).toEqual([["request-1", "project@v1"], ["request-1", "project@v1"]]);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
