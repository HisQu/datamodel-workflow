// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { newStepDefinition } from "../../processAuthoring/steps/stepDefinitions";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepRequestedBody } from "./HumanStepEntries";

it("shows the pinned step's instructions in the viewer's language and keeps the frozen source", async () => {
  // Spec: T-1b/IM-THREAD: German UI shows German person-step instructions; changing
  // language rereads the same pinned item, without changing the recorded request.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const reference = "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001";
  const source = "Check the text.";
  const payload = { kind: "human_step_requested", step: reference, instructions: source, inputs: [] } as unknown as HumanStepRequestedPayload;
  const context = { overview: {}, supersededRequests: new Set() } as unknown as ThreadContextValue;
  const fetcher = vi.fn((_url: unknown, options: RequestInit) => Promise.resolve(new Response(JSON.stringify({
    reference, kind: "step", name: "Fictional step", instructions: new Headers(options.headers).get("Accept-Language")?.startsWith("de") ? "Prüfen Sie den Text." : source,
    definition: { kind: "step", definition: { ...newStepDefinition("human", "Fictional step", ""), instructions: source } },
  }), { status: 200, headers: { "Content-Type": "application/json" } })));
  vi.stubGlobal("fetch", fetcher);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("de");
    await act(async () => { root.render(createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepRequestedBody, { entry: { number: 1 } as ThreadEntry, payload }))); await Promise.resolve(); });
    expect(container.textContent).toContain("Prüfen Sie den Text.");
    expect(container.textContent).not.toContain(source);
    await act(async () => { await i18n.changeLanguage("en"); });
    expect(container.textContent).toContain(source);
    expect(payload.instructions).toBe(source);
    expect(fetcher.mock.calls.every(([url]) => String(url).includes(reference))).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
    await i18n.changeLanguage("en");
  }
});
