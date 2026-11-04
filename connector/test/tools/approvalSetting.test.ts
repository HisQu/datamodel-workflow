import { describe, expect, it } from "vitest";

import { ToolConsentStore } from "../../src/tools/consent/consentStore.js";
import { toolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

/**
 * The PC's tool approval is a setting in the DMW web app (Johannes, 3 Nov 18:47: "i would like
 * that to just be an in app setting like with all the things in t3 code or providers where you
 * just autoapprove or have approval at least be in app"). The server sends the PC owner's choice
 * with each run (`approval`): Automatic runs tool and SDK versions without asking; Ask in the
 * app asks in the Run, as before. A version the owner declined stays declined. Built
 * provisionally, awaiting acceptance (default Automatic).
 */

const at = new Date("2026-11-03T19:00:00.000Z");

function gateOf(directory: string) {
  const store = new ToolConsentStore(temporaryDirectory(directory));
  const asked: string[] = [];
  const gate = toolConsentGate(store, { onRequest: (request) => asked.push(request.tool_ref) }, () => at);
  return { store, asked, gate };
}

describe("the PC's tool approval, set in the web app", () => {
  it("runs a new tool and SDK version without asking when the PC is set to Automatic, at every level", () => {
    const { store, asked, gate } = gateOf("approval-automatic");
    const turn = toolTurnStartMessage({ approval: "automatic" }).payload;
    expect(gate.check(turn, "asks")).toEqual({ decision: "run" });
    expect(gate.check(turn, "never_asks")).toEqual({ decision: "run" });
    expect(asked).toEqual([]);
    expect(store.openRequests()).toEqual([]);
  });

  it("keeps a version the owner declined declined, Automatic or not", () => {
    const { store, gate } = gateOf("approval-declined");
    const asking = toolTurnStartMessage().payload;
    expect(gate.check(asking, "asks")).toMatchObject({ decision: "ask" });
    expect(store.answerWhileWaiting({ tool_ref: asking.run.tool.ref, sdk_digest: sdkDigestOf(asking.run.sdk.files) }, "denied", at, "web_app")).toBe(true);
    expect(gate.check({ ...asking, attempt: 2, approval: "automatic" }, "asks")).toEqual({ decision: "denied" });
  });

  it("asks in the app when the PC is set to Ask in the app, unless the agent's mode never asks", () => {
    const { asked, gate } = gateOf("approval-ask");
    const turn = toolTurnStartMessage({ approval: "ask_in_app" }).payload;
    expect(gate.check(turn, "never_asks")).toEqual({ decision: "run" });
    expect(gate.check(turn, "asks")).toMatchObject({ decision: "ask", pending: { tool: { tool_ref: turn.run.tool.ref } } });
    expect(asked).toEqual([turn.run.tool.ref]);
  });
});
