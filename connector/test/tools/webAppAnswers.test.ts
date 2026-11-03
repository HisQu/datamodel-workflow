import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { applyPageAction } from "../../src/approvalPage/pageView.js";
import type { PendingToolApproval, ToolApprovalAnswer, ToolRunStart } from "../../src/protocol/messages.js";
import { ToolConsentStore, type ConsentTarget } from "../../src/tools/consent/consentStore.js";
import { toolConsentGate, type ToolConsentCheck } from "../../src/tools/consent/toolConsent.js";
import { answerFromWebApp, webAppAnswerLifetimeMilliseconds, type WebAppAnswerContext } from "../../src/tools/consent/webAppAnswers.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const owner = "0192f0d0-7777-7000-8000-000000000007";
const someoneElse = "0192f0d0-7777-7000-8000-000000000008";
const askedAt = new Date("2026-10-29T14:10:00.000Z");

function pendingOf(check: ToolConsentCheck): PendingToolApproval {
  if (check.decision !== "ask") throw new Error("The version does not wait.");
  return check.pending;
}

/** A store and gate on this PC, and the first turn's waiting request. */
function waitingVersion(webAppAnswers: "accepted" | "off" = "accepted") {
  const directory = temporaryDirectory("web-app-answers");
  const store = new ToolConsentStore(directory);
  let now = askedAt;
  const gate = toolConsentGate(store, { onRequest: () => undefined }, webAppAnswers, () => now);
  const turn = toolTurnStartMessage().payload;
  const pending = pendingOf(gate.check(turn, "asks"));
  const later = (milliseconds: number): Date => {
    now = new Date(askedAt.getTime() + milliseconds);
    return now;
  };
  return { directory, store, gate, turn, pending, later };
}

function answerTo(turn: ToolRunStart, pending: PendingToolApproval, answer: "approved" | "denied" = "approved", answeredBy = owner): ToolApprovalAnswer {
  return { request_id: pending.request_id, turn_id: turn.turn_id, tool_ref: pending.tool.tool_ref, input_digest: pending.input_digest, answer, answered_by: answeredBy };
}

/** What the first request for `turn` asks about: its tool version and its SDK, both new on this PC. */
function targetOf(turn: ToolRunStart): ConsentTarget {
  return { tool_ref: turn.run.tool.ref, sdk_digest: sdkDigestOf(turn.run.sdk.files) };
}

function context(now: Date, overrides: Partial<WebAppAnswerContext> = {}): WebAppAnswerContext {
  return { webAppAnswers: "accepted", pairedUserId: owner, now, ...overrides };
}

