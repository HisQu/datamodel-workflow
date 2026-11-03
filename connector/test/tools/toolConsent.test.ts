import fs from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { applyPageAction, approvalPageView } from "../../src/approvalPage/pageView.js";
import { describeRequest } from "../../src/cli/commands/toolsCommand.js";
import type { ToolLibrary, ToolRunStart } from "../../src/protocol/messages.js";
import { ToolConsentStore, type ToolConsentRequest } from "../../src/tools/consent/consentStore.js";
import { libraryOfferOf } from "../../src/tools/consent/libraryOffer.js";
import { consentDecision, consentRequestOf, toolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { gitBlobIdOf } from "../../src/tools/gitBlobId.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const project = "0192f0d0-4444-7000-8000-000000000004";
const library = "0192f0d0-5555-7000-8000-000000000005";
const libraryVersion = `0192f0d0-5656-7000-8000-000000000056@${"cd".repeat(20)}`;
const pythonTool = fs.readFileSync(fileURLToPath(new URL("../fakes/fakePythonTool.py", import.meta.url)), "utf8");
const at = new Date("2026-10-21T09:00:00Z");

/** A turn of the fake Node tool, sent as part of a library version that also holds the fake Python tool. */
function libraryTurn(reviewers: readonly string[] = ["Fictional curator", "Fictional reviewer"]): ToolRunStart {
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
        { tool: start.run.tool, provenance },
        {
          tool: { ref: `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb2@${pythonBlob}`, blob_id: pythonBlob, name: "fake_python_tool", file_name: "fake_python_tool.py", text: pythonTool },
          provenance,
        },
      ],
    },
  };
}

function libraryOf(turn: ToolRunStart): ToolLibrary {
  if (turn.library == null) throw new Error("The turn names no library.");
  return turn.library;
}

