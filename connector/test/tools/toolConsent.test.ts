import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { describeRequest } from "../../src/cli/commands/toolsCommand.js";
import type { ToolConsentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { consentDecision, consentRequestOf, ToolConsentStore } from "../../src/tools/consent/toolConsent.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const project = "0192f0d0-4444-7000-8000-000000000004";
const otherProject = "0192f0d0-4444-7000-8000-000000000099";
const ask: ToolConsentConfiguration = { mode: "ask", trusted_projects: [] };
const trusted: ToolConsentConfiguration = { mode: "trusted_projects", trusted_projects: [project] };
const never: ToolConsentConfiguration = { mode: "never", trusted_projects: [] };
const pythonTool = fs.readFileSync(fileURLToPath(new URL("../fakes/fakePythonTool.py", import.meta.url)), "utf8");

describe("the PC owner's consent to a tool version (security review H-1)", () => {
  it("asks by default, runs what the owner approved, and never runs what they declined", () => {
    expect(consentDecision(ask, project, null)).toBe("ask");
    expect(consentDecision(ask, project, "approved")).toBe("run");
    expect(consentDecision(ask, project, "denied")).toBe("denied");
    expect(consentDecision(trusted, project, null)).toBe("run");
    expect(consentDecision(trusted, otherProject, null)).toBe("ask");
    expect(consentDecision(never, otherProject, null)).toBe("run");
    expect(consentDecision(never, project, "denied")).toBe("denied");
  });

  it("shows the tool, its version, author, reviewers, runtime and pinned dependencies", () => {
    const start = toolTurnStartMessage().payload;
    const python = {
      ...start,
      tool: { ...start.tool, runtime: "python" as const, tool: { ...start.tool.tool, text: pythonTool.replace("dependencies = []", 'dependencies = ["numpy==2.5.4"]') } },
      provenance: { author: "Fictional author", reviewers: ["Fictional author"] },
    };
    const request = consentRequestOf(python, new Date("2026-10-20T09:00:00Z"));
    expect(request).toMatchObject({
      tool_ref: start.tool.tool.ref,
      tool_name: "fake_tool",
      runtime: "python",
      dependencies: ["numpy==2.5.4"],
      author: "Fictional author",
      reviewers: ["Fictional author"],
      provenance_known: true,
      project_id: project,
    });
    const shown = describeRequest(request).join("\n");
    expect(shown).toMatch(/Reviewed by +Fictional author {2}\(its author only\)/);
    expect(shown).toMatch(/Dependencies +numpy==2\.5\.4/);
    const node = describeRequest(consentRequestOf(start, new Date()));
    expect(node.join("\n")).toMatch(/Author +not sent by the server[\s\S]*Dependencies +none \(Node's built-in modules only\)/);
  });

  it("keeps one open request per version until it is answered, and forgets an answer on request", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-store"));
    const start = toolTurnStartMessage().payload;
    store.recordRequest(consentRequestOf(start, new Date("2026-10-20T09:00:00Z")));
    store.recordRequest(consentRequestOf(start, new Date("2026-10-20T09:05:00Z")));
    expect(store.openRequests().map((request) => request.requested_at)).toEqual(["2026-10-20T09:05:00.000Z"]);
    store.answer(start.tool.tool.ref, "fake_tool", "approved", new Date());
    expect(store.openRequests()).toEqual([]);
    expect(store.answerFor(start.tool.tool.ref)).toBe("approved");
    expect(store.forget(start.tool.tool.ref)).toBe(true);
    expect(store.answerFor(start.tool.tool.ref)).toBeNull();
    expect(store.forget(start.tool.tool.ref)).toBe(false);
  });
});
