import { beforeEach, describe, expect, it, vi } from "vitest";
import type * as ReactModule from "react";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { appPaths, WORKFLOW_ADD_PARAMETER } from "../../../shared/routing/appPaths";
import { workflowDraft } from "../model/workflowDraft";
import { carriedItem, useCarriedItem } from "./useCarriedItem";

const observed = vi.hoisted(() => ({ parameters: new URLSearchParams(), cleanup: undefined as (() => void) | undefined, replace: false }));
vi.mock("react", async (original) => ({
  ...await original<typeof ReactModule>(),
  useEffect: (effect: () => (() => void) | undefined) => { observed.cleanup = effect(); },
}));
vi.mock("react-router", () => ({ useSearchParams: () => [observed.parameters, (update: (current: URLSearchParams) => URLSearchParams, options: { replace: boolean }) => {
  observed.parameters = update(observed.parameters);
  observed.replace = options.replace;
}] }));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: vi.fn() }));
const REFERENCE = `fictional-step@${"a".repeat(40)}`;
const BASE: WorkflowContent = { kind: "workflow", name: "Fictional process", description: "", structure: { kind: "sequence" }, steps: [], exports: {}, derived_from: null };
beforeEach(() => { vi.mocked(readAuthoredItem).mockReset(); observed.parameters = new URLSearchParams(); observed.cleanup = undefined; observed.replace = false; });
describe("workflow item handoff", () => {
  it.each(["step", "workflow"] as const)("carries the exact %s version through navigation into the editor's existing add operation", async (kind) => {
    const url = new URL(appPaths.workflowEdit(`target@${"b".repeat(40)}`, REFERENCE), "https://example.invalid");
    expect(url.searchParams.get("mode")).toBe("edit");
    const reference = url.searchParams.get(WORKFLOW_ADD_PARAMETER);
    expect(reference).toBe(REFERENCE);
    vi.mocked(readAuthoredItem).mockResolvedValue({ kind, reference: REFERENCE, itemId: "fictional-step", name: "Find people", content: null, madeBy: null });
    const signal = new AbortController().signal;
    const item = await carriedItem(reference ?? "", "target", signal);
    expect(readAuthoredItem).toHaveBeenCalledWith(REFERENCE, signal);
    if (item === null) throw new Error("Missing handoff");
    const draft = workflowDraft(BASE, { type: "add", use: { kind: item.kind, reference: item.reference }, role: "main", name: item.name });
    expect(draft.steps).toHaveLength(1);
    expect(draft.steps[0]).toMatchObject({ [kind === "step" ? "step" : "workflow"]: REFERENCE });
    expect(BASE.steps).toEqual([]);
  });
  it("refuses floating references, self-nesting and unsupported item kinds", async () => {
    const signal = new AbortController().signal;
    expect(await carriedItem("floating-id", "target", signal)).toBeNull();
    expect(readAuthoredItem).not.toHaveBeenCalled();
    vi.mocked(readAuthoredItem).mockResolvedValue({ kind: "workflow", reference: REFERENCE, itemId: "target", name: "Self", content: null, madeBy: null });
    expect(await carriedItem(REFERENCE, "target", signal)).toBeNull();
    vi.mocked(readAuthoredItem).mockResolvedValue({ kind: "artifact", reference: REFERENCE, itemId: "artifact", name: "Artifact", content: null, madeBy: null });
    expect(await carriedItem(REFERENCE, "target", signal)).toBeNull();
  });

  it("consumes the handoff once and preserves display state without adding a history entry", async () => {
    observed.parameters = new URLSearchParams({ mode: "edit", display: "outline", add: REFERENCE });
    vi.mocked(readAuthoredItem).mockResolvedValue({ kind: "step", reference: REFERENCE, itemId: "fictional-step", name: "Find people", content: null, madeBy: null });
    const add = vi.fn();
    const invalid = vi.fn();
    useCarriedItem("target", add, invalid);
    await vi.waitFor(() => { expect(add).toHaveBeenCalledTimes(1); });
    expect(add).toHaveBeenCalledWith({ kind: "step", reference: REFERENCE, name: "Find people" }, "main");
    expect(observed.parameters.toString()).toBe("mode=edit&display=outline");
    expect(observed.replace).toBe(true);
    useCarriedItem("target", add, invalid);
    expect(add).toHaveBeenCalledTimes(1);
    expect(readAuthoredItem).toHaveBeenCalledTimes(1);
    expect(invalid).not.toHaveBeenCalled();
  });

  it("does not mutate a draft after the editor unmounts", async () => {
    observed.parameters = new URLSearchParams({ mode: "edit", add: REFERENCE });
    vi.mocked(readAuthoredItem).mockResolvedValue({ kind: "step", reference: REFERENCE, itemId: "fictional-step", name: "Find people", content: null, madeBy: null });
    const add = vi.fn();
    useCarriedItem("target", add, vi.fn());
    observed.cleanup?.();
    await new Promise<void>((resolve) => { setTimeout(resolve, 0); });
    expect(add).not.toHaveBeenCalled();
    expect(observed.parameters.has("add")).toBe(true);
  });
});
