// @vitest-environment happy-dom
import { act, createElement, Fragment, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ActionRefusal, HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import type { ViewerRefusal } from "../viewerActions";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import WaitingStepView from "./WaitingStepView";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
// The review draws its header and decision first, then what it is given as `evidence`, then its units.
vi.mock("../../../reviews/page/ReviewWorkspace", () => ({
  default: ({
    changeSetId,
    place,
    evidence,
  }: {
    changeSetId: string;
    place: { kind: string; threadId?: string };
    evidence?: ReactNode;
  }) =>
    createElement(
      Fragment,
      null,
      `review of ${changeSetId} in ${place.kind} ${place.threadId ?? ""}`,
      evidence === undefined ? null : createElement(Fragment, null, " | evidence: ", evidence),
    ),
}));
const { humanStepInputs } = vi.hoisted(() => ({
  humanStepInputs: vi.fn(
    (_: {
      payload: HumanStepRequestedPayload;
      opened?: (input: HumanStepRequestedPayload["inputs"][number]) => boolean;
    }) => "inputs, to read ",
  ),
}));
vi.mock("../../entries/HumanStepEntries", () => ({
  HumanStepAnswer: () => "answer form",
  HumanStepInputs: humanStepInputs,
}));
vi.mock("../../../memories/steps/KeepMemoryStep", () => ({ default: () => "keep form" }));
vi.mock("../../../memories/steps/ReviewMemoryStep", () => ({ default: () => "memory review" }));
vi.mock("../../talk/TalkAnswer", () => ({
  default: ({ talk }: { talk: { request: string; answer: string | null } }) =>
    `asked ${talk.request}, answered ${talk.answer ?? ""} | `,
}));
vi.mock("./EditStepView", () => ({ default: () => "edit form" }));
vi.mock("../ForkLink", () => ({ default: ({ fork }: { fork: { threadId: string } }) => `link to ${fork.threadId}` }));
vi.mock("../../../../ui/feedback/BlockedState", () => ({
  default: ({ decision }: { decision: { remedy: { needs: string } | null; projectId: string } }) =>
    `needs ${decision.remedy?.needs ?? "?"} in ${decision.projectId}`,
}));
vi.mock("../../talk/TalkWithAgent", () => ({
  default: ({
    reviewEntry,
    reviewed,
    unavailable,
  }: {
    reviewEntry: number;
    reviewed: string | null;
    unavailable?: string;
  }) =>
    ` talk about ${reviewed ?? "?"} at ${String(reviewEntry)}${unavailable === undefined ? "" : `, not now: ${unavailable}`}`,
}));

const entry = { number: 7 } as ThreadEntry;

function request(
  response: Record<string, unknown>,
  inputs: HumanStepRequestedPayload["inputs"] = [],
): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested",
    step_key: "review",
    instructions: "",
    response,
    inputs,
  } as unknown as HumanStepRequestedPayload;
}

const changeSetInput = {
  slot: "change_set",
  from_entry: 5,
  text: "",
  value: { output_kind: "change_set", change_set_id: "cs-fictional", collection: "content" },
} as unknown as HumanStepRequestedPayload["inputs"][number];

let container: HTMLDivElement;
let root: Root;

/** Request 7 waits, entry 9 is the last; module C allows answering it, or refuses with `refusal` (and `remedy`), and asking the
 * agent with `replyRefusal`; `onForkAt` is there when the viewer may fork. */
async function show(
  payload: HumanStepRequestedPayload,
  refusal: ViewerRefusal | null,
  replyRefusal: ActionRefusal | null = null,
  remedy: unknown = null,
  onForkAt: ((entryNumber: number) => void) | null = null,
  forks: unknown[] | null = null,
  asHost = false,
): Promise<void> {
  // The host is refused what the Run's process schema needs of its host; anyone else's refusal names no source here.
  const source = asHost ? { concern: "viewer", permission_source: "process_schema" } : {};
  const viewer = {
    actions: [
      { action: "answer_request", target: "7", refusal, remedy, ...source },
      { action: "request_reply", target: null, refusal: replyRefusal },
    ],
  };
  const projection = {
    open_human_step: { request_entry: 7, step_key: "confirm", response_kind: "text", audience: "host" },
  };
  const overview = {
    projectId: "fictional-project",
    host: "host-1",
    viewer,
    projection,
    lastEntryNumber: 9,
    workflow: "release-workflow@0002",
  };
  const context = {
    threadId: "thread-1",
    overview,
    nameOf: () => "Hanna",
    onForkAt,
    forks,
    viewerIsHost: asHost,
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(
      createElement(ThreadContext.Provider, { value: context }, createElement(WaitingStepView, { entry, payload })),
    );
    await Promise.resolve();
  });
}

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

// A review, a result or a memory is answered by its owners, whoever hosts: module C allows it until the Run closes.
it("shows a review step as the change set's review in this Thread, also to a curator who may not write (ADR-0031 D4)", async () => {
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput]), null);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1");
});

