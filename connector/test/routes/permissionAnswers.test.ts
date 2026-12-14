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
let boxRoot: string;
beforeEach(() => {
  workspaceRoot = temporaryDirectory("workspace");
  inside = path.join(workspaceRoot, "notes", "a.txt");
  outside = path.resolve(workspaceRoot, "..", "elsewhere.txt");
  boxRoot = temporaryDirectory("run-box");
});

const options: PermissionOption[] = [
  { optionId: "always", name: "Always allow", kind: "allow_always" },
  { optionId: "once", name: "Allow", kind: "allow_once" },
  { optionId: "no", name: "Reject", kind: "reject_once" },
  { optionId: "never", name: "Never", kind: "reject_always" },
];

function context(overrides: Partial<PermissionContext["profile"]> = {}, allowedMcpServers = ["dmw"], commandsSandboxed = false): PermissionContext {
  return {
    profile: { ...defaultPermissionProfile, workspace: "notes", ...overrides },
    box: { folder: new WorkspaceBoundary(boxRoot), readOnly: [new WorkspaceBoundary(path.join(boxRoot, "inputs")), new WorkspaceBoundary(path.join(boxRoot, ".claude", "skills"))] },
    workspace: new WorkspaceBoundary(workspaceRoot),
    allowedMcpServers: new Set(allowedMcpServers),
    commandsSandboxed,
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

  // Spec: threads.md T-3c. The Run's box is read and edited under every profile, the box-only default
  // included, but never its inputs or skills; the profile's workspace still follows its settings.
  it("lets every profile read, search and edit in the Run's box, but not change its inputs or skills", () => {
    const boxOnly = context({ workspace: "", read: "deny", write: "deny" });
    const work = path.join(boxRoot, "work", "notes.md");
    const draft = path.join(boxRoot, "output", "step-extract", "instance-data.jsonl");
    for (const kind of ["read", "search", "edit", "delete", "move"] as const) expect(decidePermission(call(kind, [work, draft]), boxOnly)).toBe("allow");
    for (const kind of ["read", "search"] as const) {
      expect(decidePermission(call(kind, [path.join(boxRoot, "inputs", "step-prompt.md")]), boxOnly)).toBe("allow");
      expect(decidePermission(call(kind, [path.join(boxRoot, ".claude", "skills", "profile", "SKILL.md")]), boxOnly)).toBe("allow");
    }
    expect(decidePermission(call("edit", [path.join(boxRoot, "inputs", "step-prompt.md")]), boxOnly)).toBe("deny");
    expect(decidePermission(call("edit", [path.join(boxRoot, ".claude", "skills", "profile", "SKILL.md")]), boxOnly)).toBe("deny");
    expect(decidePermission(call("edit", [path.join(boxRoot, ".agents", "skills", "x", "SKILL.md")]), boxOnly)).toBe("deny");
    expect(decidePermission(call("read", [inside]), boxOnly)).toBe("deny");
    expect(decidePermission(call("edit", [work, inside]), boxOnly)).toBe("deny");
  });

  it("runs programs when sandboxed only where the harness confines them to the box", () => {
    expect(decidePermission(call("execute"), context({ execute: "sandboxed" }, ["dmw"], true))).toBe("allow");
    expect(decidePermission(call("execute"), context({ execute: "sandboxed" }, ["dmw"], false))).toBe("deny");
    expect(decidePermission(call("execute"), context({ execute: "deny" }, ["dmw"], true))).toBe("deny");
  });

  it("follows the execute and fetch settings, always allows thinking", () => {
    expect(decidePermission(call("execute"), context({ execute: "allow" }))).toBe("allow");
    expect(decidePermission(call("execute"), context({ execute: "deny" }))).toBe("deny");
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

  it("answers codex-acp 2.14's MCP approvals, whose calls are titled `<server>: <tool>`", () => {
    // The approval carries only the call's ID; the title comes from the call seen before it.
    const correlated = call("execute", [], { title: "dmw: submit_annotations" });
    expect(decidePermission(correlated, context(), true)).toBe("allow");
    expect(decidePermission(correlated, context({}, ["zotero"]), true)).toBe("deny");
    expect(decidePermission(call("execute", [], { title: "zotero: lookup" }), context(), true)).toBe("deny");
    expect(mcpServerOfToolCall(call("other", [], { title: "Read file: notes.md" }))).toBeNull();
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
