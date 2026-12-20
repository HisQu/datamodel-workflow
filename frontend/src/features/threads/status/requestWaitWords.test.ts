import { describe, expect, it } from "vitest";
import type { ProjectedHumanStep } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import type { ActionDecision } from "../page/viewerActions";
import { blockedWaitText, requestWaitText, workflowLeftText } from "./requestWaitWords";

const en = i18n.getFixedT("en");
const de = i18n.getFixedT("de");
const waiting = (audience: ProjectedHumanStep["audience"]): ProjectedHumanStep => ({
  request_entry: 7,
  step_key: "review",
  response_kind: "text",
  audience,
});

describe("whom a waiting person step waits for (W-22 slice 1)", () => {
  // Spec: the product lead's brief, slice 1: every wait names who can act; module C publishes the audience, one word map renders it.
  it("names a saved Run's host, or says the answer is the viewer's own", () => {
    expect(requestWaitText(waiting("host"), "saved_not_host", "Hanna", en)).toBe("Waits for Hanna's answer.");
    expect(requestWaitText(waiting("host"), "saved_not_host", "Hanna", de)).toBe("Wartet auf die Antwort von Hanna.");
    expect(requestWaitText(waiting("host"), null, null, en)).toBe("Waits for your answer.");
  });

  it("names who may merge a change set, a result's curators and a memory's owner, whoever hosts", () => {
    expect(requestWaitText(waiting("change_set_curators"), null, "Hanna", en)).toBe(
      "Waits for someone who may merge the change.",
    );
    expect(requestWaitText(waiting("result_curators"), null, "Hanna", de)).toBe(
      "Wartet auf die Kuration des Ergebnisses.",
    );
    expect(requestWaitText(waiting("memory_owner"), null, null, en)).toBe("Waits for the memory's owner.");
  });

  it("says why instead when the Run is closed or the viewer may not write in it", () => {
    expect(requestWaitText(waiting("participants"), "closed", "Hanna", en)).toBe(en("refusals.closed"));
    expect(requestWaitText(waiting("host"), "missing_permission", "Hanna", en)).toBe(en("refusals.missing_permission"));
  });

  it("after the Workflow was left, says the step still waits and who brings it back", () => {
    expect(workflowLeftText(null, en)).toBe(
      "Left the process schema; this step still waits. Resume the process schema to answer it.",
    );
    expect(workflowLeftText("Hanna", de)).toBe("Wartet, bis Hanna das Prozessschema fortsetzt.");
    expect(workflowLeftText("Hanna", en)).toBe("Waits for Hanna to resume the process schema.");
  });
});

describe("a step nobody answers where it waits (the orchestrator's walk on 710adf694)", () => {
  // Spec: on held-release, Bruno's badge and line agree that the Run waits on a host who may not do what it needs, and
  // name the host and the permission; Konrad, its host, is told his own missing permission, as his step shows it.
  const releasing = {
    needs: "release",
    holders: [{ name: "Administrators", system: null }],
    deciders: ["Bruno Beispiel"],
    canRequest: false,
  };
  const answer = (refusal: ActionDecision["refusal"], remedy: ActionDecision["remedy"]): ActionDecision => ({
    allowed: false,
    refusal,
    concern: null,
    remedy,
    source: null,
  });

  it("names the host and what they lack to others, and their own missing permission to the host", () => {
    const held = answer("host_lacks_permission", releasing);
    expect(blockedWaitText(held, "project-1", "Konrad Quellenfeld", true, en)).toBe(
      "Konrad Quellenfeld runs this Run but lacks “Make and publish data releases”, which its process schema needs, so nobody can answer this step as it is. Fork it to go on yourself.",
    );
    expect(blockedWaitText(held, "project-1", "Konrad Quellenfeld", true, de)).toBe(
      "Konrad Quellenfeld führt diesen Durchlauf aus, hat aber nicht „Datenveröffentlichungen erstellen und publizieren“, was sein Prozessschema braucht; so kann niemand diesen Schritt beantworten. Forken Sie ihn, um selbst weiterzumachen.",
    );
    expect(blockedWaitText(answer("missing_permission", releasing), "project-1", null, false, en)).toBe(
      "You need “Make and publish data releases”",
    );
  });

  it("says nothing more where the step waits for someone who may answer it", () => {
    const reader = answer("missing_permission", { ...releasing, needs: "comment" });
    expect(blockedWaitText(reader, "project-1", "Bruno Beispiel", true, en)).toBeNull();
    expect(blockedWaitText(answer("saved_not_host", null), "project-1", "Bruno Beispiel", true, en)).toBeNull();
    expect(
      blockedWaitText(
        { allowed: true, refusal: null, concern: null, remedy: null, source: null },
        "project-1",
        null,
        true,
        en,
      ),
    ).toBeNull();
  });

  it("tells someone who isn't offered the fork who can go on, never to fork it themselves", () => {
    // Spec: the orchestrator's walk on d0763d1ea, fault 1: Clara, a reader, read "Fork it to go on yourself." on
    // held-release, though she can't fork and is offered none.
    const held = answer("host_lacks_permission", releasing);
    expect(blockedWaitText(held, "project-1", "Konrad Quellenfeld", false, en)).toBe(
      "Konrad Quellenfeld runs this Run but lacks “Make and publish data releases”, which its process schema needs, so nobody can answer this step as it is. Someone who has “Make and publish data releases” can fork it and go on.",
    );
    expect(blockedWaitText(held, "project-1", "Konrad Quellenfeld", false, de)).toBe(
      "Konrad Quellenfeld führt diesen Durchlauf aus, hat aber nicht „Datenveröffentlichungen erstellen und publizieren“, was sein Prozessschema braucht; so kann niemand diesen Schritt beantworten. Wer „Datenveröffentlichungen erstellen und publizieren“ hat, kann ihn forken und weitermachen.",
    );
    expect(blockedWaitText(answer("host_lacks_permission", null), "project-1", "Konrad Quellenfeld", false, en)).toBe(
      "The person running this Run may not do what its process schema needs, so nobody can answer this step as it is. Someone who may do what its process schema needs can fork it and go on.",
    );
  });
});