it("shows what a change set was made from under its decision, its annotations open, never the change set twice", async () => {
  // Spec: the orchestrator's decision on P2-4 (4 Nov 16:12), merging usability round 5 ("Keep the decision within
  // reach") and the designer's objection: the decision bar first, with the change's summary; directly under it the
  // annotations as evidence, open, their spans visible (Johannes looks for them, 10:46: "I don'T see the spans here?");
  // the check and the question flags folded; the review's long detail below. Not at the review's end, where some
  // 20,000 px down (sandbox, 4 Nov) three folded lines went unseen: the review takes them right under its decision.
  const annotations = {
    slot: "annotations",
    from_entry: 3,
    text: "",
    value: { output_kind: "annotations", document: "d@v", label_list: "l@v", annotations: [] },
  } as unknown as HumanStepRequestedPayload["inputs"][number];
  const check = {
    slot: "annotation_check",
    from_entry: 4,
    text: "",
    value: { output_kind: "value", value_kind: "check_report", value: {} },
  } as unknown as HumanStepRequestedPayload["inputs"][number];
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput, annotations, check]), null);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1 | evidence: inputs, to read ");
  expect(container.querySelector("details")).toBeNull();
  const shown = humanStepInputs.mock.lastCall?.[0];
  expect(shown?.payload.inputs.map((input) => input.slot)).toEqual(["annotations", "annotation_check"]);
  expect([annotations, check].map((input) => shown?.opened?.(input) ?? false)).toEqual([true, false]);
});

// E2 (2 Nov): every review of an agent's work offers Talk with the agent; the server decides whether the request offers it.
it("offers Talk with the agent below a change set's review whose request offers it, and says why it isn't the viewer's", async () => {
  await show(request({ kind: "review_change_set", input: "change_set", talk: "talk-step@1" }, [changeSetInput]), null);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1 talk about change_set at 7");
  // A curator who may decide but not run the agent (a saved Run they don't host) sees why the talk isn't theirs.
  await show(
    request({ kind: "review_change_set", input: "change_set", talk: "talk-step@1" }, [changeSetInput]),
    null,
    "saved_not_host",
  );
  expect(container.textContent).toMatch(
    /^review of cs-fictional in step thread-1 talk about change_set at 7, not now: .+/,
  );
  // Proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): the talk is the common review part's, so a memory review offers it too.
  // offers Talk with the agent below a memory review whose request offers it.
  {
    const memoryInput = {
      slot: "memory",
      from_entry: 5,
      text: "",
      value: null,
    } as unknown as HumanStepRequestedPayload["inputs"][number];
    await show(request({ kind: "review_memory", input: "memory", talk: "talk-step@1" }, [memoryInput]), null);
    expect(container.textContent).toBe("memory review talk about ? at 7");
    await show(request({ kind: "review_memory", input: "memory" }, [memoryInput]), null);
    expect(container.textContent).toBe("memory review");
  }
});

// Spec: F105, TR-B1b-04, and the orchestrator's web audit of 25 Nov (item A): a review a talk renewed opens on the person's
// question and the agent's answer, whatever it reviews; a review no talk renewed shows none.
it.each([
  [
    "a change set's review",
    { kind: "review_change_set", input: "change_set", talk: "talk-step@1" },
    "review of cs-fictional",
  ],
  ["a result decision", { kind: "decide_results", input: "result", talk: "talk-step@1" }, "data.review.noResult"],
  ["a memory review", { kind: "review_memory", input: "memory", talk: "talk-step@1" }, "memory review"],
  ["an output review", { kind: "review_output", input: "annotations", talk: "talk-step@1" }, "answer form"],
])("opens %s a talk renewed on the question and the agent's answer", async (_kind, response, review) => {
  const answeredTalk = { request: "Two benefices, not one.", answer: "Corrected: two benefices." };
  await show({ ...request(response, [changeSetInput]), answered_talk: answeredTalk }, null);
  expect(container.textContent).toMatch(
    new RegExp(`^asked Two benefices, not one\\., answered Corrected: two benefices\\. \\| ${review}`),
  );
  await show(request(response, [changeSetInput]), null);
  expect(container.textContent).not.toContain("asked");
});

