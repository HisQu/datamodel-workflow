import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import type { ActionRefusal, HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepRequestedBody } from "./HumanStepEntries";

const entry = { number: 7 } as ThreadEntry;
const payload = {
  kind: "human_step_requested",
  step_key: "confirm",
  instructions: "",
  response: { kind: "text" },
  inputs: [],
} as unknown as HumanStepRequestedPayload;

/** The log entry of request 7 while it waits, as module C's projection and viewer section describe it. */
function shown(facts: {
  audience: "host" | "participants";
  workflowLeft: boolean;
  refusal: ActionRefusal | null;
  viewerIsHost: boolean;
  inStep?: boolean;
}): string {
  const overview = {
    host: "host-1",
    viewer: { actions: [{ action: "answer_request", target: "7", refusal: facts.refusal }] },
    projection: {
      open_human_step: {
        request_entry: 7,
        step_key: "confirm",
        response_kind: "text",
        audience: facts.audience,
        workflow_left: facts.workflowLeft,
      },
    },
  };
  const context = {
    overview,
    viewerIsHost: facts.viewerIsHost,
    nameOf: () => "Hanna",
    openHumanStepEntry: 7,
    requestInStep: facts.inStep === true ? 7 : null,
    supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  return renderToStaticMarkup(
    createElement(
      ThreadContext.Provider,
      { value: context },
      createElement(HumanStepRequestedBody, { entry, payload }),
    ),
  );
}

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("an open request's log entry says what it waits for (W-22 slice 1)", () => {
  // Spec: the product lead's brief, slice 1: "Leaving the Workflow keeps a waiting person request open; the Run then says so plainly."
  it("tells the host who left the Workflow that the step still waits and how to answer it", () => {
    expect(shown({ audience: "host", workflowLeft: true, refusal: null, viewerIsHost: true })).toContain(
      "Left the process schema; this step still waits. Resume the process schema to answer it.",
    );
  });

  it("tells a participant of a live Run that only the host's resume brings the step back", () => {
    expect(shown({ audience: "participants", workflowLeft: true, refusal: null, viewerIsHost: false })).toContain(
      "Waits for Hanna to resume the process schema.",
    );
  });

  it("tells someone who can't answer a saved Run's request whom it waits for", () => {
    const markup = shown({ audience: "host", workflowLeft: false, refusal: "saved_not_host", viewerIsHost: false });
    expect(markup).toContain("Waits for Hanna&#x27;s answer.");
    expect(markup).not.toContain(i18n.t("threads.humanStep.answerInCurrentStep"));
  });

  // Taste round 1 (Sol T1): someone who can't answer a request the Workflow left is told what brings it back, not only whom it waits for.
  it("tells someone who can't answer a left Workflow's request that it waits for the host to resume", () => {
    const markup = shown({ audience: "host", workflowLeft: true, refusal: "saved_not_host", viewerIsHost: false });
    expect(markup).toContain("Waits for Hanna to resume the process schema.");
    expect(markup).not.toContain("Waits for Hanna&#x27;s answer.");
  });

  // Taste round 1 (Sol T2): the current step shows the request and says whom it waits for; its log entry doesn't say it again.
  it("says nothing more in the log while the current step shows the request", () => {
    const markup = shown({
      audience: "host",
      workflowLeft: false,
      refusal: "saved_not_host",
      viewerIsHost: false,
      inStep: true,
    });
    expect(markup).not.toContain("Waits for Hanna&#x27;s answer.");
  });
});
