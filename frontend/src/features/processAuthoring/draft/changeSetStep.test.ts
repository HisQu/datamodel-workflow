import { beforeEach, expect, it, vi } from "vitest";
import { getReview } from "../../../api/content/reviewsApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { proposeItemEdits, type ItemEdit } from "../../../api/content/changeSetsApi";
import { commitToChangeSet, type CommitBuilder } from "../../changeSets/changeSetChoice";
import { answeringStep } from "./changeSetStep";

vi.mock("../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn() }));
vi.mock("../../../api/content/changeSetsApi", () => ({ proposeItemEdits: vi.fn() }));
vi.mock("../../../api/content/reviewsApi", () => ({ getReview: vi.fn() }));

const NEW = { kind: "new", title: "Fictional edit" } as const;

beforeEach(() => {
  vi.mocked(commitToChangeSet).mockReset();
  vi.mocked(getReview).mockReset();
  vi.mocked(proposeItemEdits).mockReset();
});

it("answers the edit step with the change set it saved, in the Thread the answer names (ADR-0031 D2)", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" });
  const answer = vi.fn().mockResolvedValue("thread-1");
  expect(await answeringStep(answer, null).save("fictional-project", NEW, [])).toEqual({
    kind: "answered",
    changeSetId: "cs-1",
    threadId: "thread-1",
  });
  expect(answer).toHaveBeenCalledExactlyOnceWith("cs-1");
});

it("answers again with the same change set after a failed answer, so a retried save makes no second one", async () => {
  vi.mocked(commitToChangeSet)
    .mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" })
    .mockResolvedValueOnce({ kind: "nothingToChange" });
  const answer = vi.fn().mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce("thread-1");
  const step = answeringStep(answer, null);
  await expect(step.save("fictional-project", NEW, [])).rejects.toThrow("offline");
  expect(await step.save("fictional-project", NEW, [])).toEqual({
    kind: "answered",
    changeSetId: "cs-1",
    threadId: "thread-1",
  });
  expect(vi.mocked(commitToChangeSet).mock.calls[1]?.[1]).toEqual({ kind: "existing", changeSetId: "cs-1" });
  expect(answer.mock.calls).toEqual([["cs-1"], ["cs-1"]]);
});

it("answers nothing when the edits change nothing", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "nothingToChange" });
  const answer = vi.fn();
  expect(await answeringStep(answer, null).save("fictional-project", NEW, [])).toEqual({ kind: "nothingToChange" });
  expect(answer).not.toHaveBeenCalled();
});

it("takes an edit saved into a change set another Thread reviews into that review, starting and answering nothing (Sol S2)", async () => {
  vi.mocked(getReview).mockResolvedValueOnce({ reviewSubject: { threadId: "thread-a", stepKey: "review" } } as Review);
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-a" });
  const answer = vi.fn();
  expect(
    await answeringStep(answer, null).save("fictional-project", { kind: "existing", changeSetId: "cs-a" }, []),
  ).toEqual({ kind: "joined", changeSetId: "cs-a" });
  expect(answer).not.toHaveBeenCalled();
});

it("answers with its own Thread's change set after a send-back, which that Thread reviews", async () => {
  vi.mocked(getReview).mockResolvedValueOnce({ reviewSubject: { threadId: "thread-b", stepKey: "review" } } as Review);
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-b" });
  const answer = vi.fn().mockResolvedValue("thread-b");
  expect(
    await answeringStep(answer, "thread-b").save("fictional-project", { kind: "existing", changeSetId: "cs-b" }, []),
  ).toEqual({ kind: "answered", changeSetId: "cs-b", threadId: "thread-b" });
  expect(answer).toHaveBeenCalledExactlyOnceWith("cs-b");
});

// Spec: ADR-0031 D2, review of E3 (P2-3): an edit is a step of its Run, so the Run starts before the save commits; a
// start that fails leaves no proposal outside any Run, and the next try commits once it has started.
it("commits nothing while the step's Thread can't start, and commits once it has", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" });
  const before = vi.fn().mockRejectedValueOnce(new Error("no Edit an item")).mockResolvedValueOnce(null);
  const step = answeringStep(vi.fn().mockResolvedValue("thread-1"), null, before);
  await expect(step.save("fictional-project", NEW, [])).rejects.toThrow("no Edit an item");
  expect(commitToChangeSet).not.toHaveBeenCalled();
  expect(await step.save("fictional-project", NEW, [])).toEqual({
    kind: "answered",
    changeSetId: "cs-1",
    threadId: "thread-1",
  });
});

