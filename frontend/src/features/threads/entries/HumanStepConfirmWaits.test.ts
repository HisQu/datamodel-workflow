// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...await original(), getExtraction: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "fictional-project" }) }));
vi.mock("../../../projects/members/useMemberNames", () => ({ useMemberNames: () => ({ members: [], currentUserId: "user-you", nameOf: () => "Ada Fiktiva" }) }));
vi.mock("../../items", async (original) => ({ ...await original(), ItemReferenceName: ({ reference }: { reference: string }) => createElement("span", null, reference) }));
vi.mock("../../sources", async (original) => ({ ...await original(), DocumentVersionName: ({ reference }: { reference: string }) => createElement("span", null, `Document ${reference}`) }));
vi.mock("../../versions", async (original) => ({ ...await original(), ContentVersionName: ({ reference }: { reference: string }) => createElement("span", null, reference) }));

/** One accepted fictional result, as `GET …/extractions/{source}` decodes it. */
const RESULT = {
  source: "run-7#4", threadId: "run-7", document: "fictional@v1", model: "content@c1", recordedAt: "2026-11-12T09:00:00Z",
  statements: [], instanceStatements: [{}, {}], decisions: [],
  generation: { kind: "agent_turn", requestedBy: "user-ada", host: "user-ada", workflow: "fictional-extract@2" },
} as unknown as Extraction;

/** A person step that reviews `value` under `slot`. */
function reviewStep(value: unknown): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested", step: "fictional-review@1", instructions: "",
    inputs: [{ slot: "release", from_entry: 3, part: null, text: "release request", value }],
    response: { kind: "review_output", input: "release" },
  } as unknown as HumanStepRequestedPayload;
}
const RELEASE = reviewStep({
  output_kind: "value", value_kind: "release_request", digest: "d",
  value: { model_version: "c1", members: ["run-7#4"], expected_latest_version: 0, metadata: { title: "Fictional register", licence: "CC-BY-4.0", description: "", keywords: [] }, publish_to_researchspace: false },
});

async function render(payload: HumanStepRequestedPayload): Promise<{ host: HTMLElement; confirm: () => HTMLButtonElement | undefined; unmount: () => Promise<void> }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const context = { threadId: "fictional-thread", overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} }, nameOf: () => "Ada" } as unknown as ThreadContextValue;
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepAnswer, { entry: { number: 4 } as ThreadEntry, payload }))));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  const confirm = () => [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("threads.humanStep.confirm"));
  return { host, confirm, unmount: async () => { await act(async () => { root.unmount(); await Promise.resolve(); }); } };
}

const unavailable = (button: HTMLButtonElement | undefined) => button?.disabled === true || button?.getAttribute("aria-disabled") === "true";

it("lets no one confirm a release while its results are still loading, and says why it waits", async () => {
  // Spec: the orchestrator, 17 Nov (Sol r7/r8 P1): what a step shows as the thing confirmed must
  // be fully shown before the answer can be sent; while loading the button says why it waits.
  vi.mocked(getExtraction).mockReturnValue(new Promise<Extraction>(() => undefined));
  const { host, confirm, unmount } = await render(RELEASE);
  try {
    expect(unavailable(confirm())).toBe(true);
    expect(host.textContent).toContain(i18n.t("common.shownToConfirm.loading"));
  } finally { await unmount(); }
});

it("shows a failed load with Try again and no Confirm, and allows Confirm once the retry shows the results", async () => {
  // Spec: as above; after a failure the person sees it with Try again and still cannot confirm;
  // after a successful retry they can.
  vi.mocked(getExtraction).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" })).mockResolvedValue(RESULT);
  const { host, confirm, unmount } = await render(RELEASE);
  try {
    expect(unavailable(confirm())).toBe(true);
    expect(host.textContent).toContain(i18n.t("common.shownToConfirm.failed"));
    const retry = [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"));
    expect(retry).toBeDefined();
    await act(async () => { retry?.click(); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(host.textContent).toContain("Document fictional@v1");
    expect(unavailable(confirm())).toBe(false);
  } finally { await unmount(); }
});

it("leaves a step that embeds nothing that loads ready as before", async () => {
  // Spec: as above; the rule binds only what reports itself, so a plain text review is confirmed at once.
  const { confirm, unmount } = await render(reviewStep({ output_kind: "value", value_kind: "text", value: "A fictional note." }));
  try {
    expect(confirm()).toBeDefined();
    expect(unavailable(confirm())).toBe(false);
  } finally { await unmount(); }
});
