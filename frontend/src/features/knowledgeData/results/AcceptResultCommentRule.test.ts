// @vitest-environment happy-dom
// Spec: proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): every review shares one comment rule. A result decision
// that asks for a comment takes no decision without one, and says the comment is required; one that names no rule
// keeps today's form (a comment only to reject). Fictional data only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import AcceptResultStep from "./AcceptResultStep";

const api = vi.hoisted(() => ({ getExtraction: vi.fn(), answerHumanStep: vi.fn() }));
vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({ getExtraction: api.getExtraction }));
vi.mock("../../../api/threads/threadsApi", () => ({ answerHumanStep: api.answerHumanStep, readEntries: vi.fn() }));
vi.mock("../../../api/access/accessApi", () => ({ listProjectPeople: vi.fn().mockResolvedValue([]) }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));
vi.mock("./ResultView", () => ({ default: () => null }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: string }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../extractions/LineageNotice", () => ({ default: () => null }));

const entry = { number: 7 } as ThreadEntry;
const proposed = {
  projectId: "fictional-project",
  labelList: "fictional-labels@1111111111111111111111111111111111111111",
  decisions: [],
  canDecide: true,
  state: "proposed",
  lineage: { acceptedHead: null, pending: [] },
} as unknown as Extraction;

function request(comment: string | null): HumanStepRequestedPayload {
  const response: Record<string, string> = { kind: "decide_results", input: "result" };
  if (comment !== null) response["comment"] = comment;
  return {
    kind: "human_step_requested",
    step_key: "accept",
    step: "fictional-step@1111111111111111111111111111111111111111",
    instructions: "Accept or reject it.",
    inputs: [{ slot: "result", from_entry: null, part: null, text: "thread-b#7/r1", value: null }],
    response,
  } as unknown as HumanStepRequestedPayload;
}

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  api.getExtraction.mockResolvedValue(proposed);
  api.answerHumanStep.mockResolvedValue(undefined);
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

async function show(payload: HumanStepRequestedPayload): Promise<void> {
  await act(async () => {
    root.render(createElement(AcceptResultStep, { threadId: "thread-1", entry, payload }));
    await Promise.resolve();
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
}

async function type(text: string): Promise<void> {
  const area = container.querySelector("textarea");
  if (area === null) throw new Error("no comment field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(area, text);
    area.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

it("takes no decision without the comment its review asks for, and says it is required", async () => {
  await show(request("required"));
  const accept = button(i18n.t("data.curation.accept"));
  expect(container.querySelector("textarea")?.getAttribute("placeholder")).toBe(
    i18n.t("threads.humanStep.commentRequired"),
  );
  expect(accept.getAttribute("aria-disabled") === "true" || accept.disabled).toBe(true);

  await type("Checked against the fictional entry.");
  await act(async () => {
    button(i18n.t("data.curation.accept")).click();
    await Promise.resolve();
  });
  expect(api.answerHumanStep).toHaveBeenCalledWith(
    "thread-1",
    expect.objectContaining({ choice: "accept", comment: "Checked against the fictional entry." }),
  );
});

// Spec: IM-RULES P-B: what a person may not do says why, and where to see who may.
it("leads one who may not decide to the page that shows who curates", async () => {
  api.getExtraction.mockResolvedValue({ ...proposed, canDecide: false });
  await show(request(null));
  const link = [...container.querySelectorAll("a")].find((a) => a.textContent === "Who curates: Settings › Access");
  expect(link?.getAttribute("href")).toMatch(/\/settings\/access$/u);
  expect(container.querySelector("textarea")).toBeNull();
});

it("accepts without a comment where the review names no rule", async () => {
  await show(request(null));
  expect(container.querySelector("textarea")?.getAttribute("placeholder")).toBe(i18n.t("data.curation.comment"));
  await act(async () => {
    button(i18n.t("data.curation.accept")).click();
    await Promise.resolve();
  });
  expect(api.answerHumanStep).toHaveBeenCalledWith(
    "thread-1",
    expect.objectContaining({ choice: "accept", comment: null }),
  );
});