describe("the PC owner's consent to a tool version (security review H-1, connector.md TA-3)", () => {
  it("asks where the level asks, runs where it never asks, and an owner's answer wins at every level", () => {
    // The tool version's answer, with the SDK the run brings approved already (its own answer: consentTargets.test.ts).
    expect(consentDecision("asks", null, "approved")).toBe("ask");
    expect(consentDecision("never_asks", null, "approved")).toBe("run");
    expect(consentDecision("asks", "approved", "approved")).toBe("run");
    expect(consentDecision("asks", "denied", "approved")).toBe("denied");
    expect(consentDecision("never_asks", "denied", "approved")).toBe("denied");
  });

  it("records no request for a run whose level never asks", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-never-asks"));
    const asked: string[] = [];
    const gate = toolConsentGate(store, { onRequest: (request) => asked.push(request.tool_ref) }, "accepted", () => at);
    const turn = toolTurnStartMessage().payload;
    expect(gate.check(turn, "never_asks")).toEqual({ decision: "run" });
    expect(asked).toEqual([]);
    expect(store.openRequests()).toEqual([]);
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask" });
    expect(asked).toEqual([turn.run.tool.ref]);
  });

  it("asks the owner once per version while the server sends the waiting turn again (TR-B1-01)", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-asked-once"));
    const asked: string[] = [];
    const gate = toolConsentGate(store, { onRequest: (request) => asked.push(request.tool_ref) }, "accepted", () => at);
    const turn = toolTurnStartMessage().payload;
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask" });
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask" });
    expect(asked).toEqual([turn.run.tool.ref]);
    expect(store.openRequests()).toHaveLength(1);
  });

  it("never lets the page answer a version this PC was not asked about", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-unknown"));
    expect(applyPageAction(store, { kind: "answer", tool_ref: libraryTurn().run.tool.ref, answer: "approved" }, at)).toBe("not_offered");
    expect(store.answers()).toEqual([]);
  });

  it("shows the tool, its version, author, reviewers, runtime, dependencies, limits, model use and reads, what it reads as the reviewed file declares it", () => {
    const start = toolTurnStartMessage({ workspaceFile: "taxonomy/terms.csv" }).payload;
    const declaring = pythonTool
      .replace("dependencies = []", 'dependencies = ["numpy==2.5.4"]')
      .replace('# model_use = "none"\n', '# model_use = "none"\n#\n# [inputs.units]\n# accepts = ["text_units"]\n#\n# [inputs.report]\n# accepts = ["workspace_file"]\n');
    const python = {
      ...start,
      run: { ...start.run, runtime: "python" as const, tool: { ...start.run.tool, text: declaring } },
      provenance: { author: "Fictional author", reviewers: ["Fictional author"] },
    };
    const request = consentRequestOf(python, null, at);
    expect(request).toMatchObject({
      tool_ref: start.run.tool.ref,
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
    // A request about the tool version alone, as when this PC's owner approved its SDK earlier.
    const target = { tool_ref: start.run.tool.ref };
    store.recordRequest(consentRequestOf(start, null, new Date("2026-10-20T09:00:00Z"), target));
    store.recordRequest(consentRequestOf(start, null, new Date("2026-10-20T09:05:00Z"), target));
    expect(store.openRequests().map((request) => request.requested_at)).toEqual(["2026-10-20T09:05:00.000Z"]);
    store.answer(start.run.tool.ref, "fake_tool", "approved", new Date(), "terminal");
    expect(store.openRequests()).toEqual([]);
    expect(store.answerFor(start.run.tool.ref)).toBe("approved");
    expect(store.forget(start.run.tool.ref)).toBe(true);
    expect(store.answerFor(start.run.tool.ref)).toBeNull();
    expect(store.forget(start.run.tool.ref)).toBe(false);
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

  it("records one answer per version, keeps a declined version declined, and lets the waiting tool run once its SDK is approved too", () => {
    const store = new ToolConsentStore(temporaryDirectory("consent-library"));
    const requests: ToolConsentRequest[] = [];
    const gate = toolConsentGate(store, { onRequest: (request) => requests.push(request) }, "accepted", () => at);
    const turn = libraryTurn();
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask" });
    expect(requests[0]?.library).toEqual({ project_id: library, name: "Fictional library", version: libraryVersion });
    const pythonRef = libraryOf(turn).tools[1]?.tool.ref ?? "";
    store.answer(pythonRef, "fake_python_tool", "denied", at, "page");

    const view = approvalPageView(store, "https://dmw.example.invalid");
    expect(view.libraries[0]).toMatchObject({ version: libraryVersion, unanswered: 1 });
    // The single request leads back to the Thread and the step that asked, and says what the tool does (TR-B1b-03).
    expect(view.waiting[0]).toMatchObject({
      back_url: `https://dmw.example.invalid/threads/${encodeURIComponent(turn.thread_id)}${turn.step_key === "ad_hoc" ? "" : `?step=${encodeURIComponent(turn.step_key)}`}`,
    });
    expect(view.waiting[0]).toHaveProperty("description");
    expect(applyPageAction(store, { kind: "approve_library", version: libraryVersion }, at)).toBe("applied");
    expect(store.answers()).toEqual([
      expect.objectContaining({ tool_ref: pythonRef, answer: "denied", via: "page" }),
      expect.objectContaining({ tool_ref: turn.run.tool.ref, answer: "approved", via: "library", note: `Fictional library ${libraryVersion}` }),
    ]);
    expect(store.openLibraryOffers()).toEqual([]);
    // A library version holds tool versions; the SDK the run brings is asked about on its own (design T-1 (a)).
    const sdk = sdkDigestOf(turn.run.sdk.files);
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask", pending: { tool: { sdk: { digest: sdk } } } });
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: turn.run.tool.ref, sdk_digest: sdk }, answer: "approved" }, at)).toBe("applied");
    expect(gate.check(turn, "asks")).toEqual({ decision: "run" });
    expect(applyPageAction(store, { kind: "approve_library", version: "unknown@version" }, at)).toBe("not_offered");
  });
});
