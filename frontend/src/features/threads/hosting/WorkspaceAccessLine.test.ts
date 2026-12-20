// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { useClosedWorkspace } from "./useClosedWorkspace";
import WorkspaceAccessLine from "./WorkspaceAccessLine";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("./AttachConnectorDialog", () => ({ default: () => "hosting-form" }));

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
  vi.clearAllMocks();
});

const ALLOWED = { refusal: null, concern: null, remedy: null };
const officePc = {
  connectorId: "office-pc",
  name: "Fictional office PC",
  status: {
    permissionProfiles: [
      { name: "dmw_tools_only", hasWorkspace: false, itemToolsWorkspace: "none" },
      { name: "reports-read", hasWorkspace: true, itemToolsWorkspace: "read" },
    ],
  },
} as unknown as ListedConnector;

/** The part of the step card that asks for the path: the notice where the workspace is closed, else Send may go. */
function Step() {
  const closedOn = useClosedWorkspace(true);
  return closedOn === null ? "send-ready" : createElement(WorkspaceAccessLine, { closedOn });
}

/** The host's live Run on their office PC with `profile`, at a step that asks for a file in the workspace. */
async function show(profile: string): Promise<void> {
  vi.mocked(listConnectors).mockResolvedValue([officePc]);
  const overview = {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "office-pc",
    viewer: { actions: [{ action: "attach", target: null, ...ALLOWED }] },
    settings: { permission_profile: profile },
  };
  const context = { threadId: "thread-1", overview } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: context }, createElement(Step)));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

// Spec: Q-81 with the Sol audit at 18dcf7e58, item 4: before the path is asked for, a Run whose profile can't open the
// workspace to tools says so, with the hosting line's Change; one whose profile opens it says nothing.
it("shows the missing file access with the way to change it, and nothing once the profile opens the workspace", async () => {
  await show("dmw_tools_only");
  expect(container.textContent).toContain("threads.humanStep.workspaceClosed");
  const change = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === "threads.header.change",
  );
  await act(async () => {
    change?.click();
    await Promise.resolve();
  });
  expect(container.textContent).toContain("hosting-form");

  await show("gone-from-this-pc");
  expect(container.textContent).toContain("threads.humanStep.workspaceClosed");

  await show("reports-read");
  expect(container.textContent).toBe("send-ready");
});
