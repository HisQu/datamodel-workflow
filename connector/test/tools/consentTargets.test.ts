import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { applyPageAction, pageActionOf } from "../../src/approvalPage/pageView.js";
import type { PendingToolApproval, ToolApprovalAnswer, ToolRunStart } from "../../src/protocol/messages.js";
import { ToolConsentStore, type ConsentTarget } from "../../src/tools/consent/consentStore.js";
import { consentDecision, toolConsentGate, type ToolConsentCheck } from "../../src/tools/consent/toolConsent.js";
import { answerFromWebApp, type WebAppAnswerContext } from "../../src/tools/consent/webAppAnswers.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";
import { serverSdk, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

/**
 * The PC owner approves each tool SDK version once, as a tool version (the tool-agnostic
 * connector's design, T-1 (a), accepted by Johannes on 3 Nov). A request asks about a fixed
 * target, the keys unanswered when it was made; the first answer to a key wins; a decline
 * closes every request that holds the declined key (design §6, I-3, A-15, A-18).
 */

const owner = "0192f0d0-7777-7000-8000-000000000007";
const askedAt = new Date("2026-11-03T13:00:00.000Z");

/** A turn of the same tool version, with the server's SDK as another release would send it. */
function turnWithSdk(release: string): ToolRunStart {
  const sdkFiles = serverSdk(".mjs").files.map((file) => ({ name: file.name, text: `${file.text}\n// ${release}\n` }));
  return toolTurnStartMessage({ sdkFiles }).payload;
}

function sdkOf(turn: ToolRunStart): string {
  return sdkDigestOf(turn.run.sdk.files);
}

function pendingOf(check: ToolConsentCheck): PendingToolApproval {
  if (check.decision !== "ask") throw new Error(`The run does not wait: ${check.decision}.`);
  return check.pending;
}

/** A store and gate on this PC, and two turns of one tool version that bring different SDKs. */
function twoReleases() {
  const directory = temporaryDirectory("consent-targets");
  const store = new ToolConsentStore(directory);
  const gate = toolConsentGate(store, { onRequest: () => undefined }, "accepted", () => askedAt);
  const first = turnWithSdk("release one");
  const second = turnWithSdk("release two");
  return { directory, store, gate, first, second };
}

function relayed(turn: ToolRunStart, pending: PendingToolApproval, answer: "approved" | "denied"): ToolApprovalAnswer {
  return { request_id: pending.request_id, turn_id: turn.turn_id, tool_ref: pending.tool.tool_ref, input_digest: pending.input_digest, answer, answered_by: owner };
}

const webApp: WebAppAnswerContext = { webAppAnswers: "accepted", pairedUserId: owner, now: new Date(askedAt.getTime() + 1000) };

describe("consent to the tool SDK the server sends (design T-1 (a))", () => {
  it("runs only with both keys approved; a declined key refuses at every level; a level that never asks runs what is unanswered", () => {
    expect(consentDecision("asks", "approved", null)).toBe("ask");
    expect(consentDecision("asks", null, "approved")).toBe("ask");
    expect(consentDecision("asks", "approved", "approved")).toBe("run");
    expect(consentDecision("never_asks", "approved", "denied")).toBe("denied");
    expect(consentDecision("never_asks", "denied", "approved")).toBe("denied");
    expect(consentDecision("never_asks", null, null)).toBe("run");
  });

  it("asks about the tool version and its SDK in one request, and shows the SDK's version, digest and files", () => {
    const { store, gate, first } = twoReleases();
    const pending = pendingOf(gate.check(first, "asks"));
    expect(pending.tool.sdk).toEqual({ version: first.run.sdk.version, digest: sdkOf(first), files: first.run.sdk.files.map((file) => file.name) });
    expect(store.openRequests().map((request) => request.target)).toEqual([{ tool_ref: first.run.tool.ref, sdk_digest: sdkOf(first) }]);
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: first.run.tool.ref, sdk_digest: sdkOf(first) }, answer: "approved" }, askedAt)).toBe("applied");
    expect(store.answerFor(first.run.tool.ref)).toBe("approved");
    expect(store.sdkAnswerFor(sdkOf(first))).toBe("approved");
    expect(gate.check({ ...first, attempt: 2 }, "asks")).toEqual({ decision: "run" });
  });

  it("still asks for an approved tool version when it brings a new SDK, about that SDK alone (A-15)", () => {
    const { store, gate, first, second } = twoReleases();
    pendingOf(gate.check(first, "asks"));
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: first.run.tool.ref, sdk_digest: sdkOf(first) }, answer: "approved" }, askedAt)).toBe("applied");
    const pending = pendingOf(gate.check(second, "asks"));
    expect(pending.tool.sdk?.digest).toBe(sdkOf(second));
    expect(store.openRequests().map((request) => request.target)).toEqual([{ sdk_digest: sdkOf(second) }]);
    expect(answerFromWebApp(store, relayed(second, pending, "approved"), webApp)).toBe("recorded");
    expect(store.sdkAnswerFor(sdkOf(second))).toBe("approved");
    expect(gate.check({ ...second, attempt: 2 }, "asks")).toEqual({ decision: "run" });
  });

  it("keeps one request per target: an answer for one SDK approves only that SDK, and the other request keeps waiting (A-15)", () => {
    const { store, gate, first, second } = twoReleases();
    const firstPending = pendingOf(gate.check(first, "asks"));
    const secondPending = pendingOf(gate.check(second, "asks"));
    expect(secondPending.request_id).not.toBe(firstPending.request_id);
    expect(answerFromWebApp(store, relayed(first, firstPending, "approved"), webApp)).toBe("recorded");
    expect(store.sdkAnswerFor(sdkOf(first))).toBe("approved");
    expect(store.sdkAnswerFor(sdkOf(second))).toBeNull();
    expect(gate.check({ ...first, attempt: 2 }, "asks")).toEqual({ decision: "run" });
    // The second request still waits, with its ID, on the SDK it brings.
    expect(pendingOf(gate.check({ ...second, attempt: 2 }, "asks")).request_id).toBe(secondPending.request_id);
    // A relayed answer that names the second request with the first turn finds nothing.
    expect(answerFromWebApp(store, { ...relayed(first, firstPending, "approved"), request_id: secondPending.request_id }, webApp)).toBe("not_pending");
    expect(store.sdkAnswerFor(sdkOf(second))).toBeNull();
  });

  it("keeps a decline: declining the tool in one request closes the other, on the page and in the web app (A-18)", () => {
    for (const answerVia of ["page", "web_app"] as const) {
      const { store, gate, first, second } = twoReleases();
      const firstPending = pendingOf(gate.check(first, "asks"));
      const secondPending = pendingOf(gate.check(second, "asks"));
      const answer = (turn: ToolRunStart, pending: PendingToolApproval, choice: "approved" | "denied"): boolean =>
        answerVia === "page"
          ? applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: turn.run.tool.ref, sdk_digest: sdkOf(turn) }, answer: choice }, askedAt) === "applied"
          : answerFromWebApp(store, relayed(turn, pending, choice), webApp) === "recorded";
      expect(answer(first, firstPending, "denied")).toBe(true);
      expect(store.openRequests()).toEqual([]);
      expect(answer(second, secondPending, "approved")).toBe(false);
      expect(store.answers().map((record) => [record.tool_ref, record.answer])).toEqual([[first.run.tool.ref, "denied"]]);
      expect(store.sdkAnswers()).toEqual([]);
      expect(gate.check({ ...second, attempt: 2 }, "asks")).toEqual({ decision: "denied" });
    }
  });

  it("changes no answered key when the other order comes: approving one request, then declining the other, declines only its SDK (A-18)", () => {
    const { store, gate, first, second } = twoReleases();
    pendingOf(gate.check(first, "asks"));
    pendingOf(gate.check(second, "asks"));
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: second.run.tool.ref, sdk_digest: sdkOf(second) }, answer: "approved" }, askedAt)).toBe("applied");
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: first.run.tool.ref, sdk_digest: sdkOf(first) }, answer: "denied" }, askedAt)).toBe("applied");
    expect(store.answerFor(first.run.tool.ref)).toBe("approved");
    expect(store.sdkAnswerFor(sdkOf(second))).toBe("approved");
    expect(store.sdkAnswerFor(sdkOf(first))).toBe("denied");
    expect(gate.check({ ...first, attempt: 2 }, "asks")).toEqual({ decision: "denied" });
    expect(gate.check({ ...second, attempt: 2 }, "asks")).toEqual({ decision: "run" });
  });

  it("decides overlapping requests under the store's lock: a decline written by another process first keeps the web app's approval out (A-18)", async () => {
    const { directory, store, gate, first, second } = twoReleases();
    pendingOf(gate.check(first, "asks"));
    const secondPending = pendingOf(gate.check(second, "asks"));
    // The `tools` command in another terminal declines the tool version while holding the lock.
    const declined = { format: "dmw-tool-consent/1", answers: [{ tool_ref: first.run.tool.ref, tool_name: "fake_tool", answer: "denied", answered_at: askedAt.toISOString(), via: "terminal" }] };
    const terminal = await holdLock(path.join(directory, "tool-consent-lock.sqlite"), {
      afterMilliseconds: 300,
      script: `fs.writeFileSync(${JSON.stringify(path.join(directory, "tool-consent.json"))}, ${JSON.stringify(JSON.stringify(declined))})`,
    });
    expect(answerFromWebApp(store, relayed(second, secondPending, "approved"), webApp)).toBe("not_pending");
    await terminal.ended;
    expect(store.answerFor(second.run.tool.ref)).toBe("denied");
    expect(store.sdkAnswers()).toEqual([]);
  });

  it("asks about an SDK again once the owner forgets its answer, with a new request the old answer cannot reach", () => {
    const { store, gate, first } = twoReleases();
    const pending = pendingOf(gate.check(first, "asks"));
    expect(answerFromWebApp(store, relayed(first, pending, "approved"), webApp)).toBe("recorded");
    expect(store.forgetSdk(`sha256-jcs:${"00".repeat(32)}`)).toBe(false);
    expect(store.forgetSdk(sdkOf(first))).toBe(true);
    const asked = pendingOf(gate.check({ ...first, attempt: 2 }, "asks"));
    expect(asked.request_id).not.toBe(pending.request_id);
    expect(store.openRequests().map((request) => request.target)).toEqual([{ sdk_digest: sdkOf(first) }]);
    expect(answerFromWebApp(store, relayed(first, pending, "approved"), webApp)).toBe("not_pending");
    expect(store.answerFor(first.run.tool.ref)).toBe("approved");
  });

  it("reads requests and answers stored before SDKs were asked about: such a request asks about its tool version", () => {
    const { directory, store } = twoReleases();
    const toolRef = `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${"ef".repeat(20)}`;
    const stored = { tool_ref: toolRef, tool_name: "older_tool", runtime: "python", requires_python: ">=3.12", dependencies: [], author: null, reviewers: [], provenance_known: false, project_id: owner, thread_id: owner, requested_at: askedAt.toISOString() };
    fs.writeFileSync(path.join(directory, "tool-consent-requests.json"), JSON.stringify({ format: "dmw-tool-consent-requests/1", requests: [stored] }));
    fs.writeFileSync(path.join(directory, "tool-consent.json"), JSON.stringify({ format: "dmw-tool-consent/1", answers: [] }));
    expect(store.openRequests().map((request) => request.target)).toEqual([{ tool_ref: toolRef }]);
    const action = pageActionOf("/api/answer", { tool_ref: toolRef, answer: "approved", waiting_only: true });
    expect(action).toEqual({ kind: "answer_waiting", target: { tool_ref: toolRef }, answer: "approved" });
    if (action === null) throw new Error("unreachable");
    expect(applyPageAction(store, action, askedAt)).toBe("applied");
    expect(store.answerFor(toolRef)).toBe("approved");
    expect(store.sdkAnswers()).toEqual([]);
  });

  it("asks nothing about an SDK its trust check vouches for, and refuses one it rejects, so a release signature can replace the owner's answer (T-1 (b))", () => {
    const { store, first } = twoReleases();
    const signed = toolConsentGate(store, { onRequest: () => undefined }, "accepted", () => askedAt, () => "approved");
    const pending = pendingOf(signed.check(first, "asks"));
    expect(pending.tool.sdk).toBeUndefined();
    expect(store.openRequests().map((request) => request.target)).toEqual([{ tool_ref: first.run.tool.ref }]);
    expect(applyPageAction(store, { kind: "answer_waiting", target: { tool_ref: first.run.tool.ref }, answer: "approved" }, askedAt)).toBe("applied");
    expect(signed.check({ ...first, attempt: 2 }, "asks")).toEqual({ decision: "run" });
    const rejected = toolConsentGate(store, { onRequest: () => undefined }, "accepted", () => askedAt, () => "denied");
    expect(rejected.check({ ...first, attempt: 3 }, "never_asks")).toEqual({ decision: "denied" });
  });

  it("takes the page card's target as sent, and refuses a target that names nothing", () => {
    const target: ConsentTarget = { tool_ref: "a@b", sdk_digest: `sha256-jcs:${"11".repeat(32)}` };
    expect(pageActionOf("/api/answer", { tool_ref: "a@b", target, answer: "denied", waiting_only: true })).toEqual({ kind: "answer_waiting", target, answer: "denied" });
    expect(pageActionOf("/api/answer", { tool_ref: "a@b", target: {}, answer: "denied", waiting_only: true })).toBeNull();
    expect(pageActionOf("/api/answer", { tool_ref: "a@b", answer: "denied" })).toEqual({ kind: "answer", tool_ref: "a@b", answer: "denied" });
  });
});
