// @vitest-environment happy-dom
// Spec: Johannes, 4 Nov 15:36: "For the inputs like research intent that we input at the start, is it possible to show
// the human i puts as human chat fields in the actual run so that it has the human name symbol and clearly how it
// worked obvious to the one who uses the plattform?" A Run's first entry shows the start's text inputs as the
// starter's message, with their name and avatar, each under its declared label; a start without text inputs stays
// one line, as do the subject and non-text inputs; a start nobody can be named for shows no name, never an id.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { literalType, processTerm } from "../../../api/content/processTerms";
import i18n from "../../../i18n";
import { entry } from "./logFixtures";
import ThreadEntryView from "./ThreadEntryView";

const STARTER = "0192f0c6-0000-7000-8000-0000000000a1";
const INTENT = "Which persons requested a dispensation for a defect of birth, and with what parental status?";
const WORKFLOW = "0192f0c6-0000-7000-8000-0000000000f1@1111111111111111111111111111111111111111";

/** The Workflow's declared inputs as its listing gives them, labels in the reader's language. */
const DECLARED = [
  { name: "subject", destination: "annotate.subject", label: "Regesteneintrag", accepts: [{ type: processTerm("Document") }], required: true },
  { name: "intent", destination: "propose.intent", label: "Forschungsanliegen", accepts: [{ type: literalType("string") }], required: true },
  { name: "limit", destination: "propose.limit", label: "Höchstzahl", accepts: [{ type: literalType("integer") }], required: false },
  { name: "guide", destination: "propose.guide", label: "Richtlinie", accepts: [{ type: processTerm("Document") }], required: false },
];

vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    highlightedEntry: null,
    onForkAt: null,
    currentUserId: "0192f0c6-0000-7000-8000-0000000000b9",
    nameOf: (userId: string) => (userId === STARTER ? "Konrad Quellenfeld" : "Unknown person"),
    stepName: (key: string) => key,
    overview: { workflow: WORKFLOW, waitingForSender: [] },
    workflowName: "Model a new regest entry (demo)",
    workflowNameOf: () => "Model a new regest entry (demo)",
    workflowInputsOf: (reference: string) => (reference === WORKFLOW ? DECLARED : null),
  }),
}));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

function started(inputValues: Record<string, unknown>, author: ThreadEntry["author"] = { kind: "user", user_id: STARTER }): ThreadEntry {
  const first = entry(1, {
    kind: "thread_started",
    title: "rv d1 10701617",
    workflow: WORKFLOW,
    input_values: inputValues,
  } as unknown as ThreadEntry["payload"]);
  return { ...first, author };
}

const render = (shown: ThreadEntry) => renderToStaticMarkup(createElement(ThreadEntryView, { entry: shown, turnStep: null }));

beforeAll(async () => {
  await i18n.changeLanguage("de");
});

describe("the start's text inputs in a Run's log", () => {
  it("shows the research intent as the starter's message: their name and avatar, its label above its text", () => {
    const markup = render(started({ "propose.intent": INTENT, "propose.limit": 5 }));

    expect(markup).toContain("Konrad Quellenfeld");
    expect(markup).toContain("app-avatar");
    expect(markup).toContain("Forschungsanliegen");
    expect(markup.indexOf("Forschungsanliegen")).toBeLessThan(markup.indexOf(INTENT));
    // Only the text input speaks; a number the start gave stays out of the message.
    expect(markup).not.toContain("Höchstzahl");
  });

  it("keeps a start without text inputs one line, as today, with item references and numbers left out", () => {
    const markup = render(started({ "propose.limit": 5, "propose.guide": "0192f0c6-0000-7000-8000-0000000000c1@2222222222222222222222222222222222222222" }));

    expect(markup).not.toContain("app-card");
    expect(markup).not.toContain("app-avatar");
    expect(markup).not.toContain("Richtlinie");
  });

  it("shows the inputs of a start nobody can be named for without a name, never an id", () => {
    const markup = render(started({ "propose.intent": INTENT }, { kind: "system" }));

    expect(markup).toContain("Forschungsanliegen");
    expect(markup).toContain(INTENT);
    expect(markup).not.toContain("app-avatar");
    expect(markup).not.toContain(i18n.t("threads.entry.system"));
  });
});
