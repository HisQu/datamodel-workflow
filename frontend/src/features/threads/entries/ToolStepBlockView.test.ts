import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { StepDisplayState, ThreadEntry, TurnFinishedPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import type * as Reviews from "../../reviews";
import { changeSetOutput, checkOutput, entry, NO_USAGE, toolFinished, toolRequested } from "./logFixtures";
import { logView, type ToolStepBlock } from "./logBlocks";
import ToolStepBlockView from "./ToolStepBlockView";
import { TurnFinishedBody } from "./TurnEntries";

const STEP_NAMES: Record<string, string> = { check: "Run the checks" };
const context = vi.hoisted(() => ({
  highlightedEntry: null as number | null,
  openRuns: new Map<string, StepDisplayState>([["t1", "running"]]),
  turnProgress: new Map<string, { modelBytes: number | null; work: { done: number; total: number } | null }>(),
}));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => ({
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project" },
    highlightedEntry: context.highlightedEntry,
    openRuns: context.openRuns,
    turnProgress: context.turnProgress,
    viewerIsHost: true,
    onForkAt: null,
    outputsInStep: new Set<number>(),
    // No review in these logs shows a change set, so a step's change set is drawn where it was made.
    changeSetReviewAt: () => null,
    requestInStep: null,
    stepName: (stepKey: string | null) => (stepKey === null ? "" : (STEP_NAMES[stepKey] ?? stepKey)),
  }),
}));

// The review's own view of a change set's items (ADR-0031 D4); here it only says which change set it shows.
vi.mock("../../reviews", async (importOriginal) => ({
  ...(await importOriginal<typeof Reviews>()),
  ReviewedChangeSet: ({ changeSetId }: { changeSetId: string }) => `What ${changeSetId} models`,
}));
vi.mock("./useApprovalPage", () => ({ useApprovalTarget: () => ({ connectorId: "host-pc", pc: "Desk PC", pageServed: true, elsewhere: false }) }));

// A step's output asks the agent about it from a selection (F96), which needs the workspace.
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ split: { isOpen: true, open: vi.fn() } }) }));

const render = (entries: readonly ThreadEntry[]) => {
  const block = logView(entries).blocks[0] as ToolStepBlock;
  return renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ToolStepBlockView, { block })));
};
const text = (markup: string) => markup.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

beforeEach(async () => {
  await i18n.changeLanguage("en");
  context.highlightedEntry = null;
  context.openRuns = new Map([["t1", "running"]]);
  context.turnProgress = new Map();
});