// Spec: review of E3 round 3 (1): a proposal whose response was lost is recovered as it was sent, under its step's key, before
// anything else is written; the draft saved now, revised, goes into that change set, whatever destination was chosen since, so
// no first proposal stays behind and the revision is never reported saved while the change set holds the first draft.
it("recovers a proposal whose response was lost, then saves the revised draft into it, whatever destination is chosen", async () => {
  const first: ItemEdit[] = [
    { operation: "create", item_id: "tool-copy", intent: "new", content: { kind: "prompt", name: "First", text: "1" } },
  ];
  const revised: ItemEdit[] = [
    { operation: "replace", item_id: "tool-copy", content: { kind: "prompt", name: "Revised", text: "2" } },
  ];
  vi.mocked(commitToChangeSet)
    .mockImplementationOnce(async (_project, _choice, builders, _key, _opened, own) => {
      if (own !== undefined) own.sent = (await builders[0]?.(null)) ?? null;
      throw new TypeError("Failed to fetch");
    })
    .mockImplementationOnce(async (_project, choice, builders: readonly CommitBuilder[]) => {
      expect(await builders[0]?.("head-1")).toEqual(revised);
      return { kind: "proposed", changeSetId: choice.kind === "existing" ? choice.changeSetId : "wrong" };
    });
  vi.mocked(proposeItemEdits).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1", writtenHead: "head-1" });
  const answer = vi.fn().mockResolvedValue("thread-1");
  const before = vi.fn().mockResolvedValue({ threadId: "thread-1", entry: 2 });
  const step = answeringStep(answer, null, before);
  await expect(step.save("fictional-project", NEW, [() => Promise.resolve(first)])).rejects.toThrow("Failed to fetch");
  const saved = await step.save("fictional-project", { kind: "existing", changeSetId: "cs-other" }, [
    () => Promise.resolve(revised),
  ]);
  expect(proposeItemEdits).toHaveBeenCalledExactlyOnceWith(
    "fictional-project",
    NEW.title,
    first,
    "edit-step-thread-1-2",
  );
  expect(vi.mocked(commitToChangeSet).mock.calls[1]?.[1]).toEqual({ kind: "existing", changeSetId: "cs-1" });
  expect(saved).toEqual({ kind: "answered", changeSetId: "cs-1", threadId: "thread-1" });
  expect(answer).toHaveBeenCalledExactlyOnceWith("cs-1");
});

// Spec: review of E3 round 3 (2): an edit saved before, such as from another tab, writes and answers nothing now.
it("writes nothing for an edit its Run saved before", async () => {
  const answer = vi.fn();
  const step = answeringStep(answer, null, () => Promise.resolve({ savedBefore: true, threadId: "thread-1" }));
  expect(await step.save("fictional-project", NEW, [])).toEqual({ kind: "savedBefore", threadId: "thread-1" });
  expect(commitToChangeSet).not.toHaveBeenCalled();
  expect(answer).not.toHaveBeenCalled();
});

// Spec: Sol on 1c37973bb (P2-2), with ADR-0031 D2: a save of several commits whose first opened the change set and a later
// one failed goes on in that change set next time, so the draft saved then is what it holds, never a replay of the first.
it("goes on in the change set a failed save of several commits opened", async () => {
  vi.mocked(commitToChangeSet)
    .mockImplementationOnce((_project, _choice, _builders, _key, onOpened) => {
      onOpened?.("cs-1");
      return Promise.reject(new Error("conflict"));
    })
    .mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" });
  const answer = vi.fn().mockResolvedValue("thread-1");
  const step = answeringStep(answer, null);
  const commit: CommitBuilder = () => Promise.resolve([]);
  await expect(step.save("fictional-project", NEW, [commit, commit])).rejects.toThrow("conflict");
  expect(await step.save("fictional-project", NEW, [commit])).toEqual({
    kind: "answered",
    changeSetId: "cs-1",
    threadId: "thread-1",
  });
  expect(vi.mocked(commitToChangeSet).mock.calls[1]?.[1]).toEqual({ kind: "existing", changeSetId: "cs-1" });
});
