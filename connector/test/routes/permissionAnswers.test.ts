import path from "node:path";

import type { PermissionOption, ToolCallUpdate } from "@agentclientprotocol/sdk";
import { beforeEach, describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { answerFor, decidePermission, mcpServerOfToolCall, type PermissionContext } from "../../src/routes/acp/permissionAnswers.js";
import { WorkspaceBoundary } from "../../src/workspaces/workspaceBoundary.js";
import { temporaryDirectory } from "../support/fixtures.js";

let workspaceRoot: string;
let inside: string;
let outside: string;
beforeEach(() => {
  workspaceRoot = temporaryDirectory("workspace");
  inside = path.join(workspaceRoot, "notes", "a.txt");
  outside = path.resolve(workspaceRoot, "..", "elsewhere.txt");
});

const options: PermissionOption[] = [
  { optionId: "always", name: "Always allow", kind: "allow_always" },
  { optionId: "once", name: "Allow", kind: "allow_once" },
  { optionId: "no", name: "Reject", kind: "reject_once" },
  { optionId: "never", name: "Never", kind: "reject_always" },
];

function context(overrides: Partial<PermissionContext["profile"]> = {}, allowedMcpServers = ["dmw"]): PermissionContext {
  return {
    profile: { ...defaultPermissionProfile, workspace: "notes", ...overrides },
    workspace: new WorkspaceBoundary(workspaceRoot),
    allowedMcpServers: new Set(allowedMcpServers),
    draftFile: null,
  };
}

function call(kind: NonNullable<ToolCallUpdate["kind"]> | null, locations: string[] = [], extra: Partial<ToolCallUpdate> = {}): ToolCallUpdate {
  return { toolCallId: "t", kind, locations: locations.map((location) => ({ path: location })), ...extra };
}

describe("permission answers (connector.md CN-8)", () => {
  it.each(["read", "search"] as const)("denies %s without explicit locations", (kind) => {
    expect(decidePermission(call(kind, []), context({ read: "allow" }))).toBe("deny");
    expect(decidePermission({ toolCallId: "t", kind }, context({ read: "allow" }))).toBe("deny");
    expect(decidePermission(call(kind, [], { locations: null }), context({ read: "allow" }))).toBe("deny");
  });

  it("allows reads only inside the workspace and only when the profile allows reading", () => {
    expect(decidePermission(call("read", [inside]), context({ read: "allow" }))).toBe("allow");
    expect(decidePermission(call("search", [inside, outside]), context({ read: "allow" }))).toBe("deny");
    expect(decidePermission(call("read", [inside]), context({ read: "deny" }))).toBe("deny");
  });

  it("treats edit, delete and move as writes with the same location rule", () => {
    for (const kind of ["edit", "delete", "move"] as const) {
      expect(decidePermission(call(kind, [inside]), context({ write: "allow" }))).toBe("allow");
      expect(decidePermission(call(kind, [outside]), context({ write: "allow" }))).toBe("deny");
    }
  });

  it("denies a write that names no location, or one in the agents' own configuration (security M-8)", () => {
    const writes = context({ write: "allow" });
    expect(decidePermission(call("edit", [inside]), writes)).toBe("allow");
    expect(decidePermission(call("edit", []), writes)).toBe("deny");
    expect(decidePermission(call("delete"), writes)).toBe("deny");
    for (const configuration of [".claude/settings.json", ".mcp.json", "sub/.codex/config.toml", ".Gemini/settings.json"]) {
      expect(decidePermission(call("edit", [path.join(workspaceRoot, configuration)]), writes)).toBe("deny");
    }
  });

  it("follows the execute and fetch settings, always allows thinking", () => {
    expect(decidePermission(call("execute"), context({ execute: "allow" }))).toBe("allow");
    expect(decidePermission(call("execute"), context())).toBe("deny");
    expect(decidePermission(call("fetch"), context({ fetch: "allow" }))).toBe("allow");
    expect(decidePermission(call("think"), context())).toBe("allow");
  });

  it("denies other kinds except calls of DMW's and allowed skill servers", () => {
    const dmwCall = call("other", [], { title: "mcp__dmw__read_source_text" });
    const claudeMetaCall = call("other", [], { _meta: { claudeCode: { mcpServer: { name: "zotero", source: "user" } } } });
    const codexCall = call("other", [], { title: "MCP lookup on zotero" });
    expect(decidePermission(dmwCall, context())).toBe("allow");
    expect(decidePermission(claudeMetaCall, context())).toBe("deny");
    expect(decidePermission(claudeMetaCall, context({}, ["dmw", "zotero"]))).toBe("allow");
    expect(decidePermission(codexCall, context({}, ["dmw", "zotero"]))).toBe("allow");
    expect(decidePermission(call("switch_mode"), context())).toBe("deny");
    expect(decidePermission(call(null), context())).toBe("deny");
    expect(mcpServerOfToolCall(call("other", [], { title: "Run shell" }))).toBeNull();
  });

  it("answers Codex's MCP tool approvals by server, though Codex names them execute (Q-54)", () => {
    // codex-acp 2.2: the call itself is titled `mcp.<server>.<tool>`; the approval carries
    // only its ID, kind `execute` and `_meta.is_mcp_tool_approval`.
    const correlated = call("execute", [], { title: "mcp.dmw.read_source_text" });
    const standalone = call("execute", [], { title: "MCP tool call approval", rawInput: { serverName: "zotero", description: "Run lookup?" } });
    expect(decidePermission(correlated, context(), true)).toBe("allow");
    expect(decidePermission(correlated, context({}, ["zotero"]), true)).toBe("deny");
    expect(decidePermission(standalone, context(), true)).toBe("deny");
    expect(decidePermission(standalone, context({}, ["dmw", "zotero"]), true)).toBe("allow");
    expect(decidePermission(call("execute", [], { title: "MCP tool call approval" }), context(), true)).toBe("deny");
    // Without the adapter's mark, an execute titled like an MCP call stays a shell command.
    expect(decidePermission(correlated, context())).toBe("deny");
  });

  it("answers with the agent's own once options, never an always option", () => {
    expect(answerFor("allow", options)).toEqual({ outcome: "selected", optionId: "once" });
    expect(answerFor("deny", options)).toEqual({ outcome: "selected", optionId: "no" });
  });

  it("finds no answer when the agent offers only always options", () => {
    const alwaysOnly = options.filter((option) => option.kind.endsWith("always"));
    expect(answerFor("allow", alwaysOnly)).toBeNull();
    expect(answerFor("deny", alwaysOnly)).toBeNull();
  });

  it("reports locations workspace-relative, and outside ones without their path", () => {
    const boundary = new WorkspaceBoundary(workspaceRoot);
    expect(boundary.reportableLocation(inside)).toBe("notes/a.txt");
    expect(boundary.reportableLocation(outside)).toBe("<outside workspace>");
  });
});
