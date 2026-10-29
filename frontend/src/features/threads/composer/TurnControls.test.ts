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
}));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ ...context, threadId: "fictional-thread", overview: { attachedConnector: "host-pc" }, stepName: () => "Prepare the entry" }) }));
vi.mock("../entries/useApprovalPage", () => ({ useApprovalTarget: (connector: string | null) => connector === null ? null : ({ connectorId: connector, pc: "Desk PC", pageServed: false, elsewhere: true }) }));

const approval: ToolApproval = {
  toolName: "expand_abbreviations",
  toolReference: "tool@fictional",
  connectorCommand: "dmw-connector tools approve --server https://example.invalid",
  answerable: {
    threadId: "fictional-thread", turnId: "tool-turn",
    pending: {
      request_id: "fictional-request", input_digest: "sha256:fictional", expires_at: "2026-10-30T00:00:00Z", web_app_answers: "accepted",
      tool: { tool_ref: "tool@fictional", tool_name: "expand_abbreviations", description: null, runtime: "node", requires_python: null, dependencies: [], author: "Fictional author", reviewers: [], provenance_known: true, model_use: "none", model: null, limits: null, input_kinds: [], workspace_files: [], reads_sources: false },
    },
  },
};

beforeEach(async () => {
  await i18n.changeLanguage("en");
  context.viewerIsHost = true;
  context.openTurn = { turnId: "tool-turn", executor: "tool", state: "queued", stepKey: "prepare", requestedAt: "2026-10-29T00:00:00Z", work: null, awaitingApproval: true };
  context.runApprovals = new Map([["tool-turn", approval]]);
});

// Spec: RL-1 and TA-6: the activity indicator offers the host an answer, also for a tool called by an agent.
it.each(["tool", "agent"] as const)("offers one inline approval beside Cancel while the open turn is %s", (executor) => {
  if (context.openTurn === null) throw new Error("The fixture needs an open turn");
  if (executor === "agent") context.openTurn = { ...context.openTurn, turnId: "agent-turn", executor, state: "running", awaitingApproval: false };
  const markup = renderToStaticMarkup(createElement(TurnControls));
  expect(markup).toContain("expand_abbreviations wants to run on Desk PC");
  expect(markup.match(/>Approve</g)).toHaveLength(1);
  expect(markup.match(/>Decline</g)).toHaveLength(1);
  expect(markup).toContain(">Cancel<");
});

it("leaves the answer to the host when another participant sees the activity", () => {
  context.viewerIsHost = false;
  const markup = renderToStaticMarkup(createElement(TurnControls));
  expect(markup).not.toContain(">Approve<");
  expect(markup).not.toContain(">Decline<");
});
