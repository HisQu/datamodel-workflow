import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import type { ToolApproval } from "../entries/toolApproval";
import type { OpenTurnView } from "../page/threadPageContext";
import TurnControls from "./TurnControls";

const context = vi.hoisted(() => ({
  openTurn: null as OpenTurnView | null,
  runApprovals: new Map<string, ToolApproval>(),
  viewerIsHost: true,
  cancelRefusal: null as "saved_not_host" | null,
  needsConnector: true,
}));
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    ...context,
    threadId: "fictional-thread",
    overview: {
      attachedConnector: "host-pc",
      host: "Bruno",
      needs: { connector: context.needsConnector, llm: context.needsConnector },
      viewer: {
        actions: ["tool-turn", "agent-turn"].map((target) => ({
          action: "cancel_turn",
          target,
          refusal: context.cancelRefusal,
        })),
      },
    },
    nameOf: (id: string) => id,
    stepName: () => "Prepare the entry",
  }),
}));
// No live progress: the work count and the model fetch are the progress slice's (M4 P3).
vi.mock("../live/threadLiveContext", () => ({ useTurnProgress: () => undefined }));
vi.mock("../entries/useApprovalPage", () => ({
  useApprovalTarget: (connector: string | null) =>
    connector === null ? null : { connectorId: connector, pc: "Desk PC", pageServed: false, elsewhere: true },
}));

const approval: ToolApproval = {
  toolName: "expand_abbreviations",
  stepKey: "prepare",
  toolReference: "tool@fictional",
  connectorCommand: "dmw-connector tools approve --server https://example.invalid",
  answerable: {
    threadId: "fictional-thread",
    turnId: "tool-turn",
    pending: {
      request_id: "fictional-request",
      input_digest: "sha256:fictional",
      expires_at: "2026-10-30T00:00:00Z",
      tool: {
        tool_ref: "tool@fictional",
        tool_name: "expand_abbreviations",
        description: null,
        runtime: "node",
        requires_python: null,
        dependencies: [],
        author: "Fictional author",
        reviewers: [],
        provenance_known: true,
        model_use: "none",
        model: null,
        limits: null,
        input_kinds: [],
        workspace_files: [],
        reads_sources: false,
      },
    },
  },
};

beforeEach(async () => {
  await i18n.changeLanguage("en");
  context.viewerIsHost = true;
  context.cancelRefusal = null;
  context.needsConnector = true;
  context.openTurn = {
    turnId: "tool-turn",
    executor: "tool",
    runsOnServer: false,
    state: "queued",
    stepKey: "prepare",
    requestedAt: "2026-10-29T00:00:00Z",
    displayState: "approval",
    waitingForSlotSince: null,
  };
  context.runApprovals = new Map([["tool-turn", approval]]);
});

// Spec: RL-1 and TA-6: the activity indicator offers the host an answer, also for a tool called by an agent.
it.each(["tool", "agent"] as const)(
  "offers one inline approval beside Cancel while the open turn is %s",
  (executor) => {
    if (context.openTurn === null) throw new Error("The fixture needs an open turn");
    if (executor === "agent")
      context.openTurn = {
        ...context.openTurn,
        turnId: "agent-turn",
        executor,
        state: "running",
        displayState: "approval",
        waitingForSlotSince: null,
      };
    const markup = renderToStaticMarkup(createElement(TurnControls));
    // VF0-J1-01: the heading names the step by its reviewed name; the protocol name waits behind Details.
    expect(markup).toContain("Prepare the entry wants to run on Desk PC");
    expect(markup.indexOf("expand_abbreviations")).toBeGreaterThan(markup.indexOf("Use a command instead"));
    expect(markup.match(/>Approve</g)).toHaveLength(1);
    expect(markup.match(/>Decline</g)).toHaveLength(1);
    expect(markup).toContain(">Cancel<");
  },
);