describe("answering a waiting tool version in the web app (connector.md TA-6)", () => {
  it("reports the waiting request with each attempt: one ID while it waits, renewed for the turn that asks", () => {
    const { gate, turn, pending, later } = waitingVersion();
    expect(pending).toMatchObject({ input_digest: turn.input_digest, web_app_answers: "accepted", tool: { tool_ref: turn.run.tool.ref, tool_name: "fake_tool" } });
    expect(Date.parse(pending.expires_at) - askedAt.getTime()).toBe(webAppAnswerLifetimeMilliseconds);
    later(5000);
    const again = pendingOf(gate.check({ ...turn, attempt: 2 }, "asks"));
    expect(again.request_id).toBe(pending.request_id);
    expect(Date.parse(again.expires_at)).toBe(Date.parse(pending.expires_at) + 5000);
  });

  it("records the owner's approval once: the version then runs, and the same answer again finds nothing", () => {
    const { store, gate, turn, pending, later } = waitingVersion();
    const answer = answerTo(turn, pending);
    expect(answerFromWebApp(store, answer, context(later(1000)))).toBe("recorded");
    expect(store.answers()).toEqual([expect.objectContaining({ tool_ref: turn.run.tool.ref, answer: "approved", via: "web_app" })]);
    expect(gate.check({ ...turn, attempt: 2 }, "asks")).toEqual({ decision: "run" });
    expect(answerFromWebApp(store, answer, context(later(2000)))).toBe("not_pending");
  });

  it("records a decline, so the step fails on this PC as it does for a decline on the page", () => {
    const { store, gate, turn, pending, later } = waitingVersion();
    expect(answerFromWebApp(store, answerTo(turn, pending, "denied"), context(later(1000)))).toBe("recorded");
    expect(gate.check({ ...turn, attempt: 2 }, "asks")).toEqual({ decision: "denied" });
  });

  it("takes nothing once the turn stopped asking within the request's lifetime", () => {
    const { store, turn, pending, later } = waitingVersion();
    expect(answerFromWebApp(store, answerTo(turn, pending), context(later(webAppAnswerLifetimeMilliseconds)))).toBe("expired");
    expect(store.answers()).toEqual([]);
    expect(store.openRequests()).toHaveLength(1);
  });

  it("takes nothing when the owner turned web app answers off, or from another account than the paired one", () => {
    const off = waitingVersion("off");
    expect(off.pending.web_app_answers).toBe("off");
    expect(answerFromWebApp(off.store, answerTo(off.turn, off.pending), context(off.later(1000), { webAppAnswers: "off" }))).toBe("off");
    const { store, turn, pending, later } = waitingVersion();
    expect(answerFromWebApp(store, answerTo(turn, pending, "approved", someoneElse), context(later(1000)))).toBe("not_owner");
    expect(answerFromWebApp(store, answerTo(turn, pending), context(later(1000), { pairedUserId: null }))).toBe("not_owner");
    expect(off.store.answers()).toEqual([]);
    expect(store.answers()).toEqual([]);
  });

  it("is bound to the exact request: another request ID, tool version, turn or input digest finds nothing", () => {
    const { store, turn, pending, later } = waitingVersion();
    const answer = answerTo(turn, pending);
    const now = later(1000);
    for (const changed of [
      { ...answer, request_id: "0192f0d0-6666-7000-8000-000000000099" },
      { ...answer, tool_ref: `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${"ef".repeat(20)}` },
      { ...answer, turn_id: "0192f0d0-8888-7000-8000-000000000999" },
      { ...answer, input_digest: `sha256-jcs:${"00".repeat(32)}` },
    ]) {
      expect(answerFromWebApp(store, changed, context(now))).toBe("not_pending");
    }
    expect(store.answers()).toEqual([]);
  });

  it("lets the first answer win: the page's waiting card comes too late after the web app, and the other way round", () => {
    const first = waitingVersion();
    expect(answerFromWebApp(first.store, answerTo(first.turn, first.pending), context(first.later(1000)))).toBe("recorded");
    expect(applyPageAction(first.store, { kind: "answer_waiting", target: targetOf(first.turn), answer: "denied" }, first.later(2000))).toBe("answered_meanwhile");
    expect(first.store.answerFor(first.turn.run.tool.ref)).toBe("approved");

    const second = waitingVersion();
    expect(applyPageAction(second.store, { kind: "answer_waiting", target: targetOf(second.turn), answer: "denied" }, second.later(1000))).toBe("applied");
    expect(answerFromWebApp(second.store, answerTo(second.turn, second.pending), context(second.later(2000)))).toBe("not_pending");
    expect(second.store.answerFor(second.turn.run.tool.ref)).toBe("denied");
  });

  it("lets an answer another process gives while holding the store's lock win over the web app's (S1)", async () => {
    const directory = temporaryDirectory("web-app-answers-race");
    const store = new ToolConsentStore(directory);
    const gate = toolConsentGate(store, { onRequest: () => undefined }, "accepted", () => askedAt);
    const turn = toolTurnStartMessage().payload;
    const pending = pendingOf(gate.check(turn, "asks"));
    // The `tools` command in another terminal: it holds the lock, records a decline after the
    // web app's answer has seen the version waiting, and releases the lock.
    const declined = { format: "dmw-tool-consent/1", answers: [{ tool_ref: turn.run.tool.ref, tool_name: "fake_tool", answer: "denied", answered_at: askedAt.toISOString(), via: "terminal" }] };
    const terminal = await holdLock(path.join(directory, "tool-consent-lock.sqlite"), {
      afterMilliseconds: 300,
      script: `fs.writeFileSync(${JSON.stringify(path.join(directory, "tool-consent.json"))}, ${JSON.stringify(JSON.stringify(declined))})`,
    });
    expect(answerFromWebApp(store, answerTo(turn, pending), context(new Date(askedAt.getTime() + 1000)))).toBe("not_pending");
    await terminal.ended;
    expect(store.answerFor(turn.run.tool.ref)).toBe("denied");
  });

  it("never takes the lock from a holder, however long it holds it; a holder that ends releases it (C3-11)", async () => {
    const { directory, store, turn, pending, later } = waitingVersion();
    const lockFile = path.join(directory, "tool-consent-lock.sqlite");
    const paused = await holdLock(lockFile);
    try {
      // An hour old: the age a lock taken over as stale used to have.
      const hourAgo = new Date(Date.now() - 3_600_000);
      fs.utimesSync(lockFile, hourAgo, hourAgo);
      expect(() => answerFromWebApp(store, answerTo(turn, pending), context(later(1000)))).toThrow(/try again/);
      expect(store.answerFor(turn.run.tool.ref)).toBeNull();
    } finally {
      await paused.kill();
    }
    expect(answerFromWebApp(store, answerTo(turn, pending), context(later(2000)))).toBe("recorded");
  });

  it("asks with a new request once the owner forgets an answer, so an answer to the old one finds nothing", () => {
    const { store, gate, turn, pending, later } = waitingVersion();
    expect(answerFromWebApp(store, answerTo(turn, pending), context(later(1000)))).toBe("recorded");
    expect(store.forget(turn.run.tool.ref)).toBe(true);
    const asked = pendingOf(gate.check({ ...turn, attempt: 3 }, "asks"));
    expect(asked.request_id).not.toBe(pending.request_id);
    expect(answerFromWebApp(store, answerTo(turn, pending), context(later(3000)))).toBe("not_pending");
  });
});
