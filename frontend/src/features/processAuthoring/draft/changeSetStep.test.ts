import { beforeEach, expect, it, vi } from "vitest";
import { commitToChangeSet } from "../../changeSets/changeSetChoice";
import { answeringStep } from "./changeSetStep";

vi.mock("../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn() }));

const NEW = { kind: "new", title: "Fictional edit" } as const;

beforeEach(() => { vi.mocked(commitToChangeSet).mockReset(); });

it("answers the edit step with the change set it saved, in the Thread the answer names (ADR-0031 D2)", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" });
  const answer = vi.fn().mockResolvedValue("thread-1");
  expect(await answeringStep(answer, null).save("fictional-project", NEW, [])).toEqual({ kind: "answered", changeSetId: "cs-1", threadId: "thread-1" });
  expect(answer).toHaveBeenCalledExactlyOnceWith("cs-1");
});

it("answers again with the same change set after a failed answer, so a retried save makes no second one", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "proposed", changeSetId: "cs-1" }).mockResolvedValueOnce({ kind: "nothingToChange" });
  const answer = vi.fn().mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce("thread-1");
  const step = answeringStep(answer, null);
  await expect(step.save("fictional-project", NEW, [])).rejects.toThrow("offline");
  expect(await step.save("fictional-project", NEW, [])).toEqual({ kind: "answered", changeSetId: "cs-1", threadId: "thread-1" });
  expect(vi.mocked(commitToChangeSet).mock.calls[1]?.[1]).toEqual({ kind: "existing", changeSetId: "cs-1" });
  expect(answer.mock.calls).toEqual([["cs-1"], ["cs-1"]]);
});

it("answers nothing when the edits change nothing", async () => {
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "nothingToChange" });
  const answer = vi.fn();
  expect(await answeringStep(answer, null).save("fictional-project", NEW, [])).toEqual({ kind: "nothingToChange" });
  expect(answer).not.toHaveBeenCalled();
});
