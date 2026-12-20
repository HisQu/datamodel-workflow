// @vitest-environment happy-dom
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AgentSetupRecord } from "../../../api/generated/threadLive/serverToBrowser";
import type { TurnFinishedPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { AgentSetupSummary } from "./AgentSetupView";
import { entry, NO_USAGE } from "./logFixtures";
import { TurnFinishedBody } from "./TurnEntries";

const context = vi.hoisted((): { mayReply: boolean; failedReply: string | null } => ({
  mayReply: true,
  failedReply: null,
}));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => ({
    threadId: "fictional-thread",
    overview: {
      viewer: {
        actions: [
          { action: "request_reply", target: context.failedReply, refusal: context.mayReply ? null : "saved_not_host" },
        ],
      },
    },
  }),
}));

const text = (markup: string) => markup.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const digest = (digit: string) => `sha256:${digit.repeat(64)}`;

/** A fictional user's setup: one instruction file, a skill, a ticked and an unticked server. */
const extended: AgentSetupRecord = {
  setup: "extend",
  personal_layer: {
    instruction_files: [{ scope: "user", sha256: digest("1"), bytes: 812 }],
    skills: [{ name: "fictional-notes-style", sha256: digest("2") }],
    mcp_servers: [
      { name: "fictional-mail", loaded: false },
      { name: "fictional-notes", loaded: true },
    ],
    plugins: [],
    hooks: { PreToolUse: 1 },
    memory_read: "off",
    memory_write: "off",
  },
  dmw_layer: { instructions_sha256: digest("3"), skills: [], skills_offered_by: "mcp" },
  setup_digest: digest("4"),
};

const finished = (outcome: TurnFinishedPayload["outcome"], agentSetup: AgentSetupRecord | null) =>
  ({
    kind: "turn_finished",
    turn_id: "a1",
    request_entry: 1,
    outcome,
    stop_reason: null,
    agent_messages: [],
    local_tool_calls: [],
    output_entry: null,
    usage: NO_USAGE,
    agent: { name: "fictional-agent", version: null, model_id: null },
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
    agent_setup: agentSetup,
  }) as TurnFinishedPayload;

const renderTurn = (payload: TurnFinishedPayload) =>
  text(
    renderToStaticMarkup(
      createElement(
        MemoryRouter,
        null,
        createElement(TurnFinishedBody, { entry: entry(2, payload), payload, turnStep: null }),
      ),
    ),
  );

beforeEach(async () => {
  await i18n.changeLanguage("en");
  context.mayReply = true;
  context.failedReply = null;
});

describe("what an agent turn ran with (agent-profiles.md AP-3)", () => {
  it("names the setup, counts what loaded, lists names and the digest, and says memory saving is off", () => {
    const shown = text(
      renderToStaticMarkup(createElement("dl", null, createElement(AgentSetupSummary, { setup: extended }))),
    );
    expect(shown).toContain("Yours + DMW · 1 personal skill, 1 MCP server, 1 instruction file");
    expect(shown).toContain("fictional-notes (loaded)");
    expect(shown).toContain("fictional-mail (not ticked, off)");
    expect(shown).toContain("saving: off");
    expect(shown).toContain(digest("4"));
  });

  // Sol r2 R2-01: on a reply, only at the failed reply module C names for another try.
  it("offers Try with DMW only on a failed turn that ran with the user's setup, and only there", () => {
    expect(renderTurn(finished("failed", extended))).not.toContain("Try with DMW only");
    context.failedReply = "1";
    expect(renderTurn(finished("failed", extended))).toContain("Try with DMW only");
    expect(renderTurn(finished("completed", extended))).not.toContain("Try with DMW only");
    expect(renderTurn(finished("failed", { ...extended, setup: "dmw_only", personal_layer: null }))).not.toContain(
      "Try with DMW only",
    );
    expect(renderTurn(finished("failed", null))).not.toContain("Try with DMW only");
    context.mayReply = false;
    expect(renderTurn(finished("failed", extended))).not.toContain("Try with DMW only");
  });

  // Spec: usability audit A3-3 (the orchestrator's run-recovery brief, 26 Nov): the reply that failed offers Try again,
  // which hands over the same message (module C names that reply as the target of a new reply request).
  it("offers Try again on the failed reply module C names, and on no other turn", () => {
    expect(renderTurn(finished("failed", null))).not.toContain("Try again");
    context.failedReply = "1";
    expect(renderTurn(finished("failed", null))).toContain("Try again");
    expect(renderTurn({ ...finished("failed", null), request_entry: 5 })).not.toContain("Try again");
    context.mayReply = false;
    expect(renderTurn(finished("failed", null))).not.toContain("Try again");
  });
});

// Spec: IM-THREAD "A Run says a thing once" (#209 residual, status focus): a failed turn's recorded problem already says,
// in its notice, that the turn failed; no outcome chip repeats it under the notice. Without a problem the chip says it.
describe("a failed turn in the log", () => {
  const problem = { code: "turn_interrupted", title: "", status: 500, detail: "", details: {} };
  // What a reader sees: the markup without its closed folds, whose technical details may name the outcome.
  const visible = (payload: TurnFinishedPayload) => {
    const shown = document.createElement("div");
    shown.innerHTML = renderToStaticMarkup(
      createElement(
        MemoryRouter,
        null,
        createElement(TurnFinishedBody, { entry: entry(2, payload), payload, turnStep: null }),
      ),
    );
    shown.querySelectorAll("details:not([open])").forEach((fold) => {
      fold.remove();
    });
    return text(shown.textContent);
  };
  it("says its failure once, in the problem's notice", () => {
    const shown = visible({ ...finished("failed", null), problem });
    expect(shown).toContain(i18n.t("errors.problem.turn_interrupted.title"));
    expect(shown).not.toContain(i18n.t("threads.turn.outcomes.failed"));
    // names the outcome where no problem says it.
    expect(visible(finished("cancelled", null))).toContain(i18n.t("threads.turn.outcomes.cancelled"));
  });
});
