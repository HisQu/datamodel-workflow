// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { UiErrorException } from "../../../errors/uiError";
import { inNewWindow } from "../../../projects/projectContextFixture";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import HostingLine from "./HostingLine";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/connectorsApi", async (original) => ({ ...(await original<object>()), listConnectors: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", async (original) => ({
  ...(await original<object>()),
  readAutomaticHost: () => Promise.resolve(null),
}));
// The dialog's form asks for an LLM's context size, among other things: a field a person types into.
vi.mock("./HostingChoiceForm", () => ({ default: () => createElement("input", { "aria-label": "context size" }) }));

// Spec: lost unsaved work is a defect. While a Run is not live, its line looks every 15 s for a PC that came online,
// asked for by nobody: when that fails, the dialog open in the line stays, with what was typed in it.
it("keeps the open hosting dialog and what is typed in it when the look for PCs fails", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  const pc = { connectorId: "pc-1", name: "Fictional PC", state: "active", status: { online: true } };
  vi.mocked(listConnectors)
    .mockResolvedValueOnce([pc as ListedConnector])
    .mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  const overview = {
    threadId: "thread-1",
    state: "saved",
    attachedConnector: null,
    needs: { connector: true, llm: true },
    settings: { route: null, fallback_routes: [], permission_profile: "default" },
    viewer: { actions: [{ action: "attach" }] },
  };
  const context = { threadId: "thread-1", overview, currentUserId: "ada", viewerIsHost: true, runApprovals: new Map() };
  const container = document.body.appendChild(document.createElement("div"));
  const root = createRoot(container);
  const field = () => document.querySelector<HTMLInputElement>('[aria-label="context size"]');
  try {
    await act(async () => {
      const line = createElement(HostingLine, { lastEntryNumber: 4 });
      const value = context as unknown as ThreadContextValue;
      root.render(inNewWindow(createElement(ThreadContext.Provider, { value }, line)));
      await vi.advanceTimersByTimeAsync(0);
    });
    act(() => {
      [...container.querySelectorAll("button")]
        .find((button) => button.textContent === "threads.header.chooseWhere")
        ?.click();
    });
    const typedIn = field();
    if (typedIn === null) throw new Error("no hosting form");
    typedIn.value = "128000";

    await act(() => vi.advanceTimersByTimeAsync(15_000));
    expect(listConnectors).toHaveBeenCalledTimes(2);
    expect(field()?.value).toBe("128000");
  } finally {
    act(() => {
      root.unmount();
    });
    container.remove();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});