it("leaves the answer to the host when another participant sees the activity", () => {
  context.viewerIsHost = false;
  const markup = renderToStaticMarkup(createElement(TurnControls));
  expect(markup).not.toContain(">Approve<");
  expect(markup).not.toContain(">Decline<");
});

// Spec: X-2. A turn the host's PC has no free slot for waits, says where, and can be cancelled.
it("says a turn waiting for a free slot waits on the host's PC, never that the agent works", () => {
  context.runApprovals = new Map();
  context.openTurn = {
    turnId: "agent-turn",
    executor: "agent",
    runsOnServer: false,
    state: "queued",
    stepKey: null,
    requestedAt: "2026-10-29T00:00:00Z",
    displayState: "slot",
    waitingForSlotSince: "2026-10-29T00:00:05Z",
  };
  const markup = renderToStaticMarkup(createElement(TurnControls));
  expect(markup).toContain("Waiting for free capacity on Desk PC");
  expect(markup).not.toContain("Agent working");
  expect(markup).not.toContain("animate-spin");
  expect(markup).toContain(">Cancel<");

  context.viewerIsHost = false;
  expect(renderToStaticMarkup(createElement(TurnControls))).toContain(
    "Waiting for free capacity on the PC this Run runs on",
  );
});

// Spec: Sol code review c1 C1-03 / c2 I1 (WD-4 L-2a): a turn whose record ended before its result entry, as a cancel
// publishes, isn't working: no spinner beside it.
it("shows no spinner for a turn C says ended, as a cancelled one before its result arrives", () => {
  context.runApprovals = new Map();
  context.openTurn = {
    turnId: "tool-turn",
    executor: "tool",
    runsOnServer: false,
    state: "cancelled",
    stepKey: null,
    requestedAt: "2026-10-29T00:00:00Z",
    displayState: "failed",
    waitingForSlotSince: null,
  };
  expect(renderToStaticMarkup(createElement(TurnControls))).not.toContain("animate-spin");
});

// Spec: taste r1 T1-2 (WD-4 L-2a): with the host's PC offline, the turn waits for it to reconnect, as module C says, before any slot.
it("says a turn of a Run whose host's PC is offline waits for it to reconnect, without a spinner", () => {
  context.runApprovals = new Map();
  context.openTurn = {
    turnId: "agent-turn",
    executor: "agent",
    runsOnServer: false,
    state: "queued",
    stepKey: null,
    requestedAt: "2026-10-29T00:00:00Z",
    displayState: "offline",
    waitingForSlotSince: "2026-10-29T00:00:05Z",
  };
  const markup = renderToStaticMarkup(createElement(TurnControls));
  expect(markup).toContain("Waiting for the PC this Run runs on to reconnect");
  expect(markup).not.toContain("Waiting for free capacity");
  expect(markup).not.toContain("animate-spin");
});

// Spec: package run-needs-honest, Sol r3: a Run that needs no PC shows no connector state, so someone who may not cancel
// its built-in tool hears whose Run it is, never that it is not connected; a Run on a PC keeps that reason.
it("says whose Run it is, not that it is unconnected, when Cancel is refused in a Run that needs no PC", () => {
  context.viewerIsHost = false;
  context.runApprovals = new Map();
  context.cancelRefusal = "saved_not_host";
  context.openTurn = {
    turnId: "tool-turn",
    executor: "tool",
    runsOnServer: true,
    state: "dispatched",
    stepKey: "prepare",
    requestedAt: "2026-10-29T00:00:00Z",
    displayState: "running",
    waitingForSlotSince: null,
  };
  context.needsConnector = false;
  const noPc = renderToStaticMarkup(createElement(TurnControls));
  expect(noPc).toContain("Only Bruno can run the steps of this Run.");
  expect(noPc).not.toContain("not connected");
  context.needsConnector = true;
  expect(renderToStaticMarkup(createElement(TurnControls))).toContain("This Run is not connected");
});
