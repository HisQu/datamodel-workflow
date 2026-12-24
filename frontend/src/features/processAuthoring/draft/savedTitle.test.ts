// @vitest-environment happy-dom
// Spec: content.md D-17: a change set's title has a longest length, and a form's own title may name an item by a whole
// question of 200 characters (D-10). The person saves the title they read, so the box shows it as it is sent. The save
// panel, its title box and the proposal are the real ones; the server's answers are doubles.
import { act, createElement, createRef } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { rdfPatchEdit } from "../../../api/content/changeSetsApi";
import { SessionContext, type SessionContextValue } from "../../../session/sessionContext";
import { inChosenProject } from "../../../projects/projectContextFixture";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import AddToChangeSet from "./AddToChangeSet";
import type { DraftSaveHandle } from "./draftGuardContext";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const PROPOSING = new Map([
  ["propose_change", { refusal: null, concern: null, remedy: null, projectId: "project" }],
] as const);
const EDIT = rdfPatchEdit({ itemId: "module", basedOn: "a", addTurtle: "", removeTurtle: "" });
const session = { session: { status: "signedOut" } } as unknown as SessionContextValue;

afterEach(() => {
  vi.unstubAllGlobals();
});

it("proposes a long title as the box shows it", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const sent: string[] = [];
  vi.stubGlobal("fetch", (_url: string, request: { method: string; body?: string }) => {
    if (request.method === "POST") sent.push((JSON.parse(request.body ?? "") as { title: string }).title);
    const answer = request.method === "POST" ? { outcome: "nothing_to_change" } : [];
    return Promise.resolve(new Response(JSON.stringify(answer), { status: 200 }));
  });
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const form = createElement(AddToChangeSet, {
    ref: saver,
    projectId: "project",
    defaultTitle: `Change question: ${"Which fictional house? ".repeat(9)}`,
    commits: () => [() => Promise.resolve([EDIT])],
    blockedBy: null,
  });
  const router = createMemoryRouter([{ path: "/", element: form }]);
  const page = withWorkspace(createElement(RouterProvider, { router }), router);
  await act(async () => {
    root.render(
      createElement(SessionContext.Provider, { value: session }, inChosenProject(page, "project", PROPOSING)),
    );
    await Promise.resolve();
  });
  const shown = container.querySelector("input:not([type])");
  await act(async () => {
    await saver.current?.save();
  });
  expect(sent).toEqual([(shown as HTMLInputElement | null)?.value]);
  expect(sent[0]).toHaveLength(200);
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});
