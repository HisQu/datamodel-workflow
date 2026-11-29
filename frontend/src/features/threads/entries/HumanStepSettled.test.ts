import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepRequestedBody } from "./HumanStepEntries";

const instructions = "Describe the fictional research intent.";
const payload = { kind: "human_step_requested", step_key: "intent", instructions, inputs: [], response: { kind: "text" } } as unknown as HumanStepRequestedPayload;
const entry = { number: 4 } as ThreadEntry;

const render = (openHumanStepEntry: number | null) => {
  const context = {
    overview: { viewer: { actions: [] }, projection: { open_human_step: openHumanStepEntry === null ? null : { workflow_left: false, audience: "host" } } },
    nameOf: () => "Hanna", viewerIsHost: true, openHumanStepEntry, requestInStep: null, supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  return renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepRequestedBody, { entry, payload }))));
};

beforeEach(async () => { await i18n.changeLanguage("en"); });

// Spec: #209 1.3, IM-THREAD (a state reads as a state): a request no longer waiting reads as what happened; its recorded text stays.
describe("a person step's request in the log", () => {
  it("asks while it waits", () => {
    expect(render(4)).toContain(i18n.t("threads.humanStep.requested"));
  });

  it("reads as a status once settled, with its recorded instructions unchanged", () => {
    const markup = render(null);
    expect(markup).toContain(i18n.t("threads.humanStep.asked"));
    expect(markup).not.toContain(i18n.t("threads.humanStep.requested"));
    expect(markup).toContain(instructions);
  });
});

// Spec: F104 and IM-THREAD ("A Run says a thing once"; "nothing twice between the log and the step card"): a review
// request's input made by an earlier entry of this Run is drawn there; the request names it and links to it, once.
describe("a person step's request in the log, reviewing an earlier entry's result", () => {
  const reviewing = {
    kind: "human_step_requested", step_key: "review", instructions, response: { kind: "review_output", input: "notes" },
    inputs: [{ slot: "notes", label: "Notes", from_entry: 2, part: "result", text: "The fictional agent's notes.", value: { output_kind: "value", value_kind: "text", digest: "d", value: "The fictional agent's notes." } }],
  } as unknown as HumanStepRequestedPayload;
  const context = {
    overview: { viewer: { actions: [] }, projection: { open_human_step: null } },
    nameOf: () => "Hanna", viewerIsHost: true, openHumanStepEntry: null, requestInStep: null, supersededRequests: new Set(),
  } as unknown as ThreadContextValue;

  it("names the input and its entry without drawing the result again", () => {
    const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepRequestedBody, { entry, payload: reviewing }))));
    expect(markup).toContain("Notes");
    expect(markup).toContain(i18n.t("threads.humanStep.inputFrom", { entry: 2 }));
    expect(markup).not.toContain("The fictional agent&#x27;s notes.");
    expect(markup).not.toContain("The fictional agent's notes.");
  });
});
