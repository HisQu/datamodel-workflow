import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { TurnAlreadyJournaledError, TurnJournal } from "../../src/journal/turnJournal.js";
import { IllegalStateTransitionError } from "../../src/stateMachine/stateMachine.js";
import { interruptedTurnResult } from "../../src/turns/turnRunner.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import { required, temporaryDirectory } from "../support/fixtures.js";

const startMessageId = "0192f0d0-0000-7000-8000-000000000011";

function acceptedTurn(turnId: string) {
  return {
    turnKind: "agent" as const,
    turnId,
    attempt: 1,
    threadId: "0192f0d0-3333-7000-8000-000000000003",
    sessionKey: "0192f0d0-5555-7000-8000-000000000005",
    sessionMode: "fresh" as const,
    routeName: "fake",
    startMessageId,
  };
}

function journalPath(): string {
  return path.join(temporaryDirectory("journal"), "journal.json");
}

describe("the turn journal", () => {
  it("keeps each session key's agent session ID past delivery and a restart, for a later resume (E-2, F105)", () => {
    const filePath = journalPath();
    const journal = TurnJournal.open(filePath);
    journal.recordAccepted(acceptedTurn("talked-about"));
    journal.recordAgentSession("talked-about", "agent-own-session-7");
    journal.recordResult("talked-about", interruptedTurnResult(required(journal.find("talked-about"))));
    journal.markDelivered("talked-about");

    const reopened = TurnJournal.open(filePath);
    expect(reopened.agentSessionOf(acceptedTurn("talked-about").sessionKey)).toEqual({ agentId: "fake", agentSessionId: "agent-own-session-7" });
    expect(reopened.agentSessionOf("0192f0d0-5555-7000-8000-00000000ffff")).toBeUndefined();
  });

  it.each(["writeSync", "fsyncSync", "renameSync"] as const)("keeps memory and disk unchanged when %s fails", (operation) => {
    const filePath = journalPath();
    const journal = TurnJournal.open(filePath);
    const record = journal.recordAccepted(acceptedTurn("existing"));
    const result = interruptedTurnResult(record);
    const fail = (change: () => unknown): void => {
      const before = fs.readFileSync(filePath, "utf8");
      const records = [journal.find("existing"), journal.find("new")];
      const injected = vi.spyOn(fs, operation).mockImplementationOnce(() => { throw new Error("injected IO failure"); });
      try {
        expect(change).toThrow("injected IO failure");
      } finally {
        injected.mockRestore();
      }
      expect(fs.readFileSync(filePath, "utf8")).toBe(before);
      expect([journal.find("existing"), journal.find("new")]).toEqual(records);
    };
    fail(() => journal.recordAccepted(acceptedTurn("new")));
    fail(() => { journal.markRunning("existing"); });
    fail(() => { journal.recordResult("existing", result); });
    fail(() => journal.recoverInterruptedTurns(interruptedTurnResult));
    journal.recordResult("existing", result);
    fail(() => { journal.markDelivered("existing"); });
    journal.markDelivered("existing");
    fail(() => journal.pruneDelivered(-1));
  });

  it("accepts a turn ID at most once, also across a restart", () => {
    const filePath = journalPath();
    const journal = TurnJournal.open(filePath);
    journal.recordAccepted(acceptedTurn("0192f0d0-2222-7000-8000-000000000001"));
    expect(() => journal.recordAccepted({ ...acceptedTurn("0192f0d0-2222-7000-8000-000000000001"), attempt: 2 })).toThrow(TurnAlreadyJournaledError);

    const reopened = TurnJournal.open(filePath);
    expect(reopened.stateOf("0192f0d0-2222-7000-8000-000000000001")).toBe("accepted");
    expect(() => reopened.recordAccepted(acceptedTurn("0192f0d0-2222-7000-8000-000000000001"))).toThrow(TurnAlreadyJournaledError);
  });

  it("after a crash between the journal write and the provider call, reports the turn interrupted with possible contact", () => {
    const filePath = journalPath();
    const journal = TurnJournal.open(filePath);
    journal.recordAccepted(acceptedTurn("0192f0d0-2222-7000-8000-000000000002"));
    journal.markProviderContactPossible("0192f0d0-2222-7000-8000-000000000002");
    // The process dies here: the prompt may or may not have left the PC.

    const afterRestart = TurnJournal.open(filePath);
    const recovered = afterRestart.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    expect(recovered.map((record) => record.turn_id)).toEqual(["0192f0d0-2222-7000-8000-000000000002"]);
    const [result] = afterRestart.pendingResults();
    expect(result).toMatchObject({
      outcome: "failed",
      provider_contact: "possible",
      problem: { code: "turn_interrupted", request_id: startMessageId },
    });
    expect(checkOutbound(buildConnectorMessage("turn.finished", required(result, "pending result")))).toEqual([]);
    // Never started again: its state stays known until acknowledged and beyond.
    expect(afterRestart.stateOf("0192f0d0-2222-7000-8000-000000000002")).toBe("finishing");
  });

  it("after a crash before any provider contact, reports no contact", () => {
    const filePath = journalPath();
    TurnJournal.open(filePath).recordAccepted(acceptedTurn("0192f0d0-2222-7000-8000-000000000003"));
    const afterRestart = TurnJournal.open(filePath);
    afterRestart.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    expect(afterRestart.pendingResults()[0]?.provider_contact).toBe("none");
  });

  it("keeps a result until it is acknowledged, then only the ID", () => {
    const filePath = journalPath();
    const journal = TurnJournal.open(filePath);
    const turnId = "0192f0d0-2222-7000-8000-000000000004";
    const record = journal.recordAccepted(acceptedTurn(turnId));
    journal.markProviderContactPossible(turnId);
    journal.recordResult(turnId, interruptedTurnResult({ ...record, state: "running" }));
    expect(TurnJournal.open(filePath).pendingResults()).toHaveLength(1);

    journal.markDelivered(turnId);
    journal.markDelivered(turnId);
    const reopened = TurnJournal.open(filePath);
    expect(reopened.pendingResults()).toHaveLength(0);
    expect(reopened.find(turnId)).toMatchObject({ state: "delivered", result: null });
  });

  it("refuses status changes its state machine does not allow", () => {
    const journal = TurnJournal.open(journalPath());
    const turnId = "0192f0d0-2222-7000-8000-000000000005";
    const record = journal.recordAccepted(acceptedTurn(turnId));
    journal.recordResult(turnId, interruptedTurnResult(record));
    expect(() => { journal.markCancelling(turnId); }).toThrow(IllegalStateTransitionError);
  });

  it("never lowers what is known about provider contact", () => {
    const journal = TurnJournal.open(journalPath());
    const turnId = "0192f0d0-2222-7000-8000-000000000006";
    journal.recordAccepted(acceptedTurn(turnId));
    journal.markProviderContactConfirmed(turnId);
    journal.markProviderContactPossible(turnId);
    expect(journal.find(turnId)?.provider_contact).toBe("confirmed");
  });

  it("forgets delivered IDs after the retention period only", () => {
    let now = new Date("2026-10-01T00:00:00.000Z");
    const journal = TurnJournal.open(journalPath(), () => now);
    const turnId = "0192f0d0-2222-7000-8000-000000000007";
    const record = journal.recordAccepted(acceptedTurn(turnId));
    journal.recordResult(turnId, interruptedTurnResult(record));
    journal.markDelivered(turnId);
    now = new Date("2026-10-20T00:00:00.000Z");
    expect(journal.pruneDelivered(30)).toBe(0);
    now = new Date("2026-11-15T00:00:00.000Z");
    expect(journal.pruneDelivered(30)).toBe(1);
  });
});
