import { describe, expect, it } from "vitest";
import type { ProjectedHumanStep } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { requestWaitText, workflowLeftText } from "./requestWaitWords";

const en = i18n.getFixedT("en");
const de = i18n.getFixedT("de");
const waiting = (audience: ProjectedHumanStep["audience"]): ProjectedHumanStep => ({ request_entry: 7, step_key: "review", response_kind: "text", audience });

describe("whom a waiting person step waits for (W-22 slice 1)", () => {
  // Spec: the product lead's brief, slice 1: every wait names who can act; module C publishes the audience, one word map renders it.
  it("names a saved Run's host, or says the answer is the viewer's own", () => {
    expect(requestWaitText(waiting("host"), "saved_not_host", "Hanna", en)).toBe("Waits for Hanna's answer.");
    expect(requestWaitText(waiting("host"), "saved_not_host", "Hanna", de)).toBe("Wartet auf die Antwort von Hanna.");
    expect(requestWaitText(waiting("host"), null, null, en)).toBe("Waits for your answer.");
  });

  it("names the curators of a review or a result and a memory's owner, whoever hosts", () => {
    expect(requestWaitText(waiting("change_set_curators"), null, "Hanna", en)).toBe("Waits for a curator of the change.");
    expect(requestWaitText(waiting("result_curators"), null, "Hanna", de)).toBe("Wartet auf die Kuration des Ergebnisses.");
    expect(requestWaitText(waiting("memory_owner"), null, null, en)).toBe("Waits for the memory's owner.");
  });

  it("says why instead when the Run is closed or the viewer may not write in it", () => {
    expect(requestWaitText(waiting("participants"), "closed", "Hanna", en)).toBe(en("threads.refusals.closed"));
    expect(requestWaitText(waiting("host"), "no_comment_permission", "Hanna", en)).toBe(en("threads.refusals.no_comment_permission"));
  });

  it("after the Workflow was left, says the step still waits and who brings it back", () => {
    expect(workflowLeftText(null, en)).toBe("Left the Workflow; this step still waits. Resume the Workflow to answer it.");
    expect(workflowLeftText("Hanna", de)).toBe("Wartet, bis Hanna den Workflow fortsetzt.");
    expect(workflowLeftText("Hanna", en)).toBe("Waits for Hanna to resume the Workflow.");
  });
});
