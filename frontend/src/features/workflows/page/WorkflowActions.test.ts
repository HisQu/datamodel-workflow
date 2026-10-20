// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import WorkflowActions from "./WorkflowActions";

const dialogs = vi.hoisted(() => ({
  start: vi.fn<(props: { subject: unknown; workflow?: string; onClose: () => void }) => null>(() => null),
  ask: vi.fn<(props: { onClose: () => void }) => null>(() => null),
}));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../threads/start/StartThreadDialog", () => ({ default: dialogs.start }));
vi.mock("../../processAuthoring/agent/AskTheAgentDialog", () => ({ default: dialogs.ask }));

const REFERENCE = "01a15806-0000-7000-8000-000000000001@b02d5cd6a6548a048db75c2bf57e130ceaa6f9ff";
let container: HTMLDivElement;
let root: Root;
const onEdit = vi.fn();

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  container = document.createElement("div");
  root = createRoot(container);
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(WorkflowActions, { projectId: "fictional-project", reference: REFERENCE, name: "Fictional Workflow", onEdit }));
  });
});

afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  vi.unstubAllGlobals();
});

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) {
    throw new Error(`no button ${label}`);
  }
  return found;
}

it("puts running first, then editing and asking the agent", () => {
  expect([...container.querySelectorAll("button")].map((candidate) => candidate.textContent)).toEqual(["workflows.view.run", "workflows.edit.open", "authoring.ask.button"]);
});

it("runs the Workflow by opening the new-Thread dialog with this exact version and no document", async () => {
  await act(async () => { button("workflows.view.run").click(); await Promise.resolve(); });
  expect(dialogs.start).toHaveBeenCalled();
  const props = dialogs.start.mock.lastCall?.[0];
  expect(props?.subject).toBeNull();
  expect(props?.workflow).toBe(REFERENCE);
  expect(dialogs.ask).not.toHaveBeenCalled();

  dialogs.start.mockClear();
  await act(async () => { props?.onClose(); await Promise.resolve(); });
  expect(dialogs.start).not.toHaveBeenCalled();
});

it("edits in place and asks the agent in its own dialog", async () => {
  await act(async () => { button("workflows.edit.open").click(); await Promise.resolve(); });
  expect(onEdit).toHaveBeenCalledTimes(1);
  await act(async () => { button("authoring.ask.button").click(); await Promise.resolve(); });
  expect(dialogs.ask).toHaveBeenCalled();
  expect(dialogs.start).not.toHaveBeenCalled();
});
