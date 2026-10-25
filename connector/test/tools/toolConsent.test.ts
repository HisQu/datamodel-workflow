import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import type { ToolAutoApprovalConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { applyPageAction, approvalPageView } from "../../src/approvalPage/pageView.js";
import { describeRequest } from "../../src/cli/commands/toolsCommand.js";
import type { ToolLibrary, ToolTurnStart } from "../../src/protocol/messages.js";
import { autoApprovalOf, autoApprovalWarning, describeRule, waitsForSignedReviews } from "../../src/tools/consent/autoApproval.js";
import { ToolConsentStore, type ToolConsentRequest } from "../../src/tools/consent/consentStore.js";
import { libraryOfferOf } from "../../src/tools/consent/libraryOffer.js";
import { consentDecision, consentRequestOf, toolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { gitBlobIdOf } from "../../src/tools/gitBlobId.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { consentSettings, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const project = "0192f0d0-4444-7000-8000-000000000004";
const otherProject = "0192f0d0-4444-7000-8000-000000000099";
const library = "0192f0d0-5555-7000-8000-000000000005";
const libraryVersion = `0192f0d0-5656-7000-8000-000000000056@${"cd".repeat(20)}`;
const ask = consentSettings();
const trusted = consentSettings({ mode: "trusted_projects", trusted_projects: [project] });
const never = consentSettings({ mode: "never" });
const pythonTool = fs.readFileSync(fileURLToPath(new URL("../fakes/fakePythonTool.py", import.meta.url)), "utf8");
const at = new Date("2026-10-21T09:00:00Z");

/** A turn of the fake Node tool, sent as part of a library version that also holds the fake Python tool. */
function libraryTurn(reviewers: readonly string[] = ["Fictional curator", "Fictional reviewer"]): ToolTurnStart {
  const start = toolTurnStartMessage().payload;
  const provenance = { author: "Fictional author", reviewers: [...reviewers] };
  const pythonBlob = gitBlobIdOf(pythonTool, 40);
  return {
    ...start,
    provenance,
    library: {
      project_id: library,
      name: "Fictional library",
      version: libraryVersion,
      tools: [
        { tool: start.tool.tool, provenance },
        {
          tool: { ref: `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb2@${pythonBlob}`, blob_id: pythonBlob, name: "fake_python_tool", file_name: "fake_python_tool.py", text: pythonTool },
          provenance,
        },
      ],
    },
  };
}

function libraryOf(turn: ToolTurnStart): ToolLibrary {
  if (turn.library == null) throw new Error("The turn names no library.");
  return turn.library;
}

function libraryRequest(turn: ToolTurnStart): ToolConsentRequest {
  return consentRequestOf(turn, libraryOfferOf(turn, at), at);
}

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

  it("shows the tool, its version, author, reviewers, runtime, dependencies, limits, model use and reads", () => {
    const start = toolTurnStartMessage({ workspaceFile: "taxonomy/terms.csv" }).payload;
    const python = {
      ...start,
      tool: { ...start.tool, runtime: "python" as const, tool: { ...start.tool.tool, text: pythonTool.replace("dependencies = []", 'dependencies = ["numpy==2.5.4"]') } },
      provenance: { author: "Fictional author", reviewers: ["Fictional author"] },
    };
    const request = consentRequestOf(python, null, at);
    expect(request).toMatchObject({
      tool_ref: start.tool.tool.ref,
      tool_name: "fake_tool",
      runtime: "python",
      dependencies: ["numpy==2.5.4"],
      author: "Fictional author",
      reviewers: ["Fictional author"],
      provenance_known: true,
      project_id: project,
      model_use: "none",
      limits: { timeout_seconds: 30, memory_megabytes: 64, output_megabytes: 1 },
      input_kinds: ["text_units", "workspace_file"],
      workspace_files: ["taxonomy/terms.csv"],
      library: null,
    });
    const shown = describeRequest(request).join("\n");
    expect(shown).toMatch(/Vouched +Written by Fictional author, reviewed only by its author\./);
    expect(shown).toMatch(/Dependencies +numpy==2\.5\.4/);
    expect(shown).toMatch(/Limits +30 s, 64 MB memory, 1 MB output/);
    expect(shown).toMatch(/Reads +its inputs \(text_units, workspace_file\) and the workspace file taxonomy\/terms\.csv/);
    const node = describeRequest(consentRequestOf(start, null, at));
    expect(node.join("\n")).toMatch(/Vouched +The server did not say who wrote or reviewed it\.[\s\S]*Dependencies +none \(Node's built-in modules only\)/);
    // M3-9-C16: absent review records do not prove that nobody reviewed an imported seed.
    const imported = describeRequest(consentRequestOf({ ...start, provenance: { author: null, reviewers: [] } }, null, at));
    expect(imported.join("\n")).toContain("This project records no review for this version (it may have been imported with a seed).");
    expect(imported.join("\n")).not.toContain("nobody reviewed it");
  });

  it("keeps one open request per version until it is answered, and forgets an answer on request", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-store"));
    const start = toolTurnStartMessage().payload;
    store.recordRequest(consentRequestOf(start, null, new Date("2026-10-20T09:00:00Z")));
    store.recordRequest(consentRequestOf(start, null, new Date("2026-10-20T09:05:00Z")));
    expect(store.openRequests().map((request) => request.requested_at)).toEqual(["2026-10-20T09:05:00.000Z"]);
    store.answer(start.tool.tool.ref, "fake_tool", "approved", new Date(), "terminal");
    expect(store.openRequests()).toEqual([]);
    expect(store.answerFor(start.tool.tool.ref)).toBe("approved");
    expect(store.forget(start.tool.tool.ref)).toBe(true);
    expect(store.answerFor(start.tool.tool.ref)).toBeNull();
    expect(store.forget(start.tool.tool.ref)).toBe(false);
  });
});

describe("approving a reviewed library version in one go (connector.md TA-2)", () => {
  it("reads each library tool's details from its own file", () => {
    const offer = libraryOfferOf(libraryTurn(), at);
    expect(offer).toMatchObject({ project_id: library, name: "Fictional library", version: libraryVersion });
    expect(offer?.tools.map((tool) => [tool.tool_name, tool.runtime, tool.requires_python, tool.model_use])).toEqual([
      ["fake_tool", "node", null, "none"],
      ["fake_python_tool", "python", ">=3.12", "none"],
    ]);
    expect(offer?.tools[1]?.reviewers).toEqual(["Fictional curator", "Fictional reviewer"]);
  });

  it("offers nothing when a file does not match its blob ID or the turn's tool is not among them", () => {
    const turn = libraryTurn();
    const offered = libraryOf(turn);
    const tampered = offered.tools.map((entry, index) => (index === 1 ? { ...entry, tool: { ...entry.tool, text: `${entry.tool.text}\n# changed` } } : entry));
    expect(libraryOfferOf({ ...turn, library: { ...offered, tools: tampered } }, at)).toBeNull();
    expect(libraryOfferOf({ ...turn, library: { ...offered, tools: offered.tools.slice(1) } }, at)).toBeNull();
  });

  it("records one answer per version, keeps a declined version declined, and lets the waiting tool run", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-library"));
    const requests: ToolConsentRequest[] = [];
    const gate = toolConsentGate(ask, store, { onRequest: (request) => requests.push(request) }, () => at);
    const turn = libraryTurn();
    expect(gate.check(turn)).toBe("ask");
    expect(requests[0]?.library).toEqual({ project_id: library, name: "Fictional library", version: libraryVersion });
    const pythonRef = libraryOf(turn).tools[1]?.tool.ref ?? "";
    store.answer(pythonRef, "fake_python_tool", "denied", at, "page");

    const view = approvalPageView(store, ask);
    expect(view.libraries[0]).toMatchObject({ version: libraryVersion, unanswered: 1 });
    expect(applyPageAction(store, { kind: "approve_library", version: libraryVersion }, at)).toBe(true);
    expect(store.answers()).toEqual([
      expect.objectContaining({ tool_ref: pythonRef, answer: "denied", via: "page" }),
      expect.objectContaining({ tool_ref: turn.tool.tool.ref, answer: "approved", via: "library", note: `Fictional library ${libraryVersion}` }),
    ]);
    expect(store.openLibraryOffers()).toEqual([]);
    expect(gate.check(turn)).toBe("run");
    expect(applyPageAction(store, { kind: "approve_library", version: "unknown@version" }, at)).toBe(false);
  });
});

