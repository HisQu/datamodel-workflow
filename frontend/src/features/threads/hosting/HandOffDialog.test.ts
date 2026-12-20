// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import HandOffDialog from "./HandOffDialog";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/threads/threadHostingApi", () => ({ listThreadHostOffers: vi.fn(() => Promise.resolve([])) }));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.unstubAllGlobals();
});

/** Bruno's Hand off… form, on a Run whose steps run on a DMW Connector or not. */
async function show(connector: boolean): Promise<void> {
  const overview = { threadId: "thread-1", needs: { connector, llm: connector } };
  const context = { threadId: "thread-1", overview, currentUserId: "bruno" } as unknown as ThreadContextValue;
  const members = [
    { userId: "bruno", displayName: "Bruno Beispiel" },
    { userId: "ada", displayName: "Ada Fictional" },
  ];
  await act(async () => {
    root.render(
      createElement(
        ThreadContext.Provider,
        { value: context },
        createElement(HandOffDialog, { members, lastEntryNumber: 4, onClose: () => undefined }),
      ),
    );
    await Promise.resolve();
  });
}

const ON_A_PC = ["threads.handOff.kinds.hostRole.title", "threads.handOff.kinds.hostRole.description"];

it("offers the host role of a Run that needs no connector without saying it runs on their PC", async () => {
  // Spec: walk 6 on a4086e0a7, fault 2: Bruno's Hand off… form on a release Run read "Let it run on their PC · If they
  // accept, the agent runs on their PC with their account." The PC words stay where a step runs on a DMW Connector.
  await show(false);
  const text = document.body.textContent;
  expect(text).toContain("threads.hostRole.handOffTitle");
  expect(text).toContain("threads.hostRole.handOffDescription");
  for (const key of ON_A_PC) expect(text).not.toContain(key);

  await show(true);
  for (const key of ON_A_PC) expect(document.body.textContent).toContain(key);
});
