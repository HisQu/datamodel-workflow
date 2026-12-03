import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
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
// request's annotation set or instance data, drawn at the entry that made it, is named and linked there, not drawn again,
// so a settled review mounts no second regest (M4 P3). An input whose making entry only names it, such as a release
// part's answer, stays drawn under the request.
describe("a person step's request in the log, reviewing an earlier entry's result", () => {
  const set = { output_kind: "annotations", document: "fictional-document@v1", label_list: "fictional-labels@v1", annotations: [] };
  const reviewing = (value: object) => ({
    kind: "human_step_requested", step_key: "review", instructions, response: { kind: "review_output", input: "made" },
    inputs: [{ slot: "made", label: "Made", from_entry: 2, part: "result", text: "The fictional input as text.", value }],
  }) as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { viewer: { actions: [] }, projection: { open_human_step: null } },
    nameOf: () => "Hanna", viewerIsHost: true, openHumanStepEntry: null, requestInStep: null, supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  const shown = (payload: HumanStepRequestedPayload) => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepRequestedBody, { entry, payload }))));

  it("names an annotation set and links to the entry that drew it, without drawing it again", () => {
    const markup = shown(reviewing(set));
    expect(markup).toContain("Made");
    expect(markup).toContain(`href="${appPaths.thread("fictional-thread", 2)}"`);
    expect(markup).toContain(i18n.t("threads.humanStep.inputFrom", { entry: 2 }));
    expect(markup).not.toContain("<section");
  });

  it("names instance data and links to the entry that drew it, without drawing a second regest", () => {
    const markup = shown(reviewing({ output_kind: "instance_data", document: "fictional-document@v1", documents: [], model: `content@${"c".repeat(40)}`, statements: [] }));
    expect(markup).toContain(`href="${appPaths.thread("fictional-thread", 2)}"`);
    expect(markup).toContain(i18n.t("threads.humanStep.inputFrom", { entry: 2 }));
    expect(markup).not.toContain("<details");
  });

  it("keeps drawing an input its making entry does not draw", () => {
    const markup = shown(reviewing({ output_kind: "value", value_kind: "text", digest: "d", value: "The fictional input as text." }));
    expect(markup).toContain("The fictional input as text.");
  });
});