describe("automatic approval by the owner's rule (connector.md TA-3)", () => {
  const rule = { libraries: [library], minimum_reviewers: 2, runtimes: ["node" as const, "python" as const], model_use: ["none" as const] };
  /** Signed reviews are not built (H-1 fix 4): the rule's matching is tested with evidence injected. */
  const verifiable = (): boolean => true;
  const matches = (candidate: ToolAutoApprovalConfiguration, request: ToolConsentRequest) => autoApprovalOf(candidate, request, verifiable);

  it("is off by default, and approves only what meets every condition", () => {
    expect(autoApprovalOf(ask.auto_approve, libraryRequest(libraryTurn()))).toEqual({ kind: "ask", reason: "automatic approval is off" });
    expect(matches(rule, libraryRequest(libraryTurn()))).toMatchObject({ kind: "approve" });
    expect(matches(rule, consentRequestOf(libraryTurn(), null, at))).toMatchObject({ kind: "ask", reason: "it does not come from a library version" });
    expect(matches({ ...rule, libraries: [otherProject] }, libraryRequest(libraryTurn()))).toMatchObject({ kind: "ask" });
    expect(matches(rule, libraryRequest(libraryTurn(["Fictional author", "Fictional curator"])))).toMatchObject({
      kind: "ask",
      reason: "1 reviewer(s) besides the author; the rule needs 2",
    });
    expect(matches({ ...rule, runtimes: ["python"] }, libraryRequest(libraryTurn()))).toMatchObject({ kind: "ask", reason: "the runtime node is not in the rule" });
    const embedding = { ...libraryRequest(libraryTurn()), model_use: "local_embedding" as const };
    expect(matches(rule, embedding)).toMatchObject({ kind: "ask" });
    expect(matches({ ...rule, model_use: ["none", "local_embedding"] }, embedding)).toMatchObject({ kind: "approve" });
    // What one run reads is the profile's decision at every run, not the rule's: the answer is kept per version.
    expect(matches(rule, { ...libraryRequest(libraryTurn()), workspace_files: ["taxonomy/terms.csv"] })).toMatchObject({ kind: "approve" });
    expect(matches(rule, { ...libraryRequest(libraryTurn()), provenance_known: false })).toMatchObject({ kind: "ask" });
  });

  it("records each automatic approval, and a revoked one is never approved automatically again", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-rule"));
    const settings = consentSettings({ auto_approve: rule });
    const approved: string[] = [];
    const gate = toolConsentGate(settings, store, { onRequest: () => undefined, onAutoApproval: (request) => approved.push(request.tool_ref) }, () => at, verifiable);
    const turn = libraryTurn();
    expect(gate.check(turn)).toBe("run");
    expect(approved).toEqual([turn.tool.tool.ref]);
    expect(store.answers()).toEqual([expect.objectContaining({ answer: "approved", via: "policy" })]);
    expect(store.answers()[0]?.note).toContain("library Fictional library");
    expect(store.openRequests()).toEqual([]);

    expect(applyPageAction(store, { kind: "answer", tool_ref: turn.tool.tool.ref, answer: "denied" }, at)).toBe(true);
    expect(gate.check(turn)).toBe("denied");
    expect(approved).toHaveLength(1);
    expect(applyPageAction(store, { kind: "forget", tool_ref: turn.tool.tool.ref }, at)).toBe(true);
    expect(gate.check(turn)).toBe("run");
  });

  it("approves nothing automatically while reviews cannot be verified, and says so", () => {
    const request = libraryRequest(libraryTurn());
    expect(matches(rule, request)).toMatchObject({ kind: "approve" });
    expect(autoApprovalOf(rule, request)).toEqual({ kind: "ask", reason: waitsForSignedReviews });

    const store = new ToolConsentStore(temporaryDirectory("consent-rule-unsigned"));
    const asked: string[] = [];
    const approved: string[] = [];
    const gate = toolConsentGate(
      consentSettings({ auto_approve: rule }),
      store,
      { onRequest: (waiting) => asked.push(waiting.tool_ref), onAutoApproval: (waiting) => approved.push(waiting.tool_ref) },
      () => at,
    );
    const turn = libraryTurn();
    expect(gate.check(turn)).toBe("ask");
    expect(approved).toEqual([]);
    expect(asked).toEqual([turn.tool.tool.ref]);
    expect(store.answers()).toEqual([]);
    expect(store.openRequests()).toHaveLength(1);

    expect(autoApprovalWarning(rule)).toContain(waitsForSignedReviews);
    expect(autoApprovalWarning(ask.auto_approve)).toBeNull();
    expect(autoApprovalWarning(rule, verifiable)).toBeNull();
    expect(describeRule(rule)).toContain(waitsForSignedReviews);
    expect(approvalPageView(store, consentSettings({ auto_approve: rule })).rule.summary).toContain(waitsForSignedReviews);
    expect(describeRule(rule, verifiable)).not.toContain(waitsForSignedReviews);
  });

  it("never lets the page answer a version this PC was not asked about", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-unknown"));
    expect(applyPageAction(store, { kind: "answer", tool_ref: libraryTurn().tool.tool.ref, answer: "approved" }, at)).toBe(false);
    expect(store.answers()).toEqual([]);
  });
});