describe("a tool step's block", () => {
  it("shows a built-in tool's supplied line in the selected language", async () => {
    const result = toolFinished(46, "t1", "completed", [45]);
    const summary = { en: "Ran the checks → pass", de: "Prüfungen ausgeführt → bestanden" };
    const finished = { ...result, payload: { ...result.payload, summary } };
    const entries = [toolRequested(44, "t1"), checkOutput(45, "t1", ["pass"]), finished];
    expect(text(render(entries))).toContain(summary.en);
    await i18n.changeLanguage("de");
    expect(text(render(entries))).toContain(summary.de);
  });

  it("reads as the step's name and its checks' counts, with no link to a separate review (F163)", () => {
    const markup = render([toolRequested(44, "t1"), checkOutput(45, "t1", ["pass", "pass", "pass"]), toolFinished(46, "t1", "completed", [45])]);
    expect(text(markup)).toContain("Run the checks");
    expect(text(markup)).toContain("3 passed");
    expect(markup).not.toContain('href="/reviews/');
    // The bookkeeping stays one click away, not in view.
    expect(markup).not.toContain("Completed");
    expect(markup).not.toContain("Fictional check 0");
    expect(markup).not.toContain("Built in");
    expect(markup).toContain("Details");
  });

  it("lets a selection in the value's summary ask the agent about its entry, Details closed (F96, Sol P1)", () => {
    const markup = render([toolRequested(44, "t1"), checkOutput(45, "t1", ["pass", "pass", "pass"]), toolFinished(46, "t1", "completed", [45])]);
    const summary = markup.slice(0, markup.indexOf("<details"));
    expect(summary).toContain("data-chat-subject");
    expect(text(summary)).toContain("3 passed");
  });

  it("names the checks that didn't pass", () => {
    const markup = text(render([toolRequested(44, "t1"), checkOutput(45, "t1", ["pass", "fail", "cannot_run"]), toolFinished(46, "t1")]));
    expect(markup).toContain("1 failed, 1 could not run, 1 passed");
    expect(markup).toContain("Fictional check 1 fail");
    expect(markup).toContain("Fictional check 2 cannot_run");
    expect(markup).not.toContain("Fictional check 0 pass");
  });

  it("says a change set was proposed and shows what it models; the Run's review step is the way in, not a link (F163, ADR-0031 D4)", () => {
    const markup = render([toolRequested(10, "t1", "render"), changeSetOutput(11, "t1"), toolFinished(12, "t1")]);
    expect(text(markup)).toContain("render");
    expect(text(markup)).toContain("Proposed a change set.");
    expect(text(markup)).toContain("What change-set-2 models");
    expect(markup).not.toContain('href="/reviews/');
  });

  it("says the step is running until its result arrives", () => {
    expect(text(render([toolRequested(44, "t1")]))).toContain("Run the checks running…");
  });

  it("shows no activity for a run module C no longer lists as open, as a branch's copy of its parent's run (W-22, D28)", () => {
    context.openRuns = new Map();
    const shown = text(render([toolRequested(44, "t1")]));
    expect(shown).toContain("Run the checks");
    expect(shown).not.toContain("running…");
    expect(shown).not.toContain("waiting");
  });

  it("says a step whose tool waits for its approval waits, not runs, and leaves the prompt to the activity indicator (TR-B1-01, RL-1, F104)", () => {
    context.openRuns = new Map([["t1", "approval"]]);
    const shown = text(render([toolRequested(44, "t1")]));
    expect(shown).toContain("Run the checks waiting for approval");
    expect(shown).not.toContain("running…");
    expect(shown).not.toContain("Open the approvals on Desk PC");
  });

  it("says an agent's tool run waits for a free slot when module C says so, though it is not the open turn (W-22, X-2)", () => {
    context.openRuns = new Map([["t1", "slot"]]);
    const shown = text(render([toolRequested(44, "t1")]));
    expect(shown).toContain("Run the checks waiting for free capacity");
    expect(shown).not.toContain("running…");
  });

  // Spec: WD-4 L-2a, R3-2 (a): a run reports its download and its count under its own turn, an agent's `run_tool` call
  // too; its own block shows them while it runs.
  it("shows the model its run fetches, then its count of its work, from its own turn's progress", () => {
    context.turnProgress = new Map([["t1", { modelBytes: 512_000_000, work: null }]]);
    expect(text(render([toolRequested(44, "t1")]))).toContain("Downloading the embedding model · 512 MB");
    context.turnProgress = new Map([["t1", { modelBytes: null, work: { done: 2, total: 5 } }]]);
    expect(text(render([toolRequested(44, "t1")]))).toContain("2 of 5");
    context.turnProgress = new Map([["another-turn", { modelBytes: 512_000_000, work: null }]]);
    expect(text(render([toolRequested(44, "t1")]))).not.toContain("512 MB");
  });

  // Spec: WD-4 L-2a, D2-6 (Sol design review r0, F3): the block names C's state, so a run not yet sent on never reads running.
  it("says a run C shows queued waits to start, and one whose host's PC is offline waits for it", () => {
    context.openRuns = new Map([["t1", "queued"]]);
    expect(text(render([toolRequested(44, "t1")]))).toContain("Run the checks waiting to start");
    context.openRuns = new Map([["t1", "offline"]]);
    const offline = text(render([toolRequested(44, "t1")]));
    expect(offline).toContain("Run the checks waiting for the PC this Run runs on");
    expect(offline).not.toContain("running…");
  });

  it("shows an outcome that isn't the expected one", () => {
    expect(text(render([toolRequested(44, "t1"), toolFinished(45, "t1", "failed")]))).toContain("Failed");
  });

  it("opens Details on a cited entry of the step, with each entry's number", () => {
    context.highlightedEntry = 46;
    const markup = render([toolRequested(44, "t1"), checkOutput(45, "t1", ["pass"]), toolFinished(46, "t1", "completed", [45])]);
    expect(markup).toContain("<details open");
    expect(markup).toContain('id="entry-44"');
    expect(markup).toContain('id="entry-46"');
    expect(text(markup)).toContain("Run the checks: result");
  });
});

describe("an agent turn's result", () => {
  const finished = (outcome: TurnFinishedPayload["outcome"]) =>
    ({
      kind: "turn_finished",
      turn_id: "a1",
      request_entry: 1,
      outcome,
      stop_reason: null,
      agent_messages: ["Fictional answer."],
      local_tool_calls: [],
      output_entry: null,
      usage: { ...NO_USAGE, total: { ...NO_USAGE.total, input_tokens: 30, output_tokens: 25685, cost: { amount: 1.7657, currency: "USD" } } },
      agent: { name: "@agentclientprotocol/claude-agent-acp", version: "0.93.0", model_id: "default" },
      session_use: null,
      agent_compacted_context: false,
      provider_contact: "confirmed",
      problem: null,
      connector_id: null,
      permission_profile: "dmw_tools_only",
      started_at: null,
      finished_at: null,
      redacted_patterns: [],
      reported_by: "connector",
    }) as TurnFinishedPayload;
  const renderTurn = (outcome: TurnFinishedPayload["outcome"]) => {
    const payload = finished(outcome);
    return renderToStaticMarkup(createElement(MemoryRouter, null, createElement(TurnFinishedBody, { entry: entry(2, payload), payload })));
  };
  const visible = (markup: string) => text(markup.slice(0, markup.indexOf("<details")));

  it("shows the answer and its cost; the agent package and tokens wait in Details", () => {
    const markup = renderTurn("completed");
    expect(visible(markup)).toContain("Fictional answer.");
    expect(visible(markup)).toContain("Cost $1.77");
    expect(visible(markup)).not.toContain("Completed");
    expect(visible(markup)).not.toContain("claude-agent-acp");
    expect(visible(markup)).not.toContain("25,685");
    expect(text(markup)).toContain("claude-agent-acp");
  });

  it("shows a failure", () => {
    expect(visible(renderTurn("failed"))).toContain("Failed");
  });

  it("doesn't round a cost under a cent to nothing", () => {
    const payload = finished("completed");
    const cheap = { ...payload, usage: { ...payload.usage, total: { ...payload.usage.total, cost: { amount: 0.0042, currency: "USD" } } } };
    const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(TurnFinishedBody, { entry: entry(2, cheap), payload: cheap })));
    expect(visible(markup)).toContain("Cost $0.0042");
  });
});
