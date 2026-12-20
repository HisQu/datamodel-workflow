// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { InstanceDataSet } from "../../../api/threads/liveMessages";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import InstanceDataOutput from "./InstanceDataOutput";

// A fork (CHILD) that inherited entry 3 from its parent (PARENT), where D recorded entry 3's output as a result.
const PARENT = "01a24e00-0000-7000-8000-00000000aaa1";
const CHILD = "01a24e00-0000-7000-8000-00000000ccc1";

vi.mock("../../../api/knowledgeData/knowledgeDataApi", async (original) => ({
  ...(await original<object>()),
  getExtraction: vi.fn(),
}));
// What the view is told it may cite: the instance-data view itself is tested on its own.
vi.mock("../../knowledgeData", () => ({
  ABoxView: ({ subject }: { subject: { readonly recordedAs?: string | null } }) =>
    createElement("output", null, subject.recordedAs ?? "no capture"),
}));
vi.mock("../../sources", () => ({ DocumentVersionName: () => null }));
vi.mock("../../versions", () => ({ ContentVersionName: () => null }));

const output = {
  output_kind: "instance_data",
  document: "fictional@version",
  documents: [],
  model: `content@${"c".repeat(40)}`,
  statements: [],
} as unknown as InstanceDataSet;
const context = (lastEntryNumber: number) =>
  ({ threadId: CHILD, overview: { projectId: "fictional-project", lastEntryNumber } }) as unknown as ThreadContextValue;
let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.mocked(getExtraction).mockImplementation((source) =>
    source === `${PARENT}#3` ? Promise.resolve({ source } as never) : Promise.reject(new Error("not recorded")),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

async function render(entryThread: string | undefined, lastEntryNumber = 3) {
  await act(async () => {
    root.render(
      createElement(
        ThreadContext.Provider,
        { value: context(lastEntryNumber) },
        createElement(InstanceDataOutput, { output, entry: 3, entryThread }),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

// Spec: J-XD1 A, round 4: a Run's output offers capture only where D recorded it, cited by D's key, which names the
// Run that stores the entry: a fork's inherited entry is its parent's.
describe("instance data in a Run", () => {
  it("cites a fork's inherited, recorded entry by its parent's key", async () => {
    await render(PARENT);
    expect(container.textContent).toBe(`${PARENT}#3`);
  });

  it("offers no capture for output D has not recorded", async () => {
    await render(undefined);
    expect(getExtraction).toHaveBeenCalledWith(`${CHILD}#3`, expect.any(AbortSignal));
    expect(container.textContent).toBe("no capture");
  });

  it("offers capture once D records the output after it was shown, as the Run grows", async () => {
    // Round 4 P2-1: a live Run shows the output before D records it at the turn's end.
    vi.mocked(getExtraction).mockRejectedValueOnce(new Error("not recorded yet"));
    await render(PARENT, 3);
    expect(container.textContent).toBe("no capture");
    await render(PARENT, 4);
    expect(container.textContent).toBe(`${PARENT}#3`);
  });
});
