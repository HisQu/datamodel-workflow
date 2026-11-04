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

const context = vi.hoisted(() => ({ mayReply: true }));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => ({
    threadId: "fictional-thread",
    overview: { viewer: { actions: [{ action: "request_reply", target: null, refusal: context.mayReply ? null : "saved_not_host" }] } },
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
  text(renderToStaticMarkup(createElement(MemoryRouter, null, createElement(TurnFinishedBody, { entry: entry(2, payload), payload, turnStep: null }))));

beforeEach(async () => {
  await i18n.changeLanguage("en");
  context.mayReply = true;
});

describe("what an agent turn ran with (agent-profiles.md AP-3)", () => {
  it("names the setup, counts what loaded, lists names and the digest, and says memory saving is off", () => {
    const shown = text(renderToStaticMarkup(createElement("dl", null, createElement(AgentSetupSummary, { setup: extended }))));
    expect(shown).toContain("Ran with your setup + DMW · 1 personal skill, 1 MCP server, 1 instruction file");
    expect(shown).toContain("fictional-notes (loaded)");
    expect(shown).toContain("fictional-mail (not ticked, off)");
    expect(shown).toContain("saving: off");
    expect(shown).toContain(digest("4"));
  });

  it("offers Try with DMW only on a failed turn that ran with the user's setup, and only there", () => {
    expect(renderTurn(finished("failed", extended))).toContain("Try with DMW only");
    expect(renderTurn(finished("completed", extended))).not.toContain("Try with DMW only");
    expect(renderTurn(finished("failed", { ...extended, setup: "dmw_only", personal_layer: null }))).not.toContain("Try with DMW only");
    expect(renderTurn(finished("failed", null))).not.toContain("Try with DMW only");
    context.mayReply = false;
    expect(renderTurn(finished("failed", extended))).not.toContain("Try with DMW only");
  });
});