it("shows any other person step as its answer form, only to someone who may write; to others its inputs, to read (F104)", async () => {
  await show(request({ kind: "text" }), null);
  expect(container.textContent).toBe("answer form");
  await show(request({ kind: "text" }), "saved_not_host");
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

it("shows a person who lacks a permission the Run needs what would open it, beside its inputs, never the answer form", async () => {
  // Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL): only people who may release answer a release Run's steps; module C
  // refuses the others with module A's remedy, which the step shows as every missing permission is shown (GS-8).
  const remedy = { needs: "release", holders: ["Releasers"], deciders: [], can_request: false };
  await show(request({ kind: "release_part", part: "what" }), "missing_permission", null, remedy);
  expect(container.textContent).toBe("inputs, to read needs release in fictional-project");
});

it("offers who may answer a saved Run whose host lacks its permission a fork, never the host's PC", async () => {
  // Spec: Sol's round on 5beabbda8, P2-4, and the orchestrator, 17 Nov: the step never gets its answer there, so the
  // viewer is told why and offered Fork from the latest entry, worded for this case; without fork rights, only the why.
  const onForkAt = vi.fn();
  await show(request({ kind: "release_part", part: "what" }), "host_lacks_permission", null, null, onForkAt);
  expect(container.textContent).toBe(
    "inputs, to read refusals.host_lacks_permission threads.waits.forkYourselfthreads.header.forkAndRun",
  );
  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
  });
  expect(onForkAt).toHaveBeenCalledWith(9);
  await show(request({ kind: "release_part", part: "what" }), "host_lacks_permission");
  expect(container.textContent).toBe("inputs, to read refusals.host_lacks_permission threads.waits.othersForkUnnamed");
});

it("names the host and what they lack where module C says it, as the badge does", async () => {
  // Spec: the orchestrator's walk on 710adf694, fault 1: the line named neither Konrad nor the missing permission.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  await show(request({ kind: "release_part", part: "what" }), "host_lacks_permission", null, remedy);
  expect(container.textContent).toBe("inputs, to read threads.waits.hostLacks threads.waits.othersFork");
});

it("says a fork of the Run completed its process schema, with the way there, and urges no other fork", async () => {
  // Spec: the orchestrator's walk on d0763d1ea, fault 2: after Bruno's fork released, held-release still said "Fork it
  // to go on yourself." with a primary "Fork and run it yourself"; only the header's "1 fork:" line said otherwise.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const fork = (threadId: string, reference: string, completed: boolean) => ({
    threadId,
    projection: { workflow: { reference, completed, active: !completed } },
  });
  const released = [
    fork("fork-open", "release-workflow@0002", false),
    fork("fork-done", "release-workflow@0003", true),
  ];
  await show(request({ kind: "release_part", part: "what" }), "host_lacks_permission", null, remedy, vi.fn(), released);
  expect(container.textContent).toBe(
    "inputs, to read threads.waits.completedInFork link to fork-donethreads.waits.hostLacksthreads.header.forkAndRun",
  );
  expect(container.querySelector("button")?.className).not.toContain("app-button-primary");

  const elsewhere = [fork("fork-other", "other-workflow@0001", true)];
  await show(
    request({ kind: "release_part", part: "what" }),
    "host_lacks_permission",
    null,
    remedy,
    vi.fn(),
    elsewhere,
  );
  expect(container.textContent).toBe(
    "inputs, to read threads.waits.hostLacks threads.waits.forkYourselfthreads.header.forkAndRun",
  );
  expect(container.querySelector("button")?.className).toContain("app-button-primary");
});

it("tells the held Run's own host first that a fork completed its process schema, and keeps what they lack folded", async () => {
  // Spec: the orchestrator's walk 4 on 07cdaf562 (h-en-07, h-de-04): after Bruno's fork released, everyone reading
  // held-release was told so but Konrad, its host, whose step says what he lacks. A reader who isn't held isn't told.
  // Walk 5 on 09cfe156d, h1: under that line "You need … Ask for it" still led; the line leads, the remedy stays, folded.
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
  const released = [
    {
      threadId: "fork-done",
      projection: { workflow: { reference: "release-workflow@0003", completed: true, active: false } },
    },
  ];
  await show(request({ kind: "release_part", part: "what" }), "missing_permission", null, remedy, null, released, true);
  expect(container.textContent).toBe(
    "inputs, to read threads.waits.completedInFork link to fork-donethreads.waits.remedyHereneeds release in fictional-project",
  );
  const folded = container.querySelector("details");
  expect(folded?.open).toBe(false);
  expect(folded?.querySelector("summary")?.textContent).toBe("threads.waits.remedyHere");
  expect(folded?.textContent).toContain("needs release in fictional-project");
  await show(request({ kind: "release_part", part: "what" }), "missing_permission", null, remedy, null, released);
  expect(container.textContent).toBe("inputs, to read needs release in fictional-project");
});

it("shows a memory's review to an approver who may not write, and its keep form only to someone who may (ADR-0031 D5)", async () => {
  await show(request({ kind: "review_memory", input: "memory" }), null);
  expect(container.textContent).toBe("memory review");
  await show(request({ kind: "keep_memory", origin: "origin" }), null);
  expect(container.textContent).toBe("keep form");
  await show(request({ kind: "keep_memory", origin: "origin" }), "saved_not_host");
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

it("offers no owner's view of a closed Run's request: it takes no answer, and says why (W-22 slice 2)", async () => {
  await show(request({ kind: "review_memory", input: "memory" }), "closed");
  expect(container.textContent).toBe("inputs, to read refusals.closed");
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput]), "closed");
  expect(container.textContent).toBe("inputs, to read refusals.closed");
});
